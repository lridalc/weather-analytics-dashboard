"""Domain ports (interfaces) for dependency inversion.

This module defines abstract interfaces that the domain layer requires.
Infrastructure layer must provide concrete implementations of these ports.
"""

from typing import Protocol

from .models import ForecastData, HistoryEntry, WeatherData


class WeatherProviderPort(Protocol):
    """Abstract port for weather data providers.

    This interface defines what the domain layer needs from a weather provider.
    Infrastructure adapters (e.g. Open-Meteo, OpenWeatherMap) must implement this
    protocol.
    """

    async def get_current_weather(
        self, location: str, country_code: str | None = None
    ) -> WeatherData:
        """Get current weather for a location.

        Args:
            location: City or location name (e.g., "Madrid"), passed unchanged.
            country_code: ISO-3166-1 alpha-2 code to restrict the search to one
                country (e.g., "ES"), or None to search everywhere.

        Returns:
            WeatherData: Current weather data.

        Raises:
            LocationNotFoundError: If the location cannot be resolved.
            ProviderUnavailableError: If the provider is temporarily unavailable.
            ProviderInvalidRequestError: If the request is malformed.
            ProviderInvalidResponseError: If the response cannot be understood.
            ProviderRateLimitError: If the rate limit is exceeded.
        """
        ...

    async def get_forecast_weather(
        self, location: str, days: int, country_code: str | None = None
    ) -> ForecastData:
        """Get the daily forecast for a location.

        Args:
            location: City or location name (e.g., "Madrid"), passed unchanged.
            days: Number of days to forecast, starting today in the location's
                local time.
            country_code: ISO-3166-1 alpha-2 code to restrict the search to one
                country (e.g., "ES"), or None to search everywhere.

        Returns:
            ForecastData: One daily forecast per day, starting on the location's
                today when the answer was produced, which a cache may hand on
                shortly after local midnight. The last days are missing if the
                provider has no data for them yet.

        Raises:
            LocationNotFoundError: If the location cannot be resolved.
            ProviderUnavailableError: If the provider is temporarily unavailable.
            ProviderInvalidRequestError: If the request is malformed.
            ProviderInvalidResponseError: If the response cannot be understood.
            ProviderRateLimitError: If the rate limit is exceeded.
        """
        ...


class HistoryRepositoryPort(Protocol):
    """Abstract port for the history of successful queries.

    The history of a place is everything asked about it, however it was typed:
    "lond" and "London" that both found London share one history. Nothing here
    looks places up in a geocoding service: places are compared by the names the
    entries already hold.
    """

    async def save(self, entry: HistoryEntry) -> None:
        """Keep a query in the history.

        At most MAX_HISTORY_ENTRIES_PER_PLACE entries are kept for each resolved
        place (name, region and country code): saving one more drops the oldest of
        that place by queried_at, even if it is the entry just saved. Of two entries
        with the same queried_at, the one saved first is the older.

        Args:
            entry: The query to keep.

        Raises:
            HistoryStorageError: If the history cannot be written.
        """
        ...

    async def get_last(
        self, location: str, country_code: str | None = None
    ) -> tuple[HistoryEntry, ...]:
        """Get the history of the places a text leads to.

        First, the entries whose requested location or resolved place name equals
        the text, ignoring case as str.casefold() does (so "ZÜRICH" equals
        "Zürich" and "ß" equals "ss"), give the places it leads to. Then every
        entry of those places is returned, so asking for "lond" also brings what
        was asked as "london" when "lond" once found London. Places that the text
        never led to are left out.

        Args:
            location: The text to look for, as the user types it.
            country_code: ISO-3166-1 alpha-2 code, upper case and without
                surrounding spaces as the interfaces hand it on (e.g., "GB"), to
                keep only the places of that country, or None for all of them. It
                is compared exactly.

        Returns:
            The entries, most recent first by queried_at; of two with the same
            queried_at, the one saved last comes first. Empty if the text leads to
            no place.

        Raises:
            HistoryStorageError: If the history cannot be read.
        """
        ...
