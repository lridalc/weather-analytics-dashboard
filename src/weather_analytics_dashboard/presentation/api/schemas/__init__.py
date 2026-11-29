"""API request/response schemas."""

from .health import HealthResponse
from .weather import CurrentWeatherResponse, ResolvedLocationResponse

__all__ = [
    "CurrentWeatherResponse",
    "HealthResponse",
    "ResolvedLocationResponse",
]
