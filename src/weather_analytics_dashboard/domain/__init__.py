"""Domain layer for Weather Analytics Dashboard."""

from .exceptions import (
    DomainError,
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
    "WeatherProviderError",
    "WeatherProviderUnavailableError",
    "WeatherProviderRateLimitError",
    "WeatherProviderInvalidRequestError",
    "WeatherProviderInvalidResponseError",
    "LocationNotFoundError",
]
