"""Location resolution shared by the providers that need coordinates."""

import time
from dataclasses import dataclass

import httpx

from weather_analytics_dashboard.domain import (
    LocationNotFoundError,
    ResolvedLocation,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)


@dataclass(frozen=True, slots=True)
class Coordinates:
    """Geographic position of a location.

    Attributes:
        latitude: Latitude in decimal degrees.
        longitude: Longitude in decimal degrees.
    """

    latitude: float
    longitude: float


@dataclass(frozen=True, slots=True)
class GeocodingResult:
    """Where a location was resolved: its position and the place found.

    Attributes:
        coordinates: Position to ask the weather for.
        resolved_location: Name, region and country code of the place found.
    """

    coordinates: Coordinates
    resolved_location: ResolvedLocation


# Normalized name and country code: the same name can be different places.
type _CacheKey = tuple[str, str | None]


@dataclass(frozen=True, slots=True)
class _CacheEntry:
    """Cached result and the time.monotonic() value at which it expires."""

    result: GeocodingResult
    expires_at: float


class GeocodingService:
    """Resolves location names into coordinates and the place found, via Open-Meteo.

    This is an infrastructure service, not a domain port: providers that work with
    coordinates receive it by injection (ADR-006). The endpoint, query parameters
    and response parsing follow Open-Meteo, so the configured URL must point to
    that API or a compatible one.
    """

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        base_url: str,
        cache_ttl_seconds: int,
        cache_max_size: int,
    ) -> None:
        """Initialize the service.

        Args:
            http_client: Shared HTTP client, configured and closed by its owner.
            base_url: Open-Meteo Geocoding API base URL, without a trailing slash.
            cache_ttl_seconds: Seconds an entry stays valid (0 disables the cache).
            cache_max_size: Maximum number of cached entries.
        """
        self._http_client = http_client
        self._search_url = f"{base_url}/search"
        self._cache_ttl_seconds = cache_ttl_seconds
        self._cache_max_size = cache_max_size
        self._cache: dict[_CacheKey, _CacheEntry] = {}

    async def resolve(
        self, location: str, country_code: str | None = None
    ) -> GeocodingResult:
        """Resolve a location name into coordinates and the place found.

        Successful results are cached by name, ignoring case and surrounding spaces,
        and by country code, ignoring case.

        Args:
            location: City or location name (e.g., "Madrid").
            country_code: ISO-3166-1 alpha-2 code to restrict the search to one
                country (e.g., "ES"), or None to search everywhere.

        Returns:
            GeocodingResult: Position and description of the first result.

        Raises:
            LocationNotFoundError: If the API finds no match for the location.
            WeatherProviderRateLimitError: If the API answers HTTP 429.
            WeatherProviderInvalidRequestError: If the API answers any other 4xx.
            WeatherProviderUnavailableError: If the API answers 5xx or the request
                fails at the network level (timeout, refused connection). There is
                a single attempt: retries arrive in v0.5.0.
            WeatherProviderInvalidResponseError: If the API answers 1xx or 3xx, or
                a body without usable coordinates or name (undecodable, not JSON,
                unexpected shape), or a region or country code that is not text.
        """
        name = location.strip()
        country_key = country_code.upper() if country_code is not None else None
        key = (name.casefold(), country_key)
        cached = self._cached(key)
        if cached is not None:
            return cached

        response = await self._search(name, country_code)
        result = _first_result(_decode_json(response), location)
        self._store(key, result)
        return result

    def _cached(self, key: _CacheKey) -> GeocodingResult | None:
        """Return the cached result for a key, or None if missing or expired."""
        entry = self._cache.get(key)
        if entry is None or time.monotonic() >= entry.expires_at:
            return None
        return entry.result

    def _store(self, key: _CacheKey, result: GeocodingResult) -> None:
        """Cache a result for the configured TTL, evicting the oldest entry if full.

        A TTL of 0 disables the cache. Eviction is FIFO (ADR-015): dicts keep
        insertion order, so the first key is the oldest.
        """
        if self._cache_ttl_seconds == 0:
            return
        # Re-inserting moves a refreshed key to the end, and frees its slot first.
        self._cache.pop(key, None)
        if len(self._cache) >= self._cache_max_size:
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]
        self._cache[key] = _CacheEntry(
            result=result,
            expires_at=time.monotonic() + self._cache_ttl_seconds,
        )

    async def _search(self, location: str, country_code: str | None) -> httpx.Response:
        """Request the first match for a location, rejecting failed requests."""
        params: dict[str, str | int] = {"name": location, "count": 1}
        if country_code is not None:
            params["countryCode"] = country_code
        try:
            response = await self._http_client.get(self._search_url, params=params)
        except httpx.TransportError as error:
            raise WeatherProviderUnavailableError(
                f"Geocoding API unreachable: {type(error).__name__}"
            ) from error
        except httpx.DecodingError as error:  # a RequestError, not a TransportError
            raise WeatherProviderInvalidResponseError(
                f"Geocoding API returned an undecodable body: {type(error).__name__}"
            ) from error

        _raise_for_error_status(response)
        return response


