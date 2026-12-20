"""Composition root for dependency injection."""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
from sqlalchemy import URL
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    GetForecastWeatherService,
    GetQueryHistoryService,
)
from weather_analytics_dashboard.config import Settings, get_settings, setup_logging
from weather_analytics_dashboard.config.constants import (
    MAX_HISTORY_ENTRIES_PER_PLACE,
    MAX_RETRY_WAIT_SECONDS,
)
from weather_analytics_dashboard.domain import (
    HistoryRepositoryPort,
    WeatherProviderPort,
)
from weather_analytics_dashboard.infrastructure.geocoding import GeocodingService
from weather_analytics_dashboard.infrastructure.history import SqliteHistoryRepository
from weather_analytics_dashboard.infrastructure.http import HttpClient, RateLimiter
from weather_analytics_dashboard.infrastructure.weather_providers import (
    CachedWeatherProvider,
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
        weather_provider: Weather provider behind its cache, typed as its domain port
        history_engine: Engine on the history database; disposed by aclose()
        history_repository: Query history, typed as its domain port
        get_current_weather_service: Current weather use case
        get_forecast_weather_service: Daily forecast use case
        get_query_history_service: Query history use case
    """

    settings: Settings
    http_client: httpx.AsyncClient
    weather_provider: WeatherProviderPort
    history_engine: AsyncEngine
    history_repository: HistoryRepositoryPort
    get_current_weather_service: GetCurrentWeatherService
    get_forecast_weather_service: GetForecastWeatherService
    get_query_history_service: GetQueryHistoryService

    async def aclose(self) -> None:
        """Release the resources the container owns: HTTP client and database."""
        await self.http_client.aclose()
        await self.history_engine.dispose()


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
    if settings is None:
        settings = get_settings()  # Cached validated settings

    setup_logging(settings)

    logger.info("Bootstrapping Weather Analytics Dashboard...")

    logger.info("Environment: %s", settings.environment)
    logger.info("Log level: %s", settings.log_level)
    logger.info("Configuration loaded successfully")

    # Redirects are not followed: adapters treat 3xx as an invalid response.
    http_client = httpx.AsyncClient(
        timeout=settings.request_timeout_seconds,
        follow_redirects=False,
    )
    # One instance for every outbound call, so the rate limit is global. It retries
    # transient failures (transport errors, 5xx); RETRY_MAX_ATTEMPTS=0 disables
    # the retries.
    api_client = HttpClient(
        http_client,
        max_retries=settings.retry_max_attempts,
        initial_wait_seconds=settings.retry_initial_wait_seconds,
        max_wait_seconds=MAX_RETRY_WAIT_SECONDS,
        rate_limiter=RateLimiter(settings.rate_limit_rpm),
    )
    geocoding_service = GeocodingService(
        http_client=api_client,
        base_url=settings.geocoding_api_url,
        cache_ttl_seconds=settings.cache_ttl_geocoding_seconds,
        cache_max_size=settings.cache_max_size_geocoding,
    )

    # The cache wraps the adapter (ADR-014) and is what the use cases receive.
    weather_provider = CachedWeatherProvider(
        OpenMeteoAdapter(
            http_client=api_client,
            base_url=settings.weather_api_url,
            geocoding_service=geocoding_service,
        ),
        ttl_seconds=settings.cache_ttl_weather_seconds,
        max_size=settings.cache_max_size_weather,
    )

    # Opens no connection: the repository creates the database on first use.
    # Built from its parts, so a "?" in the path is not read as URL parameters.
    history_engine = create_async_engine(
        URL.create("sqlite+aiosqlite", database=str(settings.history_database_path))
    )
    history_repository = SqliteHistoryRepository(
        history_engine, MAX_HISTORY_ENTRIES_PER_PLACE
    )

    # One clock for both use cases: the real time, aware and in UTC.
    def clock() -> datetime:
        return datetime.now(UTC)

    get_current_weather_service = GetCurrentWeatherService(
        weather_provider, history_repository, clock
    )
    get_forecast_weather_service = GetForecastWeatherService(
        weather_provider, history_repository, clock
    )
    get_query_history_service = GetQueryHistoryService(history_repository)

    container = Container(
        settings=settings,
        http_client=http_client,
        weather_provider=weather_provider,
        history_engine=history_engine,
        history_repository=history_repository,
        get_current_weather_service=get_current_weather_service,
        get_forecast_weather_service=get_forecast_weather_service,
        get_query_history_service=get_query_history_service,
    )

    logger.info("✅ Dependency graph built successfully")
    return container
