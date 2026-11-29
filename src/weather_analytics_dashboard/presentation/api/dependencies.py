"""FastAPI dependency injection adapters."""

from typing import Annotated, cast

from fastapi import Depends, Request

from weather_analytics_dashboard.application import GetCurrentWeatherService
from weather_analytics_dashboard.bootstrap import Container
from weather_analytics_dashboard.config import Settings


def get_container(request: Request) -> Container:
    """Get container from application state."""
    return cast(Container, request.app.state.container)


def get_settings(request: Request) -> Settings:
    """Get settings from state-based container."""
    return cast(Settings, request.app.state.container.settings)


def get_current_weather_service(request: Request) -> GetCurrentWeatherService:
    """Get the current weather use case from state-based container."""
    return cast(
        GetCurrentWeatherService,
        request.app.state.container.get_current_weather_service,
    )


# Type aliases for cleaner FastAPI dependency declarations
ContainerDep = Annotated[Container, Depends(get_container)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
CurrentWeatherServiceDep = Annotated[
    GetCurrentWeatherService, Depends(get_current_weather_service)
]