def _raise_for_error_status(response: httpx.Response) -> None:
    """Translate any non-2xx response into the matching domain exception."""
    if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
        raise WeatherProviderRateLimitError()
    if response.is_client_error:
        raise WeatherProviderInvalidRequestError(
            f"Geocoding API rejected the request: HTTP {response.status_code}"
        )
    if response.is_server_error:
        raise WeatherProviderUnavailableError(
            f"Geocoding API failed: HTTP {response.status_code}"
        )
    if not response.is_success:  # 1xx or 3xx: redirects are not followed
        raise WeatherProviderInvalidResponseError(
            f"Geocoding API returned an unexpected HTTP {response.status_code}"
        )


def _decode_json(response: httpx.Response) -> object:
    """Parse the response body, whose shape is still unchecked."""
    try:
        return response.json()
    except ValueError as error:  # JSONDecodeError or UnicodeDecodeError
        raise WeatherProviderInvalidResponseError(
            f"Geocoding API returned a non-JSON body: {type(error).__name__}"
        ) from error


def _first_result(payload: object, location: str) -> GeocodingResult:
    """Extract the position and description of the first result of a search."""
    if not isinstance(payload, dict):
        raise WeatherProviderInvalidResponseError(
            "Geocoding API payload is not a JSON object"
        )

    # The API omits "results" when nothing matches, so a missing key means not found.
    if "results" not in payload:
        raise LocationNotFoundError(location)
    results = payload["results"]
    if not isinstance(results, list):
        raise WeatherProviderInvalidResponseError(
            'Geocoding API "results" is not a list'
        )
    if not results:
        raise LocationNotFoundError(location)

    first_result = results[0]
    if not isinstance(first_result, dict):
        raise WeatherProviderInvalidResponseError(
            "Geocoding API result is not a JSON object"
        )
    return GeocodingResult(
        coordinates=Coordinates(
            latitude=_read_coordinate(first_result, "latitude", limit=90),
            longitude=_read_coordinate(first_result, "longitude", limit=180),
        ),
        resolved_location=ResolvedLocation(
            name=_read_text(first_result, "name"),
            region=_read_optional_text(first_result, "admin1"),
            country_code=_read_optional_text(first_result, "country_code"),
        ),
    )


def _read_text(result: dict, name: str) -> str:
    """Read a required field that must be a JSON string."""
    value = result.get(name)
    if not isinstance(value, str):
        raise WeatherProviderInvalidResponseError(
            f'Geocoding API result has no text "{name}"'
        )
    return value


def _read_optional_text(result: dict, name: str) -> str | None:
    """Read a field the API omits when empty, but that must be a string if present."""
    if name not in result:
        return None
    value = result[name]
    if not isinstance(value, str):
        raise WeatherProviderInvalidResponseError(f'Geocoding API "{name}" is not text')
    return value


def _read_coordinate(result: dict, name: str, limit: float) -> float:
    """Read a coordinate that must be a JSON number within ±limit degrees."""
    value = result.get(name)
    # bool is a subclass of int in Python, so a JSON true would pass as 1 otherwise.
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise WeatherProviderInvalidResponseError(
            f'Geocoding API result has no numeric "{name}"'
        )
    # Every comparison with NaN is false, so this also rejects NaN and infinities.
    if not -limit <= value <= limit:
        raise WeatherProviderInvalidResponseError(
            f'Geocoding API "{name}" is out of range'
        )
    return float(value)
