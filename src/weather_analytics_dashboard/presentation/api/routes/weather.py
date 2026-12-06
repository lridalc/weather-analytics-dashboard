"""Weather endpoint routes."""

from typing import Annotated, Any

from fastapi import APIRouter, status
from pydantic import AfterValidator, BeforeValidator, Field
from pydantic_core import PydanticCustomError

from weather_analytics_dashboard.config.constants import (
    DEFAULT_FORECAST_DAYS,
    MAX_FORECAST_DAYS,
    MAX_LOCATION_LENGTH,
    MIN_FORECAST_DAYS,
)
from weather_analytics_dashboard.presentation.validation import (
    normalize_country_code,
    normalize_days,
    normalize_location,
)

from ..dependencies import CurrentWeatherServiceDep, ForecastWeatherServiceDep
from ..schemas import CurrentWeatherResponse, ErrorResponse, ForecastWeatherResponse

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


# FastAPI also runs the validator on the default, which is an int, not query text.
def _validate_days(days: str | int) -> int:
    try:
        return normalize_days(str(days))
    except ValueError as exc:
        raise PydanticCustomError("days", str(exc)) from exc


# Pydantic cannot see inside the validators, so the limits are stated for /docs only.
LocationQuery = Annotated[
    str,
    AfterValidator(_validate_location),
    Field(json_schema_extra={"minLength": 1, "maxLength": MAX_LOCATION_LENGTH}),
]

CountryCodeQuery = Annotated[str, AfterValidator(_validate_country_code)]

# Before, not after: the validator must see the raw text, or Pydantic's own int
# parsing would reject "abc" with a different message.
DaysQuery = Annotated[
    int,
    BeforeValidator(_validate_days),
    Field(
        json_schema_extra={"minimum": MIN_FORECAST_DAYS, "maximum": MAX_FORECAST_DAYS}
    ),
]


# The errors this route really returns, so /docs shows them (see error_handlers.py).
_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status.HTTP_400_BAD_REQUEST: {
        "model": ErrorResponse,
        "description": "Invalid location or country code (INVALID_INPUT).",
    },
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorResponse,
        "description": "No place matches the location (LOCATION_NOT_FOUND).",
    },
    status.HTTP_500_INTERNAL_SERVER_ERROR: {
        "model": ErrorResponse,
        "description": "Unexpected error (INTERNAL_ERROR).",
    },
    status.HTTP_502_BAD_GATEWAY: {
        "model": ErrorResponse,
        "description": "The weather provider answered something unreadable "
        "(EXTERNAL_API_ERROR).",
    },
    status.HTTP_503_SERVICE_UNAVAILABLE: {
        "model": ErrorResponse,
        "description": "The weather provider is down (EXTERNAL_API_ERROR) or "
        "limiting requests (RATE_LIMITED).",
    },
}
# The forecast also rejects the number of days.
_FORECAST_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_ERROR_RESPONSES,
    status.HTTP_400_BAD_REQUEST: {
        "model": ErrorResponse,
        "description": "Invalid location, country code or days (INVALID_INPUT).",
    },
}


@router.get(
    "/current",
    status_code=status.HTTP_200_OK,
    response_model=CurrentWeatherResponse,
    responses=_ERROR_RESPONSES,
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


@router.get(
    "/forecast",
    status_code=status.HTTP_200_OK,
    response_model=ForecastWeatherResponse,
    responses=_FORECAST_ERROR_RESPONSES,
    summary="Daily forecast",
    description="Returns the minimum, maximum and mean temperature of each day for a "
    "location, starting today in the location's local time.",
)
async def get_forecast_weather(
    location: LocationQuery,
    service: ForecastWeatherServiceDep,
    days: DaysQuery = DEFAULT_FORECAST_DAYS,
    country_code: CountryCodeQuery | None = None,
) -> ForecastWeatherResponse:
    """Daily forecast endpoint.

    Returns:
        ForecastWeatherResponse: Requested location, place found and one entry per
            day.
    """
    forecast = await service.execute(location, days, country_code=country_code)
    return ForecastWeatherResponse.model_validate(forecast)
