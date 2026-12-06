"""Domain layer for Weather Analytics Dashboard."""

from .exceptions import (
    LocationNotFoundError,
    WeatherProviderError,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from .models import DailyForecast, ForecastData, ResolvedLocation, WeatherData
from .ports import WeatherProviderPort

__all__ = [
    "DailyForecast",
    "ForecastData",
    "ResolvedLocation",
    "WeatherData",
    "WeatherProviderPort",
    "WeatherProviderError",
    "WeatherProviderUnavailableError",
    "WeatherProviderRateLimitError",
    "WeatherProviderInvalidRequestError",
    "WeatherProviderInvalidResponseError",
    "LocationNotFoundError",
]
