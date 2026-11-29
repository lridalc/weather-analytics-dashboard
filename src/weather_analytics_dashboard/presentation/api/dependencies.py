"""FastAPI dependency injection adapters."""

from typing import Annotated, cast

from fastapi import Depends, Request

from weather_analytics_dashboard.application import GetCurrentWeatherService


def get_current_weather_service(request: Request) -> GetCurrentWeatherService:
    """Get the current weather use case from state-based container."""
    return cast(
        GetCurrentWeatherService,
        request.app.state.container.get_current_weather_service,
    )


# Type aliases for cleaner FastAPI dependency declarations
CurrentWeatherServiceDep = Annotated[
    GetCurrentWeatherService, Depends(get_current_weather_service)
]
