"""Error mapping shared by every interface (API, CLI and web dashboard).

Maps each exception to an error code and a message for the user. It knows nothing
about HTTP, exit codes or HTML: each interface renders the result its own way.
It also logs domain errors, so that every interface records them alike.
"""

import logging
from enum import StrEnum

from weather_analytics_dashboard.domain import (
    DomainError,
    HistoryStorageError,
    LocationNotFoundError,
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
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
    ProviderRateLimitError: ErrorCode.RATE_LIMITED,
    ProviderUnavailableError: ErrorCode.EXTERNAL_API_ERROR,
    ProviderInvalidResponseError: ErrorCode.EXTERNAL_API_ERROR,
    ProviderInvalidRequestError: ErrorCode.INTERNAL_ERROR,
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


def log_domain_error(logger: logging.Logger, exc: DomainError, action: str) -> None:
    """Log a domain error, with its traceback when it becomes INTERNAL_ERROR.

    A history storage error is the exception: its root cause, on one line, already
    says what to fix, and its traceback through the database library is left for
    DEBUG.

    Args:
        logger: Logger of the interface, so the line says where it comes from.
        exc: The error to log.
        action: What failed, as the first word of the line ("Request", "Command").
    """
    name = type(exc).__name__
    if isinstance(exc, HistoryStorageError):
        cause = exc.root_cause
        logger.error(
            "%s failed with %s: %s: %s", action, name, type(cause).__name__, cause
        )
        logger.debug("Traceback of the history storage error", exc_info=exc)
    elif error_code_for(exc) is ErrorCode.INTERNAL_ERROR:
        # The user only gets the generic message: the traceback, with the
        # chained cause, is what is left to find out what failed.
        logger.error("%s failed with %s: %s", action, name, exc, exc_info=exc)
    else:
        logger.warning("%s failed with %s: %s", action, name, exc)
