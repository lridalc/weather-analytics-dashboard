"""Integration tests for bootstrap composition root.

We explicitly avoid testing:
- Logging internals (covered elsewhere)
- Settings validation (covered elsewhere)
- Caching behavior (covered elsewhere)
"""

from datetime import UTC, datetime

import httpx
import pytest

from weather_analytics_dashboard import bootstrap as bootstrap_module
from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    GetForecastWeatherService,
    GetQueryHistoryService,
)
from weather_analytics_dashboard.bootstrap import Container, bootstrap
from weather_analytics_dashboard.config import ConfigurationError
from weather_analytics_dashboard.config.constants import MAX_RETRY_WAIT_SECONDS
from weather_analytics_dashboard.domain import (
    HistoryEntry,
    ProviderRateLimitError,
    ResolvedLocation,
    WeatherData,
)
from weather_analytics_dashboard.infrastructure.history import SqliteHistoryRepository
from weather_analytics_dashboard.infrastructure.http import HttpClient
from weather_analytics_dashboard.infrastructure.weather_providers import (
    CachedWeatherProvider,
)

MADRID_GEOCODING = {
    "results": [{"name": "Madrid", "latitude": 40.4165, "longitude": -3.70256}]
}


class TestContainer:
    """bootstrap() returns a new Container on each call."""

    def test_bootstrap_returns_app_container(self, settings):
        """bootstrap() should return a valid Container."""
        container = bootstrap(settings=settings)

        assert isinstance(container, Container)

    def test_bootstrap_returns_new_container_each_call(self, settings):
        """Each bootstrap call should return a new container instance."""
        container1 = bootstrap(settings=settings)
        container2 = bootstrap(settings=settings)

        assert container1 is not container2


