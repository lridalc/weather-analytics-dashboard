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
    return CachedWeatherProvider(provider, ttl_seconds=TTL_SECONDS, clock=clock)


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
        cached = CachedWeatherProvider(provider, ttl_seconds=0, clock=clock)

        await cached.get_current_weather("London")
        await cached.get_current_weather("London")

        assert len(provider.current_calls) == 2
