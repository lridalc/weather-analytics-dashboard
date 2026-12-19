"""Unit tests for GetForecastWeatherService."""

import logging
from datetime import UTC, date, datetime, timedelta
from unittest.mock import create_autospec

import pytest

from weather_analytics_dashboard.application import (
    GetForecastWeatherService,
    QueryOutcome,
)
from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    HistoryEntry,
    HistoryStorageError,
    LocationNotFoundError,
    ResolvedLocation,
    WeatherProviderPort,
)

QUERIED_AT = datetime(2026, 12, 19, 9, 0, 0, tzinfo=UTC)


class TestGetForecastWeatherService:
    """Test suite for GetForecastWeatherService use case."""

    @pytest.fixture
    def mock_weather_provider(self):
        """Create a mock weather provider port."""
        return create_autospec(WeatherProviderPort, instance=True)

    async def test_execute_returns_forecast_for_valid_location(
        self, mock_weather_provider, in_memory_history_repository
    ):
        """Service should return the forecast the provider gives (happy path)."""
        # Arrange
        expected_forecast = ForecastData(
            location="Madrid",
            resolved_location=ResolvedLocation(
                name="Madrid", region="Madrid", country_code="ES"
            ),
            daily_forecasts=(
                DailyForecast(
                    date=date(2026, 12, 6),
                    min_temperature=1.5,
                    max_temperature=11.0,
                    avg_temperature=6.2,
                ),
            ),
        )
        mock_weather_provider.get_forecast_weather.return_value = expected_forecast

        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        # Act
        result = await service.execute("Madrid", days=5)

        # Assert
        assert result.result == expected_forecast
        mock_weather_provider.get_forecast_weather.assert_awaited_once_with(
            "Madrid", 5, country_code=None
        )

    async def test_execute_passes_requested_days_to_provider(
        self, mock_weather_provider, in_memory_history_repository
    ):
        """Service should forward the number of days, not a fixed value."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Soria",
            ResolvedLocation(
                name="Soria", region="Castille and León", country_code="ES"
            ),
        )
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        await service.execute("Soria", days=3)

        mock_weather_provider.get_forecast_weather.assert_awaited_once_with(
            "Soria", 3, country_code=None
        )

    async def test_execute_passes_country_code_to_provider(
        self, mock_weather_provider, in_memory_history_repository
    ):
        """Service should forward the country code so the provider can filter."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Pamplona",
            ResolvedLocation(name="Pamplona", region="Navarre", country_code="ES"),
        )
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        await service.execute("Pamplona", days=5, country_code="ES")

        mock_weather_provider.get_forecast_weather.assert_awaited_once_with(
            "Pamplona", 5, country_code="ES"
        )

    async def test_execute_propagates_location_not_found_error(
        self, mock_weather_provider, in_memory_history_repository
    ):
        """Service should propagate LocationNotFoundError when provider raises it."""
        mock_weather_provider.get_forecast_weather.side_effect = LocationNotFoundError(
            "UnknownCity"
        )
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        with pytest.raises(LocationNotFoundError) as exc_info:
            await service.execute("UnknownCity", days=5)

        assert exc_info.value.location == "UnknownCity"

    async def test_execute_logs_requested_days_country_and_resolved_location(
        self, mock_weather_provider, in_memory_history_repository, caplog
    ):
        """Logs should tell apart lookups of an ambiguous name (ADR-027)."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Atlantis",
            ResolvedLocation(name="Atlantis", region="Florida", country_code="US"),
        )
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )
        caplog.set_level(logging.INFO)

        await service.execute("Atlantis", days=1, country_code="US")

        request_log, result_log = caplog.messages
        assert "days=1" in request_log
        assert "country_code=US" in request_log
        assert "Atlantis, Florida, US" in result_log

    async def test_execute_logs_days_the_provider_had_no_data_for(
        self, mock_weather_provider, in_memory_history_repository, caplog
    ):
        """A shorter forecast is not an error, but the logs must explain it."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Honolulu",
            ResolvedLocation(name="Honolulu", region="Hawaii", country_code="US"),
        )
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )
        caplog.set_level(logging.INFO)

        await service.execute("Honolulu", days=3)

        assert caplog.messages[-1] == (
            "Provider had no data for 2 of the 3 days requested for Honolulu"
        )