class TestSettingsSource:
    """bootstrap() uses the given settings or loads them, without changing them."""

    def test_bootstrap_uses_provided_settings(self, settings):
        """bootstrap() should use explicitly provided settings."""
        container = bootstrap(settings=settings)

        assert container.settings is settings

    def test_bootstrap_loads_settings_when_not_provided(self, monkeypatch):
        """bootstrap() should load settings from environment if not provided."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "1")

        container = bootstrap()

        assert container.settings.rate_limit_rpm == 1

    def test_bootstrap_accepts_none_settings(self, monkeypatch):
        """bootstrap(settings=None) should behave like no settings provided."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "1")

        container = bootstrap(settings=None)

        assert container.settings.rate_limit_rpm == 1

    def test_bootstrap_does_not_mutate_settings(self, settings):
        """bootstrap() must not modify the provided Settings object."""
        original_rate_limit_rpm = settings.rate_limit_rpm
        original_log_level = settings.log_level

        bootstrap(settings=settings)

        assert settings.rate_limit_rpm == original_rate_limit_rpm
        assert settings.log_level == original_log_level

    def test_bootstrap_propagates_configuration_errors(self, monkeypatch):
        """bootstrap() should propagate configuration errors."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "invalid-value")
        with pytest.raises(ConfigurationError):
            bootstrap()


class TestStartupLogs:
    """bootstrap() logs its startup."""

    def test_bootstrap_emits_startup_logs(self, settings, caplog):
        """bootstrap() should emit basic startup logs."""
        bootstrap(settings=settings)

        messages = [record.message for record in caplog.records]

        assert any("Bootstrapping" in msg for msg in messages)
        assert any("Configuration loaded successfully" in msg for msg in messages)


class TestWiring:
    """Infrastructure built by bootstrap(): provider, shared HTTP client, shutdown."""

    def test_container_holds_the_weather_provider_behind_its_cache(self, settings):
        """bootstrap() should wire the weather provider wrapped in the cache."""
        container = bootstrap(settings=settings)

        assert isinstance(container.weather_provider, CachedWeatherProvider)

    def test_container_holds_get_current_weather_service(self, settings):
        """bootstrap() should build the current weather use case."""
        container = bootstrap(settings=settings)

        assert isinstance(
            container.get_current_weather_service, GetCurrentWeatherService
        )

    def test_container_holds_get_forecast_weather_service(self, settings):
        """bootstrap() should build the forecast use case."""
        container = bootstrap(settings=settings)

        assert isinstance(
            container.get_forecast_weather_service, GetForecastWeatherService
        )

    async def test_query_history_service_reads_the_history_repository(self, settings):
        """bootstrap() should build the history use case on the wired repository."""
        container = bootstrap(settings=settings)
        entry = HistoryEntry(
            queried_at=datetime(2026, 12, 19, 9, tzinfo=UTC),
            result=WeatherData(
                location="Madrid",
                resolved_location=ResolvedLocation(
                    name="Madrid", region="Madrid", country_code="ES"
                ),
                temperature=8.5,
                timestamp=datetime(2026, 12, 19, 9, tzinfo=UTC),
            ),
        )

        try:
            await container.history_repository.save(entry)
            entries = await container.get_query_history_service.execute("Madrid")
        finally:
            await container.aclose()

        assert isinstance(container.get_query_history_service, GetQueryHistoryService)
        assert entries == (entry,)

    async def test_lookup_goes_through_geocoding_then_weather_urls_from_settings(
        self, isolated_settings, httpx_mock
    ):
        """The wired provider should call geocoding, then forecast, at settings URLs."""
        settings = isolated_settings(
            geocoding_api_url="https://geocoding.test/v1",
            weather_api_url="https://weather.test/v1",
        )
        httpx_mock.add_response(
            json={
                "results": [
                    {"name": "Madrid", "latitude": 40.4165, "longitude": -3.70256}
                ]
            }
        )
        httpx_mock.add_response(
            json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 8.5}}
        )
        container = bootstrap(settings=settings)

        weather = await container.weather_provider.get_current_weather("Madrid")

        requested = [(r.url.host, r.url.path) for r in httpx_mock.get_requests()]
        assert requested == [
            ("geocoding.test", "/v1/search"),
            ("weather.test", "/v1/forecast"),
        ]
        assert weather.temperature == 8.5

    async def test_a_repeated_lookup_is_answered_from_the_weather_cache(
        self, isolated_settings, httpx_mock
    ):
        """The wired provider should answer a repeated lookup from the cache."""
        settings = isolated_settings(
            geocoding_api_url="https://geocoding.test/v1",
            weather_api_url="https://weather.test/v1",
        )
        httpx_mock.add_response(json=MADRID_GEOCODING)
        httpx_mock.add_response(
            json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 8.5}}
        )
        container = bootstrap(settings=settings)

        try:
            await container.weather_provider.get_current_weather("Madrid")
            await container.weather_provider.get_current_weather("Madrid")
        finally:
            await container.aclose()

        assert len(httpx_mock.get_requests()) == 2

    async def test_a_weather_ttl_of_zero_turns_the_cache_off(
        self, isolated_settings, httpx_mock
    ):
        """CACHE_TTL_WEATHER_SECONDS=0 should send every lookup to the weather API."""
        settings = isolated_settings(
            cache_ttl_weather_seconds=0,
            geocoding_api_url="https://geocoding.test/v1",
            weather_api_url="https://weather.test/v1",
        )
        httpx_mock.add_response(json=MADRID_GEOCODING)
        for temperature in (8.5, 9.5):
            httpx_mock.add_response(
                json={
                    "current": {
                        "time": "2026-11-28T10:00",
                        "temperature_2m": temperature,
                    }
                }
            )
        container = bootstrap(settings=settings)

        try:
            await container.weather_provider.get_current_weather("Madrid")
            second = await container.weather_provider.get_current_weather("Madrid")
        finally:
            await container.aclose()

        assert second.temperature == 9.5

    async def test_each_cache_gets_its_own_size_from_settings(
        self, isolated_settings, httpx_mock
    ):
        """The weather cache should hold what CACHE_MAX_SIZE_WEATHER says."""
        settings = isolated_settings(
            cache_max_size_weather=1,
            cache_max_size_geocoding=10,
            geocoding_api_url="https://geocoding.test/v1",
            weather_api_url="https://weather.test/v1",
        )
        for _ in range(2):
            httpx_mock.add_response(json=MADRID_GEOCODING)
            httpx_mock.add_response(
                json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 8.5}}
            )
        httpx_mock.add_response(
            json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 8.5}}
        )
        container = bootstrap(settings=settings)

        try:
            for location in ["Madrid", "Paris", "Madrid"]:
                await container.weather_provider.get_current_weather(location)
        finally:
            await container.aclose()

        hosts = [r.url.host for r in httpx_mock.get_requests()]
        # Paris pushed Madrid out of the one-entry weather cache, but the geocoding
        # cache, bigger, still knew Madrid: three weather requests, two geocoding.
        assert hosts.count("weather.test") == 3
        assert hosts.count("geocoding.test") == 2

    async def test_the_geocoding_cache_gets_its_size_from_settings(
        self, isolated_settings, httpx_mock
    ):
        """The geocoding cache should hold what CACHE_MAX_SIZE_GEOCODING says."""
        settings = isolated_settings(
            cache_ttl_weather_seconds=0,
            cache_max_size_weather=10,
            cache_max_size_geocoding=1,
            geocoding_api_url="https://geocoding.test/v1",
            weather_api_url="https://weather.test/v1",
        )
        for _ in range(3):
            httpx_mock.add_response(json=MADRID_GEOCODING)
            httpx_mock.add_response(
                json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 8.5}}
            )
        container = bootstrap(settings=settings)

        try:
            for location in ["Madrid", "Paris", "Madrid"]:
                await container.weather_provider.get_current_weather(location)
        finally:
            await container.aclose()

        hosts = [r.url.host for r in httpx_mock.get_requests()]
        # With the weather cache off, every lookup reaches geocoding unless its own
        # one-entry cache still holds the place: Paris evicts Madrid.
        assert hosts.count("geocoding.test") == 3

    async def test_provider_retries_a_transient_failure_from_settings(
        self, isolated_settings, httpx_mock
    ):
        """The wired provider should retry a 5xx as many times as the settings say."""
        settings = isolated_settings(
            retry_max_attempts=1,
            retry_initial_wait_seconds=0,
            geocoding_api_url="https://geocoding.test/v1",
            weather_api_url="https://weather.test/v1",
        )
        httpx_mock.add_response(json=MADRID_GEOCODING)
        httpx_mock.add_response(status_code=503)
        httpx_mock.add_response(
            json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 8.5}}
        )
        container = bootstrap(settings=settings)

        try:
            weather = await container.weather_provider.get_current_weather("Madrid")
        finally:
            await container.aclose()

        assert weather.temperature == 8.5
        weather_requests = [
            r for r in httpx_mock.get_requests() if r.url.host == "weather.test"
        ]
        assert len(weather_requests) == 2

    async def test_http_client_gets_its_retry_settings(
        self, isolated_settings, monkeypatch
    ):
        """The shared client should get both retry settings and the wait cap."""
        built: list[dict[str, object]] = []

        class RecordingHttpClient(HttpClient):
            def __init__(self, *args, **kwargs):
                built.append(kwargs)
                super().__init__(*args, **kwargs)

        monkeypatch.setattr(bootstrap_module, "HttpClient", RecordingHttpClient)
        settings = isolated_settings(retry_max_attempts=4, retry_initial_wait_seconds=3)

        container = bootstrap(settings=settings)
        await container.aclose()

        (kwargs,) = built
        assert kwargs["max_retries"] == 4
        assert kwargs["initial_wait_seconds"] == 3
        assert kwargs["max_wait_seconds"] == MAX_RETRY_WAIT_SECONDS

    async def test_rate_limit_from_settings_is_shared_by_both_services(
        self, isolated_settings, httpx_mock
    ):
        """One request per minute should let geocoding through and stop the weather."""
        settings = isolated_settings(
            rate_limit_rpm=1,
            geocoding_api_url="https://geocoding.test/v1",
            weather_api_url="https://weather.test/v1",
        )
        httpx_mock.add_response(json=MADRID_GEOCODING)
        container = bootstrap(settings=settings)

        try:
            with pytest.raises(ProviderRateLimitError):
                await container.weather_provider.get_current_weather("Madrid")
        finally:
            await container.aclose()

        requested = [r.url.host for r in httpx_mock.get_requests()]
        assert requested == ["geocoding.test"]

    async def test_current_weather_query_is_saved_to_the_history_repository(
        self, settings, httpx_mock
    ):
        """The wired use case should save each query, timed in UTC, to the history."""
        httpx_mock.add_response(
            json={
                "results": [
                    {"name": "Madrid", "latitude": 40.4165, "longitude": -3.70256}
                ]
            }
        )
        httpx_mock.add_response(
            json={"current": {"time": "2026-11-28T10:00", "temperature_2m": 8.5}}
        )
        container = bootstrap(settings=settings)

        try:
            outcome = await container.get_current_weather_service.execute("Madrid")
            entries = await container.history_repository.get_last("Madrid")
        finally:
            await container.aclose()

        assert outcome.saved
        (entry,) = entries
        assert entry.result == outcome.result
        assert entry.queried_at.tzinfo is UTC

    async def test_forecast_query_is_saved_to_the_history_repository(
        self, settings, httpx_mock
    ):
        """The wired forecast use case should save each query to the history too."""
        httpx_mock.add_response(
            json={
                "results": [
                    {"name": "Madrid", "latitude": 40.4165, "longitude": -3.70256}
                ]
            }
        )
        httpx_mock.add_response(
            json={
                "daily": {
                    "time": ["2026-12-19"],
                    "temperature_2m_min": [1.0],
                    "temperature_2m_max": [9.0],
                    "temperature_2m_mean": [5.0],
                }
            }
        )
        container = bootstrap(settings=settings)

        try:
            outcome = await container.get_forecast_weather_service.execute(
                "Madrid", days=1
            )
            entries = await container.history_repository.get_last("Madrid")
        finally:
            await container.aclose()

        assert outcome.saved
        (entry,) = entries
        assert entry.result == outcome.result
        assert entry.queried_at.tzinfo is UTC

    def test_http_client_uses_request_timeout_from_settings(self, isolated_settings):
        """The shared HTTP client should time out after request_timeout_seconds."""
        settings = isolated_settings(request_timeout_seconds=7)

        container = bootstrap(settings=settings)

        assert container.http_client.timeout == httpx.Timeout(7)

    def test_http_client_does_not_follow_redirects(self, settings):
        """The shared HTTP client should leave redirects to the adapters."""
        container = bootstrap(settings=settings)

        assert container.http_client.follow_redirects is False

    async def test_aclose_closes_http_client(self, settings):
        """Container.aclose() should close the shared HTTP client."""
        container = bootstrap(settings=settings)

        await container.aclose()

        assert container.http_client.is_closed

    def test_container_holds_sqlite_repository_as_history_repository(self, settings):
        """bootstrap() should wire SqliteHistoryRepository as the history."""
        container = bootstrap(settings=settings)

        assert isinstance(container.history_repository, SqliteHistoryRepository)

    async def test_history_repository_uses_database_path_from_settings(
        self, isolated_settings, tmp_path
    ):
        """The history should be kept in the file history_database_path names."""
        path = tmp_path / "history" / "queries.db"
        container = bootstrap(settings=isolated_settings(history_database_path=path))

        try:
            await container.history_repository.get_last("London")
        finally:
            await container.aclose()

        assert path.is_file()

    def test_history_database_path_keeps_characters_special_in_a_url(
        self, isolated_settings, tmp_path
    ):
        """A "?" in the path should stay in the path, not start URL parameters."""
        path = tmp_path / "wad?v2" / "history.db"

        container = bootstrap(settings=isolated_settings(history_database_path=path))

        assert container.history_engine.url.database == str(path)

    async def test_aclose_closes_history_database_connections(self, settings):
        """Container.aclose() should close the connections the history keeps open."""
        container = bootstrap(settings=settings)
        await container.history_repository.get_last("London")
        pool = container.history_engine.sync_engine.pool

        await container.aclose()

        assert pool.checkedin() == 0
