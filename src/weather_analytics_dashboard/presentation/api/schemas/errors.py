"""Error body shared by every API error, documented for /docs."""

from pydantic import BaseModel, Field

from weather_analytics_dashboard.presentation.errors import ErrorCode


class ErrorDetail(BaseModel):
    """What went wrong: a stable code for programs and a message for people."""

    code: ErrorCode = Field(description="Stable error code.")
    # No examples here: Swagger would show them under every status. Each route
    # documents its own (see routes/weather.py).
    message: str = Field(description="Message for the user.")


class ErrorResponse(BaseModel):
    """Body of every API error response."""

    error: ErrorDetail
