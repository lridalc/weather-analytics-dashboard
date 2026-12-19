"""Composition root for dependency injection."""

import logging
from dataclasses import dataclass

import httpx

from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    GetForecastWeatherService,
)
from weather_analytics_dashboard.config import Settings, get_settings, setup_logging
from weather_analytics_dashboard.domain import WeatherProviderPort
from weather_analytics_dashboard.infrastructure.geocoding import GeocodingService
from weather_analytics_dashboard.infrastructure.weather_providers import (
    OpenMeteoAdapter,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Container:
    """Container holding all application dependencies.

    This is an immutable data holder. All dependencies are built in the bootstrap
    function and stored here. Constructor injection is used throughout the application.

    Attributes:
        settings: Application configuration
        http_client: HTTP client shared by every outbound adapter; closed by aclose()
        weather_provider: Weather provider, typed as its domain port
        get_current_weather_service: Current weather use case
        get_forecast_weather_service: Daily forecast use case
    """

    settings: Settings
    http_client: httpx.AsyncClient
    weather_provider: WeatherProviderPort
    get_current_weather_service: GetCurrentWeatherService
    get_forecast_weather_service: GetForecastWeatherService

    async def aclose(self) -> None:
        """Release the resources the container owns, such as the HTTP client."""
        await self.http_client.aclose()


def bootstrap(settings: Settings | None = None) -> Container:
    """Build the application dependency graph.

    This is the COMPOSITION ROOT. All object construction happens here.
    Its only side effects are the logging setup, which is idempotent, and reading
    the .env file when no settings are given. It makes no network calls, but the
    container owns an open HTTP client: the caller must await container.aclose().

    Args:
        settings: Optional Settings override for testing.
                 If None, loads from environment/.env file.

    Returns:
        Container: Fully constructed dependency container.

    Raises:
        ConfigurationError: If configuration validation fails (via get_settings).
    """
    # 1. Load configuration
    if settings is None:
        settings = get_settings()  # Cached validated settings

    assert settings is not None

    # 2. Configure logging (idempotent - safe to call multiple times)
    setup_logging(settings)

    logger.info("Bootstrapping Weather Analytics Dashboard...")

    logger.info("Environment: %s", settings.environment)
    logger.info("Log level: %s", settings.log_level)
    logger.info("Configuration loaded successfully")

    # 3. Build Infrastructure Layer
    # No retries until v0.5.0: a failed call raises WeatherProviderUnavailableError.
    # Redirects are not followed: adapters treat 3xx as an invalid response.
    http_client = httpx.AsyncClient(
        timeout=settings.request_timeout_seconds,
        follow_redirects=False,
    )
    geocoding_service = GeocodingService(
        http_client=http_client,
        base_url=settings.geocoding_api_url,
        cache_ttl_seconds=settings.cache_ttl_geocoding_seconds,
        cache_max_size=settings.cache_max_size,
    )

    # 4. Build Weather Provider (infrastructure adapter behind the domain port)
    weather_provider = OpenMeteoAdapter(
        http_client=http_client,
        base_url=settings.weather_api_url,
        geocoding_service=geocoding_service,
    )

    # 5. Build Repositories (in future phases)

    # 6. Build Application Services
    get_current_weather_service = GetCurrentWeatherService(weather_provider)
    get_forecast_weather_service = GetForecastWeatherService(weather_provider)

    # 7. Assemble and return container
    container = Container(
        settings=settings,
        http_client=http_client,
        weather_provider=weather_provider,
        get_current_weather_service=get_current_weather_service,
        get_forecast_weather_service=get_forecast_weather_service,
    )

    logger.info("✅ Dependency graph built successfully")
    return container
