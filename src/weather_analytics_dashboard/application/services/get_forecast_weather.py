"""Get weather forecast use case."""

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from weather_analytics_dashboard.domain import ForecastData, WeatherProviderPort

logger = logging.getLogger(__name__)


class GetForecastWeatherService:
    """Orchestrates retrieving the daily forecast for a location.

    Like GetCurrentWeatherService, it only orchestrates the flow between
    presentation and domain, without containing business logic itself.
    """

    def __init__(self, weather_provider: "WeatherProviderPort") -> None:
        """Initialize the service with a weather provider.

        Args:
            weather_provider: Port implementation for weather data retrieval.
        """
        self._weather_provider = weather_provider

    async def execute(
        self, location: str, days: int, country_code: str | None = None
    ) -> "ForecastData":
        """Execute the use case to get the daily forecast.

        Args:
            location: City or location name (e.g., "Madrid").
            days: Number of days to forecast, starting today in the location's
                local time.
            country_code: ISO-3166-1 alpha-2 code to restrict the search to one
                country (e.g., "ES"), or None to search everywhere.

        Returns:
            ForecastData: One daily forecast per day for the location; the last
                days are missing if the provider has no data for them yet.

        Raises:
            WeatherProviderUnavailableError: If the provider is temporarily unavailable.
            WeatherProviderRateLimitError: If the rate limit is exceeded.
            WeatherProviderInvalidRequestError: If the request is malformed.
            WeatherProviderInvalidResponseError: If the response cannot be understood.
            LocationNotFoundError: If the location cannot be resolved.
        """
        logger.info(
            "Getting weather forecast for location: %s (days=%s, country_code=%s)",
            location,
            days,
            country_code,
        )

        forecast = await self._weather_provider.get_forecast_weather(
            location, days, country_code=country_code
        )

        # The resolved place shows which match an ambiguous name got (ADR-027)
        resolved = forecast.resolved_location
        logger.info(
            "Successfully retrieved %d-day forecast for %s: %s",
            len(forecast.daily_forecasts),
            location,
            ", ".join(
                part
                for part in (resolved.name, resolved.region, resolved.country_code)
                if part
            ),
        )
        # The provider leaves out days it has no data for yet (ADR-030).
        missing_days = days - len(forecast.daily_forecasts)
        if missing_days > 0:
            logger.info(
                "Provider had no data for %d of the %d days requested for %s",
                missing_days,
                days,
                location,
            )

        return forecast
