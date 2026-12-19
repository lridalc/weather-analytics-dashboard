"""Translation between query results and the JSON kept in the history table.

JSON has no dates, so datetimes and dates travel as ISO 8601 text.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    ResolvedLocation,
    WeatherData,
)


class ResultType(StrEnum):
    """Which domain model a stored result is read back as."""

    CURRENT = "current"
    FORECAST = "forecast"


def result_to_json(
    result: WeatherData | ForecastData,
) -> tuple[ResultType, dict[str, Any]]:
    """Turn a query result into its type and a JSON-ready dictionary.

    Args:
        result: The current weather or the forecast a query returned.

    Returns:
        The type to read it back as, and the result as plain JSON values.
    """
    data: dict[str, Any] = {
        "location": result.location,
        "resolved_location": _place_to_json(result.resolved_location),
    }
    if isinstance(result, WeatherData):
        data["temperature"] = result.temperature
        data["timestamp"] = result.timestamp.isoformat()
        return ResultType.CURRENT, data
    data["daily_forecasts"] = [
        {
            "date": day.date.isoformat(),
            "min_temperature": day.min_temperature,
            "max_temperature": day.max_temperature,
            "avg_temperature": day.avg_temperature,
        }
        for day in result.daily_forecasts
    ]
    return ResultType.FORECAST, data


def result_from_json(
    result_type: str, data: dict[str, Any]
) -> WeatherData | ForecastData:
    """Rebuild the query result that result_to_json turned into JSON.

    Args:
        result_type: The type result_to_json returned with it.
        data: The dictionary result_to_json built.

    Returns:
        The current weather or the forecast, equal to the one saved.

    Raises:
        ValueError: If result_type is not a known type, or a value is not valid.
        KeyError: If data lacks a field the result needs.
    """
    location = data["location"]
    place = ResolvedLocation(**data["resolved_location"])
    if ResultType(result_type) is ResultType.CURRENT:
        return WeatherData(
            location=location,
            resolved_location=place,
            temperature=data["temperature"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
        )
    return ForecastData(
        location=location,
        resolved_location=place,
        daily_forecasts=tuple(
            DailyForecast(
                date=date.fromisoformat(day["date"]),
                min_temperature=day["min_temperature"],
                max_temperature=day["max_temperature"],
                avg_temperature=day["avg_temperature"],
            )
            for day in data["daily_forecasts"]
        ),
    )


def _place_to_json(place: ResolvedLocation) -> dict[str, str | None]:
    return {
        "name": place.name,
        "region": place.region,
        "country_code": place.country_code,
    }
