"""Get current weather use case."""

import logging
from collections.abc import Callable
from datetime import datetime

from weather_analytics_dashboard.application.query_outcome import QueryOutcome
from weather_analytics_dashboard.domain import (
    HistoryEntry,
    HistoryRepositoryPort,
    HistoryStorageError,
    WeatherData,
    WeatherProviderPort,
)

logger = logging.getLogger(__name__)


class GetCurrentWeatherService:
    """Orchestrates retrieving current weather for a location.

    This service follows the Single Responsibility Principle:
    it only orchestrates the flow between presentation and domain,
    without containing business logic itself.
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
        self, location: str, country_code: str | None = None
    ) -> QueryOutcome[WeatherData]:
        """Execute the use case to get current weather and save the query.

        Args:
            location: City or location name (e.g., "Madrid").
            country_code: ISO-3166-1 alpha-2 code to restrict the search to one
                country (e.g., "ES"), or None to search everywhere.

        Returns:
            The current weather for the location, and whether the query was saved
            to the history. A failure to save is logged and never fails the query.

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

        # Taken before the call: the history records when the user asked.
        queried_at = self._clock()
        weather_data = await self._weather_provider.get_current_weather(
            location, country_code=country_code
        )

        # The resolved place shows which match an ambiguous name got (ADR-027).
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

        try:
            await self._history_repository.save(
                HistoryEntry(queried_at=queried_at, result=weather_data)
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
            return QueryOutcome(result=weather_data, saved=False)

        return QueryOutcome(result=weather_data, saved=True)
