"""Caching decorator for weather providers."""

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import cast

from weather_analytics_dashboard.domain import (
    ForecastData,
    WeatherData,
    WeatherProviderPort,
)

# The kind of query comes first, so current weather and a forecast never collide;
# the rest is exactly the arguments of the request (ADR-014).
type _CacheKey = tuple[str | int | None, ...]


@dataclass(frozen=True, slots=True)
class _CacheEntry:
    """Cached answer and the clock value at which it expires."""

    value: WeatherData | ForecastData
    expires_at: float


class CachedWeatherProvider:
    """Weather provider that remembers answers for a limited time (ADR-013, ADR-014).

    It wraps any WeatherProviderPort and implements it too, so the rest of the
    application cannot tell it from the provider it wraps. The key is only the
    arguments of the request, never the wrapped class. The location is part of the
    key exactly as typed: the answer carries it back unchanged, so "london" and
    " London" cannot share an entry.

    Failures are not cached, and no expired entry is served when the provider
    fails (ADR-035).
    """

    def __init__(
        self,
        provider: WeatherProviderPort,
        ttl_seconds: int,
        max_size: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Initialize the decorator.

        Args:
            provider: Provider to ask when the cache has no valid answer.
            ttl_seconds: Seconds an entry stays valid (0 disables the cache).
            max_size: Maximum number of cached entries.
            clock: Returns the current time in seconds, never going backwards.

        Raises:
            ValueError: If ttl_seconds is negative or max_size is below 1.
        """
        if ttl_seconds < 0:
            raise ValueError(f"ttl_seconds must not be negative, got {ttl_seconds}")
        if max_size < 1:
            raise ValueError(f"max_size must be at least 1, got {max_size}")
        self._provider = provider
        self._ttl_seconds = ttl_seconds
        self._max_size = max_size
        self._clock = clock
        self._cache: dict[_CacheKey, _CacheEntry] = {}

    async def get_current_weather(
        self, location: str, country_code: str | None = None
    ) -> WeatherData:
        """Get current weather, from the cache when a valid entry exists.

        Args:
            location: City or location name, passed unchanged.
            country_code: ISO-3166-1 alpha-2 code to restrict the search, or None.

        Returns:
            WeatherData: Current weather data.

        Raises:
            ProviderError: Whatever the wrapped provider raises; never cached.
        """
        return await self._cached(
            ("current", location, country_code),
            lambda: self._provider.get_current_weather(location, country_code),
        )

    async def get_forecast_weather(
        self, location: str, days: int, country_code: str | None = None
    ) -> ForecastData:
        """Get the daily forecast, from the cache when a valid entry exists.

        Args:
            location: City or location name, passed unchanged.
            days: Number of days to forecast.
            country_code: ISO-3166-1 alpha-2 code to restrict the search, or None.

        Returns:
            ForecastData: One daily forecast per day, starting on the location's
                today when the provider answered: up to the TTL after local
                midnight, a cached forecast still starts on the day before.

        Raises:
            ProviderError: Whatever the wrapped provider raises; never cached.
        """
        return await self._cached(
            ("forecast", location, days, country_code),
            lambda: self._provider.get_forecast_weather(location, days, country_code),
        )

    async def _cached[T: WeatherData | ForecastData](
        self, key: _CacheKey, fetch: Callable[[], Awaitable[T]]
    ) -> T:
        """Return the valid entry for a key, or fetch, store and return an answer."""
        entry = self._cache.get(key)
        if entry is not None and self._clock() < entry.expires_at:
            # The kind of query is in the key, so the entry has the type fetch gave.
            return cast(T, entry.value)

        value = await fetch()
        self._store(key, value)
        return value

    def _store(self, key: _CacheKey, value: WeatherData | ForecastData) -> None:
        """Cache an answer for the TTL, evicting the oldest entry if the cache is full.

        A TTL of 0 disables the cache. Eviction is FIFO (ADR-015): dicts keep
        insertion order, so the first key is the oldest.
        """
        if self._ttl_seconds == 0:
            return
        # Re-inserting moves a refreshed key to the end, and frees its slot first.
        self._cache.pop(key, None)
        if len(self._cache) >= self._max_size:
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]
        self._cache[key] = _CacheEntry(
            value=value, expires_at=self._clock() + self._ttl_seconds
        )
