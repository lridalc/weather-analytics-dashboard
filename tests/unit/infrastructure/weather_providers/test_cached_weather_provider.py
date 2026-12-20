"""Unit tests for the CachedWeatherProvider decorator."""

from datetime import UTC, date, datetime

import pytest

from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    ProviderUnavailableError,
    ResolvedLocation,
    WeatherData,
)
from weather_analytics_dashboard.infrastructure.weather_providers import (
    CachedWeatherProvider,
)

TTL_SECONDS = 300
MAX_SIZE = 10
LONDON = ResolvedLocation(name="London", region="England", country_code="GB")


class FakeWeatherProvider:
    """A provider that counts its calls and numbers each answer.

    The temperature of every answer is the number of the call that produced it,
    so a test can tell a fresh answer from a cached one. When ``error`` is set,
    every call raises it.
    """

    def __init__(self) -> None:
        self.current_calls: list[tuple[str, str | None]] = []
        self.forecast_calls: list[tuple[str, int, str | None]] = []
        self.error: Exception | None = None

    async def get_current_weather(
        self, location: str, country_code: str | None = None
    ) -> WeatherData:
        self.current_calls.append((location, country_code))
        if self.error is not None:
            raise self.error
        return WeatherData(
            location=location,
            resolved_location=LONDON,
            temperature=float(len(self.current_calls)),
            timestamp=datetime(2026, 12, 20, 12, 0, tzinfo=UTC),
        )

    async def get_forecast_weather(
        self, location: str, days: int, country_code: str | None = None
    ) -> ForecastData:
        self.forecast_calls.append((location, days, country_code))
        if self.error is not None:
            raise self.error
        number = float(len(self.forecast_calls))
        return ForecastData(
            location=location,
            resolved_location=LONDON,
            daily_forecasts=(
                DailyForecast(
                    date=date(2026, 12, 20),
                    min_temperature=number,
                    max_temperature=number,
                    avg_temperature=number,
                ),
            ),
        )


class FakeClock:
    """A clock that only moves when the test says so."""

    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def provider() -> FakeWeatherProvider:
    """Create the provider the decorator wraps."""
    return FakeWeatherProvider()


@pytest.fixture
def clock() -> FakeClock:
    """Create the clock the decorator reads."""
    return FakeClock()


@pytest.fixture
def cached(provider, clock) -> CachedWeatherProvider:
    """Build the decorator around the fake provider."""
    return CachedWeatherProvider(
        provider, ttl_seconds=TTL_SECONDS, max_size=MAX_SIZE, clock=clock
    )


class TestHits:
    """An identical request inside the TTL is answered without the provider."""

    async def test_current_weather_is_fetched_once_for_identical_requests(
        self, cached, provider
    ):
        await cached.get_current_weather("London")
        await cached.get_current_weather("London")

        assert provider.current_calls == [("London", None)]

    async def test_a_hit_returns_what_the_provider_returned(self, cached):
        first = await cached.get_current_weather("London")
        second = await cached.get_current_weather("London")

        assert second == first
        assert second.temperature == 1.0

    async def test_forecast_is_fetched_once_for_identical_requests(
        self, cached, provider
    ):
        first = await cached.get_forecast_weather("London", 3)
        second = await cached.get_forecast_weather("London", 3)

        assert provider.forecast_calls == [("London", 3, None)]
        assert second == first


class TestKeys:
    """Only the same location, country code and days share an entry."""

    async def test_another_location_is_a_miss(self, cached, provider):
        await cached.get_current_weather("London")
        await cached.get_current_weather("Madrid")

        assert provider.current_calls == [("London", None), ("Madrid", None)]

    async def test_another_country_code_is_a_miss(self, cached, provider):
        await cached.get_current_weather("London", "GB")
        await cached.get_current_weather("London", "CA")
        await cached.get_current_weather("London")

        assert provider.current_calls == [
            ("London", "GB"),
            ("London", "CA"),
            ("London", None),
        ]

    async def test_another_number_of_days_is_a_miss(self, cached, provider):
        await cached.get_forecast_weather("London", 3)
        await cached.get_forecast_weather("London", 5)

        assert provider.forecast_calls == [("London", 3, None), ("London", 5, None)]

    async def test_current_weather_and_forecast_do_not_share_an_entry(
        self, cached, provider
    ):
        await cached.get_current_weather("London")
        forecast = await cached.get_forecast_weather("London", 3)

        assert isinstance(forecast, ForecastData)
        assert len(provider.current_calls) == 1
        assert len(provider.forecast_calls) == 1

    async def test_a_different_spelling_is_a_miss_and_comes_back_as_requested(
        self, cached, provider
    ):
        await cached.get_current_weather("london")
        weather = await cached.get_current_weather(" London")

        assert weather.location == " London"
        assert len(provider.current_calls) == 2


class TestExpiry:
    """An entry is valid for TTL_SECONDS and no longer."""

    async def test_an_entry_just_before_the_ttl_is_a_hit(self, cached, provider, clock):
        await cached.get_current_weather("London")
        clock.now += TTL_SECONDS - 1

        await cached.get_current_weather("London")

        assert len(provider.current_calls) == 1

    async def test_an_entry_at_the_ttl_is_a_miss_and_is_fetched_again(
        self, cached, provider, clock
    ):
        await cached.get_current_weather("London")
        clock.now += TTL_SECONDS

        weather = await cached.get_current_weather("London")

        assert len(provider.current_calls) == 2
        assert weather.temperature == 2.0


