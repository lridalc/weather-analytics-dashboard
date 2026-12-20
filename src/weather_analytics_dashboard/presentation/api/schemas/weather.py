"""Weather endpoint schemas."""

# Aliased because Pydantic rejects a field named like its own type (date: date).
from datetime import date as Date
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
    saved_to_history: bool = Field(
        description=(
            "Whether the query was saved to the history. False if the history could"
            " not be written; the weather is returned all the same."
        ),
        examples=[True],
    )


class DailyForecastResponse(BaseModel):
    """Forecast temperatures for one day."""

    model_config = ConfigDict(from_attributes=True)

    date: Date = Field(
        description="Day the temperatures belong to, in the location's local time.",
        examples=["2026-12-06"],
    )
    min_temperature: float = Field(
        description="Lowest temperature of the day, in Celsius.", examples=[12.1]
    )
    max_temperature: float = Field(
        description="Highest temperature of the day, in Celsius.", examples=[19.3]
    )
    avg_temperature: float = Field(
        description="Mean temperature of the day, in Celsius.", examples=[15.7]
    )


class ForecastWeatherResponse(BaseModel):
    """Daily forecast response model."""

    model_config = ConfigDict(from_attributes=True)

    location: str = Field(
        description="Location as requested, without surrounding spaces.",
        examples=["Atlantis"],
    )
    resolved_location: ResolvedLocationResponse
    daily_forecasts: list[DailyForecastResponse] = Field(
        description=(
            "One entry per day, in date order, starting today in the location's"
            " local time; for a few minutes after its midnight, a cached answer"
            " may still start on the day before. The last days are missing if the"
            " provider has no data for them yet."
        )
    )
    saved_to_history: bool = Field(
        description=(
            "Whether the query was saved to the history. False if the history could"
            " not be written; the forecast is returned all the same."
        ),
        examples=[True],
    )
