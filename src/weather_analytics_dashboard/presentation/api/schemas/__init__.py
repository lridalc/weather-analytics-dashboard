"""API request/response schemas."""

from .errors import ErrorDetail, ErrorResponse
from .health import HealthResponse
from .weather import CurrentWeatherResponse, ResolvedLocationResponse

__all__ = [
    "CurrentWeatherResponse",
    "ErrorDetail",
    "ErrorResponse",
    "HealthResponse",
    "ResolvedLocationResponse",
]
