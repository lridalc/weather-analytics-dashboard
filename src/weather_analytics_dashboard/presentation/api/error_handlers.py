"""Exception handlers that render API errors as {"error": {"code", "message"}}."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from weather_analytics_dashboard.domain import (
    DomainError,
    HistoryStorageError,
    LocationNotFoundError,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from weather_analytics_dashboard.presentation.errors import (
    ErrorCode,
    error_code_for,
    error_message_for,
)

logger = logging.getLogger(__name__)

# Keyed by exception, not by error code: EXTERNAL_API_ERROR is 503 when the provider
# is down and 502 when it answers something the app cannot read.
_HTTP_STATUSES: dict[type[Exception], int] = {
    LocationNotFoundError: status.HTTP_404_NOT_FOUND,
    WeatherProviderRateLimitError: status.HTTP_503_SERVICE_UNAVAILABLE,
    WeatherProviderUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
    WeatherProviderInvalidResponseError: status.HTTP_502_BAD_GATEWAY,
    WeatherProviderInvalidRequestError: status.HTTP_500_INTERNAL_SERVER_ERROR,
}


def _error_response(status_code: int, code: ErrorCode, message: str) -> JSONResponse:
    """Build the error body shared by every API error."""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def register_error_handlers(app: FastAPI) -> None:
    """Register the API exception handlers on the application."""

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Return 400 INVALID_INPUT instead of FastAPI's 422, naming the parameter."""
        error = exc.errors()[0]
        parameter = error["loc"][-1]
        return _error_response(
            status.HTTP_400_BAD_REQUEST,
            ErrorCode.INVALID_INPUT,
            f"Invalid parameter '{parameter}': {error['msg']}",
        )

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        """Return the status, code and message of a domain exception."""
        code = error_code_for(exc)
        if isinstance(exc, HistoryStorageError):
            # Its root cause, on one line, already says what to fix; the traceback
            # through the database library is left for DEBUG.
            cause = exc.root_cause
            logger.error(
                "Request failed with %s: %s: %s",
                type(exc).__name__,
                type(cause).__name__,
                cause,
            )
            logger.debug("Traceback of the history storage error", exc_info=exc)
        elif code is ErrorCode.INTERNAL_ERROR:
            # The user only gets the generic message: the traceback, with the
            # chained cause, is what is left to find out what failed.
            logger.error(
                "Request failed with %s: %s", type(exc).__name__, exc, exc_info=exc
            )
        else:
            logger.warning("Request failed with %s: %s", type(exc).__name__, exc)
        return _error_response(
            _HTTP_STATUSES.get(type(exc), status.HTTP_500_INTERNAL_SERVER_ERROR),
            code,
            error_message_for(exc),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        """Return 500 INTERNAL_ERROR, keeping the details in the logs only.

        Starlette re-raises the exception after this handler, and the server logs
        its traceback once: logging it here too would print it twice.
        """
        return _error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            ErrorCode.INTERNAL_ERROR,
            error_message_for(exc),
        )
