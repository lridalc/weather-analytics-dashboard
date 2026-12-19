"""Domain layer for Weather Analytics Dashboard."""

from .exceptions import (
    DomainError,
    HistoryStorageError,
    LocationNotFoundError,
    ProviderError,
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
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
    "ProviderError",
    "ProviderInvalidRequestError",
    "ProviderInvalidResponseError",
    "ProviderRateLimitError",
    "ProviderUnavailableError",
    "ResolvedLocation",
    "WeatherData",
    "WeatherProviderPort",
]
