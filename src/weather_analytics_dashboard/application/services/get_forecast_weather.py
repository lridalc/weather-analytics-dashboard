"""Get weather forecast use case."""

import logging
from collections.abc import Callable
from datetime import datetime

from weather_analytics_dashboard.application.query_outcome import QueryOutcome
from weather_analytics_dashboard.domain import (
    ForecastData,
    HistoryEntry,
    HistoryRepositoryPort,
    HistoryStorageError,
    WeatherProviderPort,
)

logger = logging.getLogger(__name__)


class GetForecastWeatherService:
    """Orchestrates retrieving the daily forecast for a location.

    Like GetCurrentWeatherService, it only orchestrates the flow between
    presentation and domain, without containing business logic itself.
    """

    def __init__(
        self,
        weather_provider: WeatherProviderPort,
        history_repository: HistoryRepositoryPort,
        clock: Callable[[], datetime],
    ) -> None:
        """Initialize the service with its ports and a clock.

        Args:
            weather_provider: Port implementation for weather data retrieval.
            history_repository: Port implementation that keeps the query history.
            clock: Returns the current time, aware and in UTC.
        """
        self._weather_provider = weather_provider
        self._history_repository = history_repository
        self._clock = clock

    async def execute(
        self, location: str, days: int, country_code: str | None = None
    ) -> QueryOutcome[ForecastData]:
        """Execute the use case to get the daily forecast and save the query.

        Args:
            location: City or location name (e.g., "Madrid").
            days: Number of days to forecast, starting today in the location's
                local time.
            country_code: ISO-3166-1 alpha-2 code to restrict the search to one
                country (e.g., "ES"), or None to search everywhere.

        Returns:
            One daily forecast per day for the location, and whether the query was
            saved to the history. The last days are missing if the provider has no
            data for them yet. A failure to save is logged and never fails the
            query.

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

        # Taken before the call: the history records when the user asked.
        queried_at = self._clock()
        forecast = await self._weather_provider.get_forecast_weather(
            location, days, country_code=country_code
        )

        # The resolved place shows which match an ambiguous name got (ADR-027).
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

        # Same steps as GetCurrentWeatherService: two copies, extracted at a third.
        try:
            await self._history_repository.save(
                HistoryEntry(queried_at=queried_at, result=forecast)
            )
        except HistoryStorageError as exc:
            # One line with the root cause, no traceback: in the CLI the logs share
            # the terminal with a command that succeeded. The root cause is the
            # driver's own error; the wrappers above it add the SQL and its values.
            cause: BaseException = exc
            while cause.__cause__ is not None:
                cause = cause.__cause__
            logger.warning(
                "Could not save the query for %s to the history: %s: %s",
                location,
                type(cause).__name__,
                cause,
            )
            return QueryOutcome(result=forecast, saved=False)

        return QueryOutcome(result=forecast, saved=True)
