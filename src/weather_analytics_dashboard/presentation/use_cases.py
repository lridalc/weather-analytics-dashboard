"""What the interfaces need from the composition root, and nothing more.

The entry points (main.py for the API, __main__.py for the CLI) hand each interface
a function that builds the use cases, bootstrap() in production. Presentation never
imports the composition root, which would bring every infrastructure module with it.
"""

from collections.abc import Callable
from typing import Protocol

from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    GetForecastWeatherService,
    GetQueryHistoryService,
)


class UseCases(Protocol):
    """The use cases of the application and how to release what they hold."""

    @property
    def get_current_weather_service(self) -> GetCurrentWeatherService:
        """Current weather use case."""
        ...

    @property
    def get_forecast_weather_service(self) -> GetForecastWeatherService:
        """Daily forecast use case."""
        ...

    @property
    def get_query_history_service(self) -> GetQueryHistoryService:
        """Query history use case."""
        ...

    async def aclose(self) -> None:
        """Release the resources behind the use cases."""
        ...


type BuildUseCases = Callable[[], UseCases]
"""Builds the use cases when an interface needs them: at startup or per command."""
