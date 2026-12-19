"""Unit tests for GetQueryHistoryService."""

import logging
from datetime import UTC, datetime, timedelta

import pytest

from weather_analytics_dashboard.application import GetQueryHistoryService
from weather_analytics_dashboard.domain import (
    HistoryEntry,
    HistoryStorageError,
    ResolvedLocation,
    WeatherData,
)

LONDON = ResolvedLocation(name="London", region="England", country_code="GB")
LONDON_ONTARIO = ResolvedLocation(name="London", region="Ontario", country_code="CA")


def make_entry(place: ResolvedLocation, minute: int) -> HistoryEntry:
    """Build a query for "london" made `minute` minutes after 09:00 of 2026-12-19."""
    queried_at = datetime(2026, 12, 19, 9, tzinfo=UTC) + timedelta(minutes=minute)
    return HistoryEntry(
        queried_at=queried_at,
        result=WeatherData(
            location="london",
            resolved_location=place,
            temperature=6.0,
            timestamp=queried_at,
        ),
    )


class TestGetQueryHistoryService:
    """The service hands on what the repository finds, as it finds it."""

    async def test_returns_the_entries_of_every_place_most_recent_first(
        self, in_memory_history_repository
    ):
        older = make_entry(LONDON, minute=0)
        newer = make_entry(LONDON_ONTARIO, minute=5)
        await in_memory_history_repository.save(older)
        await in_memory_history_repository.save(newer)
        service = GetQueryHistoryService(in_memory_history_repository)

        assert await service.execute("London") == (newer, older)

    async def test_keeps_only_the_places_of_the_country_code(
        self, in_memory_history_repository
    ):
        in_ontario = make_entry(LONDON_ONTARIO, minute=5)
        await in_memory_history_repository.save(make_entry(LONDON, minute=0))
        await in_memory_history_repository.save(in_ontario)
        service = GetQueryHistoryService(in_memory_history_repository)

        assert await service.execute("London", country_code="CA") == (in_ontario,)

    async def test_returns_nothing_when_there_is_no_history(
        self, in_memory_history_repository
    ):
        service = GetQueryHistoryService(in_memory_history_repository)

        assert await service.execute("London") == ()

    async def test_propagates_history_storage_error(
        self, unavailable_history_repository
    ):
        repository = unavailable_history_repository(
            HistoryStorageError("Could not read the history")
        )
        service = GetQueryHistoryService(repository)

        with pytest.raises(HistoryStorageError):
            await service.execute("London")

    async def test_logs_what_was_asked_and_how_many_entries_were_found(
        self, in_memory_history_repository, caplog
    ):
        await in_memory_history_repository.save(make_entry(LONDON, minute=0))
        await in_memory_history_repository.save(make_entry(LONDON, minute=5))
        service = GetQueryHistoryService(in_memory_history_repository)
        caplog.set_level(logging.INFO)

        await service.execute("London", country_code="GB")

        request_log, result_log = caplog.messages
        assert "London" in request_log
        assert "country_code=GB" in request_log
        assert result_log == "History entries found for London: 2"
