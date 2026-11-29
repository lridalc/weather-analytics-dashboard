"""Weather endpoint routes."""

import re
from typing import Annotated

from fastapi import APIRouter, status
from pydantic import AfterValidator, StringConstraints
from pydantic_core import PydanticCustomError

from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH

from ..dependencies import CurrentWeatherServiceDep
from ..schemas import CurrentWeatherResponse

router = APIRouter(prefix="/weather", tags=["weather"])

LocationQuery = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=MAX_LOCATION_LENGTH
    ),
]


def _validate_country_code(value: str) -> str:
    """Accept a two-letter code in any case and return it upper case.

    ISO-3166-1 codes are upper case, and the geocoding cache tells "es" from "ES".
    """
    if not re.fullmatch(r"[A-Za-z]{2}", value):
        raise PydanticCustomError(
            "country_code", "must be a two-letter ISO-3166-1 code (e.g., ES)"
        )
    return value.upper()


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
