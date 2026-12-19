"""Domain layer for Weather Analytics Dashboard."""

from .exceptions import (
    DomainError,
    HistoryStorageError,
    LocationNotFoundError,
    WeatherProviderError,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from .models import (
    DailyForecast,
    ForecastData,
    HistoryEntry,
    ResolvedLocation,
    WeatherData,
)
from .ports import HistoryRepositoryPort, WeatherProviderPort

__all__ = [
    "DailyForecast",
    "ForecastData",
    "HistoryEntry",
    "ResolvedLocation",
    "WeatherData",
    "HistoryRepositoryPort",
    "WeatherProviderPort",
    "DomainError",
    "HistoryStorageError",
    "WeatherProviderError",
    "WeatherProviderUnavailableError",
    "WeatherProviderRateLimitError",
    "WeatherProviderInvalidRequestError",
    "WeatherProviderInvalidResponseError",
    "LocationNotFoundError",
]
