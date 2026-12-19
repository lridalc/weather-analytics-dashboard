"""Error mapping shared by every interface (API, CLI and web dashboard).

Maps each exception to an error code and a message for the user. It knows nothing
about HTTP, exit codes or HTML: each interface renders the result its own way.
"""

from enum import StrEnum

from weather_analytics_dashboard.domain import (
    HistoryStorageError,
    LocationNotFoundError,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)


class ErrorCode(StrEnum):
    """Error codes a client can receive."""

    INVALID_INPUT = "INVALID_INPUT"
    LOCATION_NOT_FOUND = "LOCATION_NOT_FOUND"
    RATE_LIMITED = "RATE_LIMITED"
    EXTERNAL_API_ERROR = "EXTERNAL_API_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


# Keyed by exact type, not by inheritance: a new domain exception must get its own
# row instead of silently inheriting its parent's code.
ERROR_CODES: dict[type[Exception], ErrorCode] = {
    LocationNotFoundError: ErrorCode.LOCATION_NOT_FOUND,
    WeatherProviderRateLimitError: ErrorCode.RATE_LIMITED,
    WeatherProviderUnavailableError: ErrorCode.EXTERNAL_API_ERROR,
    WeatherProviderInvalidResponseError: ErrorCode.EXTERNAL_API_ERROR,
    WeatherProviderInvalidRequestError: ErrorCode.INTERNAL_ERROR,
    HistoryStorageError: ErrorCode.INTERNAL_ERROR,
}


# Provider and internal errors never show the exception text, which may carry URLs,
# payloads or paths; the details go only to the logs.
_GENERIC_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.RATE_LIMITED: (
        "Too many requests to the weather provider. Please retry later."
    ),
    ErrorCode.EXTERNAL_API_ERROR: (
        "The weather provider is not available. Please retry later."
    ),
    ErrorCode.INTERNAL_ERROR: "An unexpected error occurred.",
}


def error_code_for(exc: Exception) -> ErrorCode:
    """Return the error code for an exception."""
    return ERROR_CODES.get(type(exc), ErrorCode.INTERNAL_ERROR)


def error_message_for(exc: Exception) -> str:
    """Return the message for the user of an exception."""
    if isinstance(exc, LocationNotFoundError):
        return (
            f"Location not found: {exc.location}. "
            "Try its English name or add a country code (e.g., ES)."
        )
    return _GENERIC_MESSAGES[error_code_for(exc)]
