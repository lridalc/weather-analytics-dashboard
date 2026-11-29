"""Get current weather use case."""

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from weather_analytics_dashboard.domain import WeatherData, WeatherProviderPort

logger = logging.getLogger(__name__)


class GetCurrentWeatherService:
    """Orchestrates retrieving current weather for a location.

    This service follows the Single Responsibility Principle:
    it only orchestrates the flow between presentation and domain,
    without containing business logic itself.
    """

    def __init__(self, weather_provider: "WeatherProviderPort") -> None:
        """Initialize the service with a weather provider.

        Args:
            weather_provider: Port implementation for weather data retrieval.
        """
        self._weather_provider = weather_provider

    async def execute(
        self, location: str, country_code: str | None = None
    ) -> "WeatherData":
        """Execute the use case to get current weather.

        Args:
            location: City or location name (e.g., "Madrid").
            country_code: ISO-3166-1 alpha-2 code to restrict the search to one
                country (e.g., "ES"), or None to search everywhere.

        Returns:
            WeatherData: Current weather data for the location.

        Raises:
            WeatherProviderUnavailableError: If the provider is temporarily unavailable.
            WeatherProviderRateLimitError: If the rate limit is exceeded.
            WeatherProviderInvalidRequestError: If the request is malformed.
            WeatherProviderInvalidResponseError: If the response cannot be understood.
            LocationNotFoundError: If the location cannot be resolved.
        """

        logger.info(
            "Getting current weather for location: %s (country_code=%s)",
            location,
            country_code,
        )

        # Delegate to the provider - no business logic here
        weather_data = await self._weather_provider.get_current_weather(
            location, country_code=country_code
        )

        # The resolved place shows which match an ambiguous name got (ADR-027)
        resolved = weather_data.resolved_location
        logger.info(
            "Successfully retrieved current weather for %s: %s, %.1f °C",
            location,
            ", ".join(
                part
                for part in (resolved.name, resolved.region, resolved.country_code)
                if part
            ),
            weather_data.temperature,
        )

        return weather_data