class TestErrors:
    """A failure is passed on and never remembered."""

    async def test_the_error_reaches_the_caller_unchanged(self, cached, provider):
        error = ProviderUnavailableError("down")
        provider.error = error

        with pytest.raises(ProviderUnavailableError) as raised:
            await cached.get_current_weather("London")

        assert raised.value is error

    async def test_an_expired_entry_is_not_served_when_the_provider_fails(
        self, cached, provider, clock
    ):
        await cached.get_current_weather("London")
        clock.now += TTL_SECONDS
        provider.error = ProviderUnavailableError("down")

        with pytest.raises(ProviderUnavailableError):
            await cached.get_current_weather("London")

    async def test_an_error_is_not_cached(self, cached, provider):
        provider.error = ProviderUnavailableError("down")
        with pytest.raises(ProviderUnavailableError):
            await cached.get_current_weather("London")
        provider.error = None

        weather = await cached.get_current_weather("London")

        assert weather.temperature == 2.0
        assert len(provider.current_calls) == 2


class TestDisabled:
    """A TTL of 0 turns the cache off."""

    async def test_every_request_reaches_the_provider(self, provider, clock):
        cached = CachedWeatherProvider(
            provider, ttl_seconds=0, max_size=MAX_SIZE, clock=clock
        )

        await cached.get_current_weather("London")
        await cached.get_current_weather("London")

        assert len(provider.current_calls) == 2


class TestEviction:
    """A full cache makes room by dropping the oldest entry (FIFO, ADR-015)."""

    @staticmethod
    def make_cached(provider, clock, max_size: int) -> CachedWeatherProvider:
        """Build a decorator that holds at most max_size entries."""
        return CachedWeatherProvider(
            provider, ttl_seconds=TTL_SECONDS, max_size=max_size, clock=clock
        )

    @staticmethod
    def asked(provider) -> list[str]:
        """Return the locations that reached the provider, in order."""
        return [location for location, _ in provider.current_calls]

    async def test_a_full_cache_evicts_the_oldest_entry(self, provider, clock):
        cached = self.make_cached(provider, clock, max_size=2)

        for location in ["London", "Madrid", "Paris"]:
            await cached.get_current_weather(location)
        await cached.get_current_weather("Madrid")  # Newer than London: kept
        await cached.get_current_weather("London")  # The oldest: evicted

        assert self.asked(provider) == ["London", "Madrid", "Paris", "London"]

    async def test_a_read_does_not_protect_an_entry_from_eviction(
        self, provider, clock
    ):
        cached = self.make_cached(provider, clock, max_size=2)

        for location in ["London", "Madrid", "London", "Paris"]:
            await cached.get_current_weather(location)
        await cached.get_current_weather("London")  # FIFO evicted it; LRU would not

        assert self.asked(provider) == ["London", "Madrid", "Paris", "London"]

    async def test_refreshing_an_expired_entry_keeps_the_valid_ones(
        self, provider, clock
    ):
        cached = self.make_cached(provider, clock, max_size=2)
        await cached.get_current_weather("London")
        clock.now += TTL_SECONDS - 1
        await cached.get_current_weather("Madrid")
        clock.now += 1

        await cached.get_current_weather("London")  # Expired: fetched again
        await cached.get_current_weather("Madrid")  # Still valid: no new fetch

        assert self.asked(provider) == ["London", "Madrid", "London"]

    async def test_a_refreshed_entry_counts_as_the_newest(self, provider, clock):
        cached = self.make_cached(provider, clock, max_size=3)
        await cached.get_current_weather("London")
        clock.now += TTL_SECONDS - 1
        await cached.get_current_weather("Madrid")
        clock.now += 1
        await cached.get_current_weather("London")  # Refreshed: newer than Madrid

        await cached.get_current_weather("Paris")
        await cached.get_current_weather("Oslo")  # Full: must evict Madrid
        await cached.get_current_weather("London")

        assert self.asked(provider) == ["London", "Madrid", "London", "Paris", "Oslo"]

    async def test_a_cache_of_one_entry_keeps_only_the_latest(self, provider, clock):
        cached = self.make_cached(provider, clock, max_size=1)

        for location in ["London", "Madrid", "London"]:
            await cached.get_current_weather(location)

        assert self.asked(provider) == ["London", "Madrid", "London"]


class TestInvalidBounds:
    """The decorator refuses sizes and lifetimes that would break it."""

    @pytest.mark.parametrize("max_size", [0, -1])
    def test_a_max_size_below_one_is_rejected(self, provider, max_size):
        with pytest.raises(ValueError, match="max_size"):
            CachedWeatherProvider(provider, ttl_seconds=TTL_SECONDS, max_size=max_size)

    def test_a_negative_ttl_is_rejected(self, provider):
        with pytest.raises(ValueError, match="ttl_seconds"):
            CachedWeatherProvider(provider, ttl_seconds=-1, max_size=MAX_SIZE)

    def test_the_smallest_valid_bounds_are_accepted(self, provider):
        CachedWeatherProvider(provider, ttl_seconds=0, max_size=1)
