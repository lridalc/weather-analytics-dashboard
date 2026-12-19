"""Unit tests for GetCurrentWeatherService."""

import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import create_autospec

import pytest

from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    QueryOutcome,
)
from weather_analytics_dashboard.domain import (
    HistoryEntry,
    HistoryStorageError,
    LocationNotFoundError,
    ResolvedLocation,
    WeatherData,
    WeatherProviderPort,
)

QUERIED_AT = datetime(2026, 12, 19, 9, 0, 0, tzinfo=UTC)
MADRID = WeatherData(
    location="Madrid",
    resolved_location=ResolvedLocation(
        name="Madrid", region="Madrid", country_code="ES"
    ),
    temperature=22.0,
    timestamp=datetime(2026, 4, 20, 12, 0, 0, tzinfo=UTC),
)


class TestGetCurrentWeatherService:
    """Test suite for GetCurrentWeatherService use case."""

    @pytest.fixture
    def mock_weather_provider(self):
        """Create a mock weather provider port."""
        return create_autospec(WeatherProviderPort, instance=True)

    @pytest.fixture
    def service(self, mock_weather_provider, in_memory_history_repository):
        """The service on the provider mock, an empty history and a fixed clock."""
        return GetCurrentWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

    async def test_execute_returns_weather_data_for_valid_location(
        self, service, mock_weather_provider
    ):
        """Service returns the weather data from the provider (happy path)."""
        # Arrange
        mock_weather_provider.get_current_weather.return_value = MADRID

        # Act
        outcome = await service.execute("Madrid")

        # Assert
        assert outcome.result == MADRID
        mock_weather_provider.get_current_weather.assert_awaited_once_with(
            "Madrid", country_code=None
        )

    async def test_execute_passes_country_code_to_provider(
        self, service, mock_weather_provider
    ):
        """Service should forward the country code so the provider can filter."""
        mock_weather_provider.get_current_weather.return_value = WeatherData(
            location="Pamplona",
            resolved_location=ResolvedLocation(
                name="Pamplona", region="Navarre", country_code="ES"
            ),
            temperature=8.0,
            timestamp=datetime(2026, 11, 28, 20, 0, 0, tzinfo=UTC),
        )

        await service.execute("Pamplona", country_code="ES")

        mock_weather_provider.get_current_weather.assert_awaited_once_with(
            "Pamplona", country_code="ES"
        )

    async def test_execute_propagates_location_not_found_error(
        self, service, mock_weather_provider
    ):
        """Service should propagate LocationNotFoundError when provider raises it."""
        # Arrange
        mock_weather_provider.get_current_weather.side_effect = LocationNotFoundError(
            "UnknownCity"
        )

        # Act & Assert
        with pytest.raises(LocationNotFoundError) as exc_info:
            await service.execute("UnknownCity")

        assert str(exc_info.value.location) == "UnknownCity"
        mock_weather_provider.get_current_weather.assert_awaited_once_with(
            "UnknownCity", country_code=None
        )

    async def test_execute_logs_requested_country_and_resolved_location(
        self, service, mock_weather_provider, caplog
    ):
        """Logs should tell apart lookups of an ambiguous name (ADR-027)."""
        mock_weather_provider.get_current_weather.return_value = WeatherData(
            location="Atlantis",
            resolved_location=ResolvedLocation(
                name="Atlantis", region="Florida", country_code="US"
            ),
            temperature=20.3,
            timestamp=datetime(2026, 11, 28, 21, 0, 0, tzinfo=UTC),
        )
        caplog.set_level(logging.INFO)

        await service.execute("Atlantis", country_code="US")

        request_log, result_log = caplog.messages
        assert "country_code=US" in request_log
        assert "Atlantis, Florida, US" in result_log


class TestSavingToHistory:
    """Each successful query is saved; a failure to save never fails the query."""

    @pytest.fixture
    def mock_weather_provider(self):
        """A provider mock that returns the weather of Madrid."""
        provider = create_autospec(WeatherProviderPort, instance=True)
        provider.get_current_weather.return_value = MADRID
        return provider

    async def test_saves_the_query_and_says_it_was_saved(
        self, mock_weather_provider, in_memory_history_repository
    ):
        service = GetCurrentWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        outcome = await service.execute("Madrid")

        assert outcome == QueryOutcome(result=MADRID, saved=True)
        assert await in_memory_history_repository.get_last("Madrid") == (
            HistoryEntry(queried_at=QUERIED_AT, result=MADRID),
        )

    async def test_takes_the_query_time_before_calling_the_provider(
        self, mock_weather_provider, in_memory_history_repository
    ):
        now = QUERIED_AT

        async def answer_ten_seconds_later(location, country_code=None):
            nonlocal now
            now += timedelta(seconds=10)
            return MADRID

        mock_weather_provider.get_current_weather.side_effect = answer_ten_seconds_later
        service = GetCurrentWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: now
        )

        await service.execute("Madrid")

        (entry,) = await in_memory_history_repository.get_last("Madrid")
        assert entry.queried_at == QUERIED_AT

    async def test_returns_the_weather_unsaved_when_saving_fails(
        self, mock_weather_provider, unavailable_history_repository
    ):
        repository = unavailable_history_repository(
            HistoryStorageError("Could not save the history entry")
        )
        service = GetCurrentWeatherService(
            mock_weather_provider, repository, lambda: QUERIED_AT
        )

        outcome = await service.execute("Madrid")

        assert outcome == QueryOutcome(result=MADRID, saved=False)

    async def test_logs_one_warning_line_with_its_cause_when_saving_fails(
        self, mock_weather_provider, unavailable_history_repository, caplog
    ):
        failure = HistoryStorageError("Could not save the history entry")
        # As the SQLite repository raises it: the driver error, wrapped by
        # SQLAlchemy, whose text adds the SQL and a second line.
        wrapper = RuntimeError("(sqlite3.OperationalError) disk full\n[SQL: INSERT]")
        wrapper.__cause__ = OSError("disk full")
        failure.__cause__ = wrapper
        repository = unavailable_history_repository(failure)
        service = GetCurrentWeatherService(
            mock_weather_provider, repository, lambda: QUERIED_AT
        )

        await service.execute("Madrid")

        # No traceback: in the CLI it would fill the terminal of a command that
        # succeeded. The root cause, on the same line, is enough to find what
        # failed.
        (warning,) = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert warning.getMessage() == (
            "Could not save the query for Madrid to the history: OSError: disk full"
        )
        assert warning.exc_info is None

    async def test_saves_nothing_when_the_provider_fails(
        self, mock_weather_provider, in_memory_history_repository
    ):
        mock_weather_provider.get_current_weather.side_effect = LocationNotFoundError(
            "Madrid"
        )
        service = GetCurrentWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        with pytest.raises(LocationNotFoundError):
            await service.execute("Madrid")

        assert await in_memory_history_repository.get_last("Madrid") == ()
