"""
Integration tests for bootstrap composition root.

These tests validate that the application is correctly wired together:

- Bootstrap acts as the composition root
- Settings are correctly injected or loaded
- No mutation of input objects occurs
- Basic observability (logging) is triggered

We explicitly avoid testing:
- Logging internals (covered elsewhere)
- Settings validation (covered elsewhere)
- Caching behavior (covered elsewhere)
"""

import httpx
import pytest

from weather_analytics_dashboard.application import GetCurrentWeatherService
from weather_analytics_dashboard.bootstrap import Container, bootstrap
from weather_analytics_dashboard.infrastructure.weather_providers import (
    OpenMeteoAdapter,
)


class TestBootstrap:
    """Integration tests for application bootstrap."""

    # =========================================================================
    # CORE BEHAVIOR
    # =========================================================================

    def test_bootstrap_returns_app_container(self, settings):
        """bootstrap() should return a valid Container."""
        container = bootstrap(settings=settings)

        assert isinstance(container, Container)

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

    def test_bootstrap_returns_new_container_each_call(self, settings):
        """Each bootstrap call should return a new container instance."""
        container1 = bootstrap(settings=settings)
        container2 = bootstrap(settings=settings)

        assert container1 is not container2

    def test_bootstrap_does_not_mutate_settings(self, settings):
        """bootstrap() must not modify the provided Settings object."""
        original_rate_limit_rpm = settings.rate_limit_rpm
        original_log_level = settings.log_level

        bootstrap(settings=settings)

        assert settings.rate_limit_rpm == original_rate_limit_rpm
        assert settings.log_level == original_log_level

    def test_bootstrap_is_deterministic(self, settings):
        """bootstrap() should behave deterministically for the same input."""
        container1 = bootstrap(settings=settings)
        container2 = bootstrap(settings=settings)

        assert container1.settings.environment == container2.settings.environment
        assert container1.settings.log_level == container2.settings.log_level

    # =========================================================================
    # LOGGING (INTEGRATION SIGNAL ONLY)
    # =========================================================================

    def test_bootstrap_emits_startup_logs(self, settings, caplog):
        """bootstrap() should emit basic startup logs."""
        bootstrap(settings=settings)

        messages = [record.message for record in caplog.records]

        assert any("Bootstrapping" in msg for msg in messages)
        assert any("Configuration loaded successfully" in msg for msg in messages)

    # =========================================================================
    # MINIMAL DEPENDENCY GRAPH
    # =========================================================================

    def test_bootstrap_builds_valid_container(self, settings):
        """bootstrap() should construct a valid dependency container."""
        container = bootstrap(settings=settings)

        assert hasattr(container, "settings")
        assert container.settings is not None

    # =========================================================================
    # ERROR PROPAGATION
    # =========================================================================

    def test_bootstrap_propagates_configuration_errors(self, monkeypatch):
        """bootstrap() should propagate configuration errors."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "invalid-value")

        from weather_analytics_dashboard.config import ConfigurationError

        with pytest.raises(ConfigurationError):
            bootstrap()


class TestWiring:
    """Infrastructure built by bootstrap(): provider, shared HTTP client, shutdown."""

    def test_container_holds_open_meteo_adapter_as_weather_provider(self, settings):
        """bootstrap() should wire OpenMeteoAdapter as the weather provider."""
        container = bootstrap(settings=settings)

        assert isinstance(container.weather_provider, OpenMeteoAdapter)

    def test_container_holds_get_current_weather_service(self, settings):
        """bootstrap() should build the current weather use case."""
        container = bootstrap(settings=settings)

        assert isinstance(
            container.get_current_weather_service, GetCurrentWeatherService
        )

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
