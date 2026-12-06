"""Open-Meteo implementation of the weather provider port."""

import math
from datetime import UTC, datetime

import httpx

from weather_analytics_dashboard.domain import (
    ForecastData,
    WeatherData,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from weather_analytics_dashboard.infrastructure.geocoding import GeocodingService

_TEMPERATURE_VARIABLE = "temperature_2m"


class OpenMeteoAdapter:
    """Fetches current weather from Open-Meteo, implementing WeatherProviderPort.

    The domain only knows location names, so the adapter resolves them through the
    shared GeocodingService: it asks for the weather at the coordinates found and
    reports the place found alongside it.
    """

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        base_url: str,
        geocoding_service: GeocodingService,
    ) -> None:
        """Initialize the adapter.

        Args:
            http_client: Shared HTTP client, configured and closed by its owner.
            base_url: Weather API base URL, without a trailing slash.
            geocoding_service: Service that turns location names into coordinates
                and the place found.
        """
        self._http_client = http_client
        self._forecast_url = f"{base_url}/forecast"
        self._geocoding_service = geocoding_service

    async def get_current_weather(
        self, location: str, country_code: str | None = None
    ) -> WeatherData:
        """Get current weather for a location.

        Geocoding errors pass through unchanged; weather API errors are translated
        here into the same domain exceptions.

        Args:
            location: City or location name (e.g., "Madrid").
            country_code: ISO-3166-1 alpha-2 code passed to the geocoding search,
                or None to search everywhere.

        Returns:
            WeatherData: Current weather data.

        Raises:
            LocationNotFoundError: Geocoding found no match for the location.
            WeatherProviderRateLimitError: Either API answered HTTP 429.
            WeatherProviderInvalidRequestError: Either API rejected the request
                with another 4xx.
            WeatherProviderUnavailableError: Either API failed with a 5xx or could
                not be reached; there are no retries.
            WeatherProviderInvalidResponseError: Either API answered a redirect or
                an unusable body (from the weather API, one without a valid
                "current" block).
        """
        geocoded = await self._geocoding_service.resolve(location, country_code)
        try:
            response = await self._http_client.get(
                self._forecast_url,
                params={
                    "latitude": geocoded.coordinates.latitude,
                    "longitude": geocoded.coordinates.longitude,
                    "current": _TEMPERATURE_VARIABLE,
                },
            )
        except httpx.TransportError as error:
            raise WeatherProviderUnavailableError(
                f"Weather API unreachable: {type(error).__name__}"
            ) from error
        except httpx.DecodingError as error:  # a RequestError, not a TransportError
            raise WeatherProviderInvalidResponseError(
                f"Weather API returned an undecodable body: {type(error).__name__}"
            ) from error
        _raise_for_error_status(response)
        current = _current_block(_decode_json(response))
        return WeatherData(
            location=location,
            resolved_location=geocoded.resolved_location,
            temperature=_read_temperature(current),
            timestamp=_read_time(current),
        )

    async def get_forecast_weather(
        self, location: str, days: int, country_code: str | None = None
    ) -> ForecastData:
        """Placeholder so the adapter keeps satisfying WeatherProviderPort.

        Raises:
            NotImplementedError: Always; Open-Meteo forecast support is not built yet.
        """
        raise NotImplementedError("Open-Meteo forecast support is not built yet")


def _raise_for_error_status(response: httpx.Response) -> None:
    """Translate any non-2xx response into the matching domain exception."""
    if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
        raise WeatherProviderRateLimitError()
    if response.is_client_error:
        raise WeatherProviderInvalidRequestError(
            f"Weather API rejected the request: HTTP {response.status_code}"
        )
    if response.is_server_error:
        raise WeatherProviderUnavailableError(
            f"Weather API failed: HTTP {response.status_code}"
        )
    if not response.is_success:  # 1xx or 3xx: redirects are not followed
        raise WeatherProviderInvalidResponseError(
            f"Weather API returned an unexpected HTTP {response.status_code}"
        )


def _decode_json(response: httpx.Response) -> object:
    """Parse the response body, whose shape is still unchecked."""
    try:
        return response.json()
    except ValueError as error:  # JSONDecodeError or UnicodeDecodeError
        raise WeatherProviderInvalidResponseError(
            f"Weather API returned a non-JSON body: {type(error).__name__}"
        ) from error


def _current_block(payload: object) -> dict[str, object]:
    """Extract the "current" object that holds the requested variables."""
    if not isinstance(payload, dict):
        raise WeatherProviderInvalidResponseError(
            "Weather API payload is not a JSON object"
        )
    current = payload.get("current")
    if not isinstance(current, dict):
        raise WeatherProviderInvalidResponseError(
            'Weather API payload has no "current" object'
        )
    return current


def _read_temperature(current: dict[str, object]) -> float:
    """Read the temperature, which must be a finite JSON number."""
    value = current.get(_TEMPERATURE_VARIABLE)
    # bool is a subclass of int in Python, so a JSON true would pass as 1 otherwise.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise WeatherProviderInvalidResponseError(
            f'Weather API "current" has no numeric "{_TEMPERATURE_VARIABLE}"'
        )
    try:
        temperature = float(value)
    except OverflowError as error:  # JSON integers have no size limit
        raise WeatherProviderInvalidResponseError(
            f'Weather API "{_TEMPERATURE_VARIABLE}" is out of range'
        ) from error
    if not math.isfinite(temperature):
        raise WeatherProviderInvalidResponseError(
            f'Weather API "{_TEMPERATURE_VARIABLE}" is not finite'
        )
    return temperature


def _read_time(current: dict[str, object]) -> datetime:
    """Read the observation time: ISO 8601 in UTC, without a timezone."""
    value = current.get("time")
    if not isinstance(value, str):
        raise WeatherProviderInvalidResponseError(
            'Weather API "current" has no "time" text'
        )
    try:
        timestamp = datetime.fromisoformat(value)
    except ValueError as error:
        raise WeatherProviderInvalidResponseError(
            f'Weather API "time" is not ISO 8601: {value!r}'
        ) from error
    # Open-Meteo sends UTC without an offset: label it. An offset, if one ever
    # comes, is honored by converting instead (astimezone would read a naive time
    # as local, so the two cases differ).
    if timestamp.tzinfo is None:
        return timestamp.replace(tzinfo=UTC)
    return timestamp.astimezone(UTC)
