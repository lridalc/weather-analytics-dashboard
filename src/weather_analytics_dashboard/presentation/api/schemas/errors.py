"""Error body shared by every API error, documented for /docs."""

from pydantic import BaseModel, Field

from weather_analytics_dashboard.presentation.errors import ErrorCode


class ErrorDetail(BaseModel):
    """What went wrong: a stable code for programs and a message for people."""

    code: ErrorCode = Field(description="Stable error code.")
    message: str = Field(
        description="Message for the user.",
        examples=[
            "Location not found: Atlantiz. Try its English name or add a "
            "country code (e.g., ES)."
        ],
    )


class ErrorResponse(BaseModel):
    """Body of every API error response."""

    error: ErrorDetail
