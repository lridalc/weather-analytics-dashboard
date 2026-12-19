"""Open-Meteo implementation of the weather provider port."""

import math
from datetime import UTC, date, datetime

import httpx

from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    WeatherData,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from weather_analytics_dashboard.infrastructure.geocoding import GeocodingService

_TEMPERATURE_VARIABLE = "temperature_2m"
_MIN_TEMPERATURE_VARIABLE = "temperature_2m_min"
_MAX_TEMPERATURE_VARIABLE = "temperature_2m_max"
_MEAN_TEMPERATURE_VARIABLE = "temperature_2m_mean"
_DAILY_VARIABLES = (
    _MIN_TEMPERATURE_VARIABLE,
    _MAX_TEMPERATURE_VARIABLE,
    _MEAN_TEMPERATURE_VARIABLE,
)


class OpenMeteoAdapter:
    """Fetches weather from Open-Meteo, implementing WeatherProviderPort.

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
        payload = await self._fetch(
            {
                "latitude": geocoded.coordinates.latitude,
                "longitude": geocoded.coordinates.longitude,
                "current": _TEMPERATURE_VARIABLE,
            }
        )
        current = _block(payload, "current")
        return WeatherData(
            location=location,
            resolved_location=geocoded.resolved_location,
            temperature=_to_temperature(
                current.get(_TEMPERATURE_VARIABLE), _TEMPERATURE_VARIABLE
            ),
            timestamp=_read_time(current),
        )

    async def get_forecast_weather(
        self, location: str, days: int, country_code: str | None = None
    ) -> ForecastData:
        """Get the daily forecast for a location.

        Days follow the location's local time, starting today. Geocoding errors
        pass through unchanged; weather API errors are translated here into the
        same domain exceptions.

        Args:
            location: City or location name (e.g., "Madrid").
            days: Number of days to forecast, passed to the API unchecked.
            country_code: ISO-3166-1 alpha-2 code passed to the geocoding search,
                or None to search everywhere.

        Returns:
            ForecastData: One daily forecast per day returned by the API, without
                the last days if they come with no values at all.

        Raises:
            LocationNotFoundError: Geocoding found no match for the location.
            WeatherProviderRateLimitError: Either API answered HTTP 429.
            WeatherProviderInvalidRequestError: Either API rejected the request
                with another 4xx (such as a number of days out of range).
            WeatherProviderUnavailableError: Either API failed with a 5xx or could
                not be reached; there are no retries.
            WeatherProviderInvalidResponseError: Either API answered a redirect or
                an unusable body (from the weather API, one without a valid
                "daily" block).
        """
        geocoded = await self._geocoding_service.resolve(location, country_code)
        payload = await self._fetch(
            {
                "latitude": geocoded.coordinates.latitude,
                "longitude": geocoded.coordinates.longitude,
                "daily": ",".join(_DAILY_VARIABLES),
                # Daily boundaries follow the location's timezone, not UTC.
                "timezone": "auto",
                "forecast_days": days,
            }
        )
        return ForecastData(
            location=location,
            resolved_location=geocoded.resolved_location,
            daily_forecasts=_read_daily_forecasts(_block(payload, "daily")),
        )

    async def _fetch(self, params: dict[str, float | str]) -> object:
        """Request the weather API and return its decoded body, still unchecked.

        Raises:
            WeatherProviderRateLimitError: The API answered HTTP 429.
            WeatherProviderInvalidRequestError: The API rejected the request with
                another 4xx.
            WeatherProviderUnavailableError: The API failed with a 5xx or could
                not be reached.
            WeatherProviderInvalidResponseError: The API answered a redirect or a
                body that is not JSON.
        """
        try:
            response = await self._http_client.get(self._forecast_url, params=params)
        except httpx.TransportError as error:
            raise WeatherProviderUnavailableError(
                f"Weather API unreachable: {type(error).__name__}"
            ) from error
        except httpx.DecodingError as error:  # a RequestError, not a TransportError
            raise WeatherProviderInvalidResponseError(
                f"Weather API returned an undecodable body: {type(error).__name__}"
            ) from error
        _raise_for_error_status(response)
        return _decode_json(response)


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


def _block(payload: object, name: str) -> dict[str, object]:
    """Extract the named object ("current" or "daily") that holds the variables."""
    if not isinstance(payload, dict):
        raise WeatherProviderInvalidResponseError(
            "Weather API payload is not a JSON object"
        )
    block = payload.get(name)
    if not isinstance(block, dict):
        raise WeatherProviderInvalidResponseError(
            f'Weather API payload has no "{name}" object'
        )
    return block


def _read_daily_forecasts(daily: dict[str, object]) -> tuple[DailyForecast, ...]:
    """Pair the parallel lists of the "daily" block into one forecast per day."""
    days = _daily_list(daily, "time")
    minimums, maximums, means = (_daily_list(daily, name) for name in _DAILY_VARIABLES)
    # zip would stop at the shortest list and silently drop days.
    if not len(days) == len(minimums) == len(maximums) == len(means):
        raise WeatherProviderInvalidResponseError(
            'Weather API "daily" lists have different lengths'
        )
    # The last local day may reach past the model's horizon and come with no values
    # at all: it is left out. A null anywhere else is still a malformed response.
    kept = len(days)
    while kept and all(
        values[kept - 1] is None for values in (minimums, maximums, means)
    ):
        kept -= 1
    if not kept:
        raise WeatherProviderInvalidResponseError(
            'Weather API "daily" has no day with data'
        )
    return tuple(
        DailyForecast(
            date=_to_date(day),
            min_temperature=_to_temperature(minimum, _MIN_TEMPERATURE_VARIABLE),
            max_temperature=_to_temperature(maximum, _MAX_TEMPERATURE_VARIABLE),
            avg_temperature=_to_temperature(mean, _MEAN_TEMPERATURE_VARIABLE),
        )
        for day, minimum, maximum, mean in zip(
            days[:kept], minimums[:kept], maximums[:kept], means[:kept], strict=True
        )
    )


def _daily_list(daily: dict[str, object], name: str) -> list[object]:
    """Extract one of the parallel lists of the "daily" block."""
    values = daily.get(name)
    if not isinstance(values, list):
        raise WeatherProviderInvalidResponseError(
            f'Weather API "daily" has no "{name}" list'
        )
    return values


def _to_date(value: object) -> date:
    """Check that a daily "time" value is an ISO 8601 date (YYYY-MM-DD)."""
    if not isinstance(value, str):
        raise WeatherProviderInvalidResponseError(
            'Weather API "daily" has a "time" that is not text'
        )
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise WeatherProviderInvalidResponseError(
            f'Weather API "daily" time is not an ISO 8601 date: {value!r}'
        ) from error


def _to_temperature(value: object, variable: str) -> float:
    """Check that a value of the named variable is a finite JSON number."""
    # bool is a subclass of int in Python, so a JSON true would pass as 1 otherwise.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise WeatherProviderInvalidResponseError(
            f'Weather API "{variable}" is not a number'
        )
    try:
        temperature = float(value)
    except OverflowError as error:  # JSON integers have no size limit
        raise WeatherProviderInvalidResponseError(
            f'Weather API "{variable}" is out of range'
        ) from error
    if not math.isfinite(temperature):
        raise WeatherProviderInvalidResponseError(
            f'Weather API "{variable}" is not finite'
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
