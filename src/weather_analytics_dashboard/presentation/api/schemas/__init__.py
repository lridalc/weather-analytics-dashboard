"""API request/response schemas."""

from .errors import ErrorDetail, ErrorResponse
from .health import HealthResponse
from .history import (
    CurrentHistoryEntryResponse,
    ForecastHistoryEntryResponse,
    HistoryEntryResponse,
    PlaceHistoryResponse,
    QueryHistoryResponse,
)
from .weather import (
    CurrentWeatherResponse,
    DailyForecastResponse,
    ForecastWeatherResponse,
    ResolvedLocationResponse,
)

__all__ = [
    "CurrentHistoryEntryResponse",
    "CurrentWeatherResponse",
    "DailyForecastResponse",
    "ErrorDetail",
    "ErrorResponse",
    "ForecastHistoryEntryResponse",
    "ForecastWeatherResponse",
    "HealthResponse",
    "HistoryEntryResponse",
    "PlaceHistoryResponse",
    "QueryHistoryResponse",
    "ResolvedLocationResponse",
]
