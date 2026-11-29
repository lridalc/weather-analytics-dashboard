"""Weather endpoint routes."""

from typing import Annotated

from fastapi import APIRouter, status
from pydantic import AfterValidator, Field
from pydantic_core import PydanticCustomError

from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH
from weather_analytics_dashboard.presentation.validation import (
    normalize_country_code,
    normalize_location,
)

from ..dependencies import CurrentWeatherServiceDep
from ..schemas import CurrentWeatherResponse

router = APIRouter(prefix="/weather", tags=["weather"])


# A PydanticCustomError keeps the shared message as it is; a plain ValueError would
# get Pydantic's "Value error, " prefix.
def _validate_location(location: str) -> str:
    try:
        return normalize_location(location)
    except ValueError as exc:
        raise PydanticCustomError("location", str(exc)) from exc


def _validate_country_code(country_code: str) -> str:
    try:
        return normalize_country_code(country_code)
    except ValueError as exc:
        raise PydanticCustomError("country_code", str(exc)) from exc


# Pydantic cannot see inside the validator, so the limits are stated for /docs only.
LocationQuery = Annotated[
    str,
    AfterValidator(_validate_location),
    Field(json_schema_extra={"minLength": 1, "maxLength": MAX_LOCATION_LENGTH}),
]

CountryCodeQuery = Annotated[str, AfterValidator(_validate_country_code)]


@router.get(
    "/current",
    status_code=status.HTTP_200_OK,
    response_model=CurrentWeatherResponse,
    summary="Current weather",
    description="Returns the current temperature for a location.",
)
async def get_current_weather(
    location: LocationQuery,
    service: CurrentWeatherServiceDep,
    country_code: CountryCodeQuery | None = None,
) -> CurrentWeatherResponse:
    """Current weather endpoint.

    Returns:
        CurrentWeatherResponse: Requested location, place found and temperature.
    """
    weather = await service.execute(location, country_code=country_code)
    return CurrentWeatherResponse.model_validate(weather)
