"""Exception handlers that render API errors as {"error": {"code", "message"}}."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


def register_error_handlers(app: FastAPI) -> None:
    """Register the API exception handlers on the application."""

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Return 400 INVALID_INPUT instead of FastAPI's 422, naming the parameter."""
        error = exc.errors()[0]
        parameter = error["loc"][-1]
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "error": {
                    "code": "INVALID_INPUT",
                    "message": f"Invalid parameter '{parameter}': {error['msg']}",
                }
            },
        )
