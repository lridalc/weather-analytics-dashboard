"""FastAPI dependency injection adapters."""

from typing import Annotated, cast

from fastapi import Depends, Request

from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    GetForecastWeatherService,
    GetQueryHistoryService,
)


def get_current_weather_service(request: Request) -> GetCurrentWeatherService:
    """Get the current weather use case from state-based container."""
    return cast(
        GetCurrentWeatherService,
        request.app.state.container.get_current_weather_service,
    )


def get_forecast_weather_service(request: Request) -> GetForecastWeatherService:
    """Get the daily forecast use case from state-based container."""
    return cast(
        GetForecastWeatherService,
        request.app.state.container.get_forecast_weather_service,
    )


def get_query_history_service(request: Request) -> GetQueryHistoryService:
    """Get the query history use case from state-based container."""
    return cast(
        GetQueryHistoryService,
        request.app.state.container.get_query_history_service,
    )


# Type aliases for cleaner FastAPI dependency declarations
CurrentWeatherServiceDep = Annotated[
    GetCurrentWeatherService, Depends(get_current_weather_service)
]
ForecastWeatherServiceDep = Annotated[
    GetForecastWeatherService, Depends(get_forecast_weather_service)
]
QueryHistoryServiceDep = Annotated[
    GetQueryHistoryService, Depends(get_query_history_service)
]
