"""History endpoint schemas."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .weather import DailyForecastResponse, ResolvedLocationResponse


class CurrentHistoryEntryResponse(BaseModel):
    """A saved query of the current weather."""

    model_config = ConfigDict(from_attributes=True)

    query_type: Literal["current"] = Field(
        description="Kind of query that was saved.", examples=["current"]
    )
    queried_at: datetime = Field(description="When the query was made (UTC).")
    location: str = Field(
        description="Location as requested, without surrounding spaces.",
        examples=["London"],
    )
    temperature: float = Field(description="Temperature in Celsius.", examples=[6.4])
    timestamp: datetime = Field(
        description="When the provider collected the data (UTC)."
    )


class ForecastHistoryEntryResponse(BaseModel):
    """A saved query of the daily forecast."""

    model_config = ConfigDict(from_attributes=True)

    query_type: Literal["forecast"] = Field(
        description="Kind of query that was saved.", examples=["forecast"]
    )
    queried_at: datetime = Field(description="When the query was made (UTC).")
    location: str = Field(
        description="Location as requested, without surrounding spaces.",
        examples=["London"],
    )
    daily_forecasts: list[DailyForecastResponse] = Field(
        description="One entry per day, in date order, as it was returned."
    )


# The query_type tells Pydantic which schema to use, and /docs shows it as the
# discriminator of the two kinds.
HistoryEntryResponse = Annotated[
    CurrentHistoryEntryResponse | ForecastHistoryEntryResponse,
    Field(discriminator="query_type"),
]


class PlaceHistoryResponse(BaseModel):
    """The saved queries of one place found."""

    model_config = ConfigDict(from_attributes=True)

    resolved_location: ResolvedLocationResponse
    entries: list[HistoryEntryResponse] = Field(
        description="Last queries of the place, most recent first."
    )


class QueryHistoryResponse(BaseModel):
    """Query history response model."""

    model_config = ConfigDict(from_attributes=True)

    location: str = Field(
        description="Location as requested, without surrounding spaces.",
        examples=["London"],
    )
    places: list[PlaceHistoryResponse] = Field(
        description=(
            "One entry per place found, the one asked about most recently first."
            " Empty if there is no history."
        )
    )
