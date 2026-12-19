"""Get query history use case."""

import logging

from weather_analytics_dashboard.domain import HistoryEntry, HistoryRepositoryPort

logger = logging.getLogger(__name__)


class GetQueryHistoryService:
    """Orchestrates reading the query history of the places a text leads to.

    Like the weather services, it only orchestrates: the repository finds the
    entries, and each interface decides how to show them.
    """

    def __init__(self, history_repository: HistoryRepositoryPort) -> None:
        """Initialize the service with a history repository.

        Args:
            history_repository: Port implementation that keeps the history.
        """
        self._history_repository = history_repository

    async def execute(
        self, location: str, country_code: str | None = None
    ) -> tuple[HistoryEntry, ...]:
        """Execute the use case to get the query history.

        Args:
            location: Text to look for, as the user types it (e.g., "London").
            country_code: ISO-3166-1 alpha-2 code to keep only the places of one
                country (e.g., "GB"), or None for all of them.

        Returns:
            The entries of every place the text leads to, in one list, most
            recent first. Empty if the text leads to no place.

        Raises:
            HistoryStorageError: If the history cannot be read.
        """
        logger.info(
            "Getting query history for location: %s (country_code=%s)",
            location,
            country_code,
        )

        entries = await self._history_repository.get_last(
            location, country_code=country_code
        )

        logger.info("History entries found for %s: %d", location, len(entries))

        return entries