class TestSavingToHistory:
    """Each successful forecast is saved; a failure to save never fails it."""

    @pytest.fixture
    def soria(self):
        """A one-day forecast of Soria."""
        return _forecast_for(
            "Soria",
            ResolvedLocation(
                name="Soria", region="Castille and León", country_code="ES"
            ),
        )

    @pytest.fixture
    def mock_weather_provider(self, soria):
        """A provider mock that returns the forecast of Soria."""
        provider = create_autospec(WeatherProviderPort, instance=True)
        provider.get_forecast_weather.return_value = soria
        return provider

    async def test_saves_the_forecast_and_says_it_was_saved(
        self, mock_weather_provider, in_memory_history_repository, soria
    ):
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        outcome = await service.execute("Soria", days=1)

        assert outcome == QueryOutcome(result=soria, saved=True)
        assert await in_memory_history_repository.get_last("Soria") == (
            HistoryEntry(queried_at=QUERIED_AT, result=soria),
        )

    async def test_takes_the_query_time_before_calling_the_provider(
        self, mock_weather_provider, in_memory_history_repository, soria
    ):
        now = QUERIED_AT

        async def answer_ten_seconds_later(location, days, country_code=None):
            nonlocal now
            now += timedelta(seconds=10)
            return soria

        mock_weather_provider.get_forecast_weather.side_effect = (
            answer_ten_seconds_later
        )
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: now
        )

        await service.execute("Soria", days=1)

        (entry,) = await in_memory_history_repository.get_last("Soria")
        assert entry.queried_at == QUERIED_AT

    async def test_returns_the_forecast_unsaved_and_logs_why_when_saving_fails(
        self, mock_weather_provider, unavailable_history_repository, soria, caplog
    ):
        failure = HistoryStorageError("Could not save the history entry")
        # As the SQLite repository raises it: the driver error, wrapped by
        # SQLAlchemy, whose text adds the SQL and a second line.
        wrapper = RuntimeError("(sqlite3.OperationalError) disk full\n[SQL: INSERT]")
        wrapper.__cause__ = OSError("disk full")
        failure.__cause__ = wrapper
        repository = unavailable_history_repository(failure)
        service = GetForecastWeatherService(
            mock_weather_provider, repository, lambda: QUERIED_AT
        )

        outcome = await service.execute("Soria", days=1)

        assert outcome == QueryOutcome(result=soria, saved=False)
        (warning,) = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert warning.getMessage() == (
            "Could not save the query for Soria to the history: OSError: disk full"
        )
        assert warning.exc_info is None

    async def test_saves_nothing_when_the_provider_fails(
        self, mock_weather_provider, in_memory_history_repository
    ):
        mock_weather_provider.get_forecast_weather.side_effect = LocationNotFoundError(
            "Soria"
        )
        service = GetForecastWeatherService(
            mock_weather_provider, in_memory_history_repository, lambda: QUERIED_AT
        )

        with pytest.raises(LocationNotFoundError):
            await service.execute("Soria", days=1)

        assert await in_memory_history_repository.get_last("Soria") == ()


def _forecast_for(location: str, resolved_location: ResolvedLocation) -> ForecastData:
    """Build a one-day forecast for tests that only care about the call."""
    return ForecastData(
        location=location,
        resolved_location=resolved_location,
        daily_forecasts=(
            DailyForecast(
                date=date(2026, 12, 6),
                min_temperature=2.0,
                max_temperature=10.0,
                avg_temperature=6.0,
            ),
        ),
    )
