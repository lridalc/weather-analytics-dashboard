"""Domain layer for Weather Analytics Dashboard."""

from .exceptions import (
    LocationNotFoundError,
    WeatherProviderError,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from .models import ResolvedLocation, WeatherData
from .ports import WeatherProviderPort

__all__ = [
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
