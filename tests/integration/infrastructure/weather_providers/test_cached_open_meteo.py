"""Integration tests for CachedWeatherProvider over the real Open-Meteo chain.

The decorator wraps a real OpenMeteoAdapter and a real GeocodingService, over the
shared HttpClient, with pytest-httpx standing in for the network. What is counted is
what leaves the process: the requests that reach each API.
"""

import re

import httpx
import pytest

from weather_analytics_dashboard.domain import ProviderUnavailableError
from weather_analytics_dashboard.infrastructure.geocoding import GeocodingService
from weather_analytics_dashboard.infrastructure.http import HttpClient, RateLimiter
from weather_analytics_dashboard.infrastructure.weather_providers import (
    CachedWeatherProvider,
    OpenMeteoAdapter,
)

# High enough that no test reaches the local rate limit.
UNREACHABLE_RATE_LIMIT = 1_000_000
GEOCODING_URL = "https://geocoding.test/v1"
WEATHER_URL = "https://weather.test/v1"
WEATHER_TTL_SECONDS = 300
GEOCODING_TTL_SECONDS = 7 * 24 * 60 * 60
CACHE_MAX_SIZE = 10
GEOCODING_ANSWER = {
    "results": [{"name": "Madrid", "latitude": 40.4165, "longitude": -3.70256}]
}


def current_answer(temperature: float) -> dict[str, object]:
    """Build an Open-Meteo answer for the current weather."""
    return {"current": {"time": "2026-12-20T10:00", "temperature_2m": temperature}}


def forecast_answer(temperature: float) -> dict[str, object]:
    """Build an Open-Meteo answer for a one-day forecast."""
    return {
        "timezone": "Europe/Madrid",
        "daily": {
            "time": ["2026-12-20"],
            "temperature_2m_min": [temperature],
            "temperature_2m_max": [temperature],
            "temperature_2m_mean": [temperature],
        },
    }


def add_geocoding(httpx_mock) -> None:
    """Register one successful answer from the geocoding API."""
    httpx_mock.add_response(
        url=re.compile(rf"{re.escape(GEOCODING_URL)}/search.*"),
        json=GEOCODING_ANSWER,
    )


def add_weather(httpx_mock, **response) -> None:
    """Register one answer from the weather API."""
    httpx_mock.add_response(
        url=re.compile(rf"{re.escape(WEATHER_URL)}/forecast.*"), **response
    )


def requests_to(httpx_mock, base_url: str) -> list[httpx.Request]:
    """Return the requests that reached one API."""
    return [r for r in httpx_mock.get_requests() if str(r.url).startswith(base_url)]


class FakeClock:
    """A clock that only moves when the test says so."""

    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    """Create the clock the weather cache reads."""
    return FakeClock()


@pytest.fixture
async def cached(clock):
    """Build the cache over the real adapter and geocoding service."""
    async with httpx.AsyncClient() as httpx_client:
        http_client = HttpClient(
            httpx_client,
            max_retries=0,
            initial_wait_seconds=0,
            max_wait_seconds=0,
            rate_limiter=RateLimiter(UNREACHABLE_RATE_LIMIT),
        )
        geocoding = GeocodingService(
            http_client=http_client,
            base_url=GEOCODING_URL,
            cache_ttl_seconds=GEOCODING_TTL_SECONDS,
            cache_max_size=CACHE_MAX_SIZE,
        )
        adapter = OpenMeteoAdapter(
            http_client=http_client,
            base_url=WEATHER_URL,
            geocoding_service=geocoding,
        )
        yield CachedWeatherProvider(
            adapter,
            ttl_seconds=WEATHER_TTL_SECONDS,
            max_size=CACHE_MAX_SIZE,
            clock=clock,
        )


class TestHits:
    """A repeated request does not leave the process."""

    async def test_repeated_current_weather_makes_one_request_to_each_api(
        self, cached, httpx_mock
    ):
        add_geocoding(httpx_mock)
        add_weather(httpx_mock, json=current_answer(8.5))

        first = await cached.get_current_weather("Madrid")
        second = await cached.get_current_weather("Madrid")

        assert second == first
        assert len(requests_to(httpx_mock, GEOCODING_URL)) == 1
        assert len(requests_to(httpx_mock, WEATHER_URL)) == 1

    async def test_repeated_forecast_makes_one_request_to_each_api(
        self, cached, httpx_mock
    ):
        add_geocoding(httpx_mock)
        add_weather(httpx_mock, json=forecast_answer(4.0))

        first = await cached.get_forecast_weather("Madrid", 1)
        second = await cached.get_forecast_weather("Madrid", 1)

        assert second == first
        assert len(requests_to(httpx_mock, WEATHER_URL)) == 1


class TestMisses:
    """A different request, or a stale one, reaches the weather API."""

    async def test_another_location_makes_its_own_requests(self, cached, httpx_mock):
        add_geocoding(httpx_mock)
        add_geocoding(httpx_mock)
        add_weather(httpx_mock, json=current_answer(8.5))
        add_weather(httpx_mock, json=current_answer(14.0))

        await cached.get_current_weather("Madrid")
        paris = await cached.get_current_weather("Paris")

        assert paris.temperature == 14.0
        assert len(requests_to(httpx_mock, WEATHER_URL)) == 2

    async def test_an_expired_entry_asks_the_weather_api_but_not_geocoding(
        self, cached, httpx_mock, clock
    ):
        add_geocoding(httpx_mock)
        add_weather(httpx_mock, json=current_answer(8.5))
        add_weather(httpx_mock, json=current_answer(9.5))
        await cached.get_current_weather("Madrid")
        clock.now += WEATHER_TTL_SECONDS

        weather = await cached.get_current_weather("Madrid")

        assert weather.temperature == 9.5
        assert len(requests_to(httpx_mock, WEATHER_URL)) == 2
        assert len(requests_to(httpx_mock, GEOCODING_URL)) == 1


class TestFailures:
    """A failed request is not remembered."""

    async def test_a_failure_is_not_cached(self, cached, httpx_mock):
        add_geocoding(httpx_mock)
        add_weather(httpx_mock, status_code=503)
        add_weather(httpx_mock, json=current_answer(8.5))

        with pytest.raises(ProviderUnavailableError):
            await cached.get_current_weather("Madrid")
        weather = await cached.get_current_weather("Madrid")

        assert weather.temperature == 8.5
        assert len(requests_to(httpx_mock, WEATHER_URL)) == 2
