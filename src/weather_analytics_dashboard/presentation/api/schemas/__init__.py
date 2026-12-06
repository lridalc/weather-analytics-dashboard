"""API request/response schemas."""

from .errors import ErrorDetail, ErrorResponse
from .health import HealthResponse
from .weather import (
    CurrentWeatherResponse,
    DailyForecastResponse,
    ForecastWeatherResponse,
    ResolvedLocationResponse,
)

__all__ = [
    "CurrentWeatherResponse",
    "DailyForecastResponse",
    "ErrorDetail",
    "ErrorResponse",
    "ForecastWeatherResponse",
    "HealthResponse",
    "ResolvedLocationResponse",
]
