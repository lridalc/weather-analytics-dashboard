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
    "DomainError",
    "ForecastData",
    "HistoryEntry",
    "HistoryRepositoryPort",
    "HistoryStorageError",
    "LocationNotFoundError",
    "ResolvedLocation",
    "WeatherData",
    "WeatherProviderError",
    "WeatherProviderInvalidRequestError",
    "WeatherProviderInvalidResponseError",
    "WeatherProviderPort",
    "WeatherProviderRateLimitError",
    "WeatherProviderUnavailableError",
]
