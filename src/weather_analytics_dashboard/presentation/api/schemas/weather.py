"""Weather endpoint schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ResolvedLocationResponse(BaseModel):
    """Place the provider actually found for the requested location."""

    model_config = ConfigDict(from_attributes=True)

    name: str = Field(description="Name of the place found.", examples=["Atlantis"])
    region: str | None = Field(
        description="First-level administrative area, if known.",
        examples=["Western Cape"],
    )
    country_code: str | None = Field(
        description="ISO-3166-1 alpha-2 country code, if known.", examples=["ZA"]
    )


class CurrentWeatherResponse(BaseModel):
    """Current weather response model."""

    model_config = ConfigDict(from_attributes=True)

    location: str = Field(
        description="Location as requested, without surrounding spaces.",
        examples=["Atlantis"],
    )
    resolved_location: ResolvedLocationResponse
    temperature: float = Field(description="Temperature in Celsius.", examples=[17.6])
    timestamp: datetime = Field(description="When the data was collected (UTC).")
