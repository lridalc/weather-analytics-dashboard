"""Application settings configuration using Pydantic Settings."""

import logging
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .constants import (
    DEFAULT_CACHE_MAX_SIZE_GEOCODING,
    DEFAULT_CACHE_MAX_SIZE_WEATHER,
    DEFAULT_CACHE_TTL_GEOCODING_SECONDS,
    DEFAULT_CACHE_TTL_WEATHER_SECONDS,
    DEFAULT_ENVIRONMENT,
    DEFAULT_HISTORY_DATABASE_PATH,
    DEFAULT_LOG_LEVEL,
    DEFAULT_RATE_LIMIT_RPM,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
    DEFAULT_RETRY_INITIAL_WAIT_SECONDS,
    DEFAULT_RETRY_MAX_ATTEMPTS,
    LOG_FORMAT,
    MAX_RETRY_ATTEMPTS,
    MAX_RETRY_WAIT_SECONDS,
    Environment,
    LogLevel,
)
from .exceptions import ConfigurationError

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Weather Analytics Dashboard configuration settings.

    All settings can be configured via environment variables or .env file. An
    unknown name in the .env file stops the startup, so a renamed or misspelled
    variable is not dropped without a word; an unknown system environment variable
    is ignored, since that environment belongs to every program.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        case_sensitive=False,
    )

    # Weather provider
    weather_api_url: str = "https://api.open-meteo.com/v1"

    # Geocoding provider
    geocoding_api_url: str = "https://geocoding-api.open-meteo.com/v1"

    @field_validator("weather_api_url", "geocoding_api_url")
    @classmethod
    def _check_provider_url(cls, url: str) -> str:
        """Reject a URL httpx cannot call, and drop a trailing slash.

        Checked here so a misconfigured URL fails at startup as a configuration
        error, instead of on every request as a provider outage.
        """
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError("must be an http or https URL with a host")
        return url.rstrip("/")

    # Rate limiting
    rate_limit_rpm: int = Field(
        default=DEFAULT_RATE_LIMIT_RPM,
        title="Rate limit RPM",
        description="Max requests per minute",
        ge=1,
    )

    # Caching
    cache_ttl_weather_seconds: int = Field(
        default=DEFAULT_CACHE_TTL_WEATHER_SECONDS,
        title="Weather data cache TTL",
        description="Weather data cache TTL in seconds (0 to disable)",
        ge=0,
    )

    cache_ttl_geocoding_seconds: int = Field(
        default=DEFAULT_CACHE_TTL_GEOCODING_SECONDS,
        title="Geocoding data cache TTL",
        description="Geocoding data cache TTL in seconds (0 to disable)",
        ge=0,
    )

    cache_max_size_weather: int = Field(
        default=DEFAULT_CACHE_MAX_SIZE_WEATHER,
        title="Weather data cache max size",
        description="Maximum number of entries in the weather cache (FIFO eviction)",
        ge=1,
    )

    cache_max_size_geocoding: int = Field(
        default=DEFAULT_CACHE_MAX_SIZE_GEOCODING,
        title="Geocoding data cache max size",
        description="Maximum number of entries in the geocoding cache (FIFO eviction)",
        ge=1,
    )

    # Resiliency
    request_timeout_seconds: int = Field(
        default=DEFAULT_REQUEST_TIMEOUT_SECONDS,
        title="Request timeout seconds",
        description=(
            "Timeout in seconds for each phase of an HTTP request (connect, read, "
            "write, pool), not for the whole request"
        ),
        ge=1,
    )

    retry_max_attempts: int = Field(
        default=DEFAULT_RETRY_MAX_ATTEMPTS,
        title="Retry max attempts",
        description=(
            "Retries after the first attempt for transient HTTP failures (0 to disable)"
        ),
        ge=0,
        le=MAX_RETRY_ATTEMPTS,
    )

    retry_initial_wait_seconds: int = Field(
        default=DEFAULT_RETRY_INITIAL_WAIT_SECONDS,
        title="Retry initial wait seconds",
        description=(
            "Seconds before the first retry; the wait doubles each time, never above "
            "the largest wait (exponential backoff, 0 for no delay)"
        ),
        ge=0,
        le=MAX_RETRY_WAIT_SECONDS,
    )

    # History
    history_database_path: Path = Field(
        default=DEFAULT_HISTORY_DATABASE_PATH,
        title="History database path",
        description=(
            "SQLite file that keeps the query history; its folder is created on "
            "first use"
        ),
    )

    # Observability
    environment: Environment = Field(
        default=DEFAULT_ENVIRONMENT,
        title="Environment",
        description="Execution environment",
    )

    log_level: LogLevel = Field(
        default=DEFAULT_LOG_LEVEL,
        title="Log level",
        description="Logging verbosity level",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get cached settings instance.

    Returns:
        Settings: Cached application settings.

    Raises:
        ConfigurationError: If required settings are missing or invalid.
    """
    try:
        return Settings()
    except ValidationError as e:
        # setup_logging() needs valid settings, so the fatal error gets its own
        # minimal configuration
        logging.basicConfig(
            level=logging.CRITICAL,
            format=LOG_FORMAT,
            stream=sys.stderr,
            force=True,
        )

        # Log the fatal error
        logger.critical("=" * 60)
        logger.critical("❌ FATAL: Configuration validation failed")
        logger.critical("=" * 60)
        logger.critical("Please fix the following errors in your .env file:")

        for error in e.errors():
            loc = " -> ".join(str(loc).upper() for loc in error["loc"])
            msg = error["msg"]
            logger.critical("  • %s: %s", loc, msg)

        logger.critical("=" * 60)
        logger.critical("💡 Tip: Copy .env.example to .env")
        logger.critical("=" * 60)

        raise ConfigurationError() from e
