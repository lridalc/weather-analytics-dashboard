"""Weather endpoint routes."""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Query, status
from pydantic import AfterValidator, BeforeValidator, Field
from pydantic_core import PydanticCustomError

from weather_analytics_dashboard.config.constants import (
    DEFAULT_FORECAST_DAYS,
    MAX_FORECAST_DAYS,
    MAX_LOCATION_LENGTH,
    MIN_FORECAST_DAYS,
)
from weather_analytics_dashboard.domain import (
    LocationNotFoundError,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from weather_analytics_dashboard.presentation.errors import (
    ErrorCode,
    error_code_for,
    error_message_for,
)
from weather_analytics_dashboard.presentation.validation import (
    InvalidInputError,
    normalize_country_code,
    normalize_days,
    normalize_location,
)

from ..dependencies import CurrentWeatherServiceDep, ForecastWeatherServiceDep
from ..schemas import CurrentWeatherResponse, ErrorResponse, ForecastWeatherResponse

router = APIRouter(prefix="/weather", tags=["weather"])


# A PydanticCustomError keeps the shared message as it is; a plain ValueError would
# get Pydantic's "Value error, " prefix. The message goes in the context because the
# template must be a literal string.
def _validate_location(location: str) -> str:
    try:
        return normalize_location(location)
    except InvalidInputError as exc:
        raise PydanticCustomError(
            "location", "{message}", {"message": str(exc)}
        ) from exc


def _validate_country_code(country_code: str) -> str:
    try:
        return normalize_country_code(country_code)
    except InvalidInputError as exc:
        raise PydanticCustomError(
            "country_code", "{message}", {"message": str(exc)}
        ) from exc


# FastAPI also runs the validator on the default, which is an int, not query text.
def _validate_days(days: str | int) -> int:
    try:
        return normalize_days(str(days))
    except InvalidInputError as exc:
        raise PydanticCustomError("days", "{message}", {"message": str(exc)}) from exc


# Pydantic cannot see inside the validators, so the limits are stated for /docs only.
LocationQuery = Annotated[
    str,
    AfterValidator(_validate_location),
    Field(json_schema_extra={"minLength": 1, "maxLength": MAX_LOCATION_LENGTH}),
]

# Optional inside the alias so the description sits on the parameter itself, where
# /docs shows it; on the str alone it would end up inside the "anyOf". No limits:
# the validator takes surrounding spaces and any case, so a pattern or a length would
# make /docs reject values the API accepts.
CountryCodeQuery = Annotated[
    Annotated[str, AfterValidator(_validate_country_code)] | None,
    Query(
        description="Two-letter ISO-3166-1 code (e.g., ES), in any case, to search "
        "only in that country."
    ),
]

# Before, not after: the validator must see the raw text, or Pydantic's own int
# parsing would reject "abc" with a different message.
DaysQuery = Annotated[
    int,
    BeforeValidator(_validate_days),
    Field(
        json_schema_extra={"minimum": MIN_FORECAST_DAYS, "maximum": MAX_FORECAST_DAYS}
    ),
]


def _example(summary: str, code: ErrorCode, message: str) -> dict[str, Any]:
    """An error body as /docs shows it."""
    return {"summary": summary, "value": {"error": {"code": code, "message": message}}}


# Built from the real mapping, so /docs cannot drift from what the API returns.
def _domain_example(summary: str, exc: Exception) -> dict[str, Any]:
    return _example(summary, error_code_for(exc), error_message_for(exc))


# Same text as the 400 handler in error_handlers.py and the rules in validation.py.
_INVALID_LOCATION = _example(
    "Invalid location",
    ErrorCode.INVALID_INPUT,
    f"Invalid parameter 'location': must have 1 to {MAX_LOCATION_LENGTH} "
    "characters, not counting surrounding spaces",
)
_INVALID_DAYS = _example(
    "Invalid days",
    ErrorCode.INVALID_INPUT,
    f"Invalid parameter 'days': must be an integer from {MIN_FORECAST_DAYS} to "
    f"{MAX_FORECAST_DAYS}",
)


def _error_response(description: str, *examples: dict[str, Any]) -> dict[str, Any]:
    """A documented error: the shared body, with one example per code it can carry."""
    return {
        "model": ErrorResponse,
        "description": description,
        "content": {
            "application/json": {
                "examples": {example["summary"]: example for example in examples}
            }
        },
    }


# The errors this route really returns, so /docs shows them (see error_handlers.py).
_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status.HTTP_400_BAD_REQUEST: _error_response(
        "Invalid location or country code (INVALID_INPUT).", _INVALID_LOCATION
    ),
    status.HTTP_404_NOT_FOUND: _error_response(
        "No place matches the location (LOCATION_NOT_FOUND).",
        _domain_example("Location not found", LocationNotFoundError("Atlantiz")),
    ),
    status.HTTP_500_INTERNAL_SERVER_ERROR: _error_response(
        "Unexpected error (INTERNAL_ERROR).",
        _domain_example("Internal error", WeatherProviderInvalidRequestError()),
    ),
    status.HTTP_502_BAD_GATEWAY: _error_response(
        "The weather provider answered something unreadable (EXTERNAL_API_ERROR).",
        _domain_example(
            "Unreadable provider answer", WeatherProviderInvalidResponseError()
        ),
    ),
    status.HTTP_503_SERVICE_UNAVAILABLE: _error_response(
        "The weather provider is down (EXTERNAL_API_ERROR) or limiting requests "
        "(RATE_LIMITED).",
        _domain_example("Provider down", WeatherProviderUnavailableError()),
        _domain_example("Provider rate limit", WeatherProviderRateLimitError()),
    ),
}
# The forecast also rejects the number of days.
_FORECAST_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_ERROR_RESPONSES,
    status.HTTP_400_BAD_REQUEST: _error_response(
        "Invalid location, country code or days (INVALID_INPUT).",
        _INVALID_LOCATION,
        _INVALID_DAYS,
    ),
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
    country_code: CountryCodeQuery = None,
) -> CurrentWeatherResponse:
    """Current weather endpoint.

    Returns:
        CurrentWeatherResponse: Requested location, place found, temperature and
            whether the query was saved to the history.
    """
    outcome = await service.execute(location, country_code=country_code)
    return CurrentWeatherResponse.model_validate(
        {**asdict(outcome.result), "saved_to_history": outcome.saved}
    )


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
    country_code: CountryCodeQuery = None,
) -> ForecastWeatherResponse:
    """Daily forecast endpoint.

    Returns:
        ForecastWeatherResponse: Requested location, place found, one entry per
            day and whether the query was saved to the history.
    """
    outcome = await service.execute(location, days, country_code=country_code)
    return ForecastWeatherResponse.model_validate(
        {**asdict(outcome.result), "saved_to_history": outcome.saved}
    )
