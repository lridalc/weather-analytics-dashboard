"""Health check endpoint schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response model."""

    status: Literal["healthy"] = Field(
        description="Current health status of the service.",
        examples=["healthy"],
    )
