"""Unit tests for GetCurrentWeatherService."""

import logging
from datetime import UTC, datetime
from unittest.mock import create_autospec

import pytest

from weather_analytics_dashboard.application import GetCurrentWeatherService
from weather_analytics_dashboard.domain import (
    LocationNotFoundError,
    ResolvedLocation,
    WeatherData,
    WeatherProviderPort,
)


class TestGetCurrentWeatherService:
    """Test suite for GetCurrentWeatherService use case."""

    @pytest.fixture
    def mock_weather_provider(self):
        """Create a mock weather provider port."""
        return create_autospec(WeatherProviderPort, instance=True)

    async def test_execute_returns_weather_data_for_valid_location(
        self, mock_weather_provider
    ):
        """
        Service should return weather data when provider returns data (happy path).
        """
        # Arrange
        expected_data = WeatherData(
            location="Madrid",
            resolved_location=ResolvedLocation(
                name="Madrid", region="Madrid", country_code="ES"
            ),
            temperature=22.0,
            timestamp=datetime(2026, 4, 20, 12, 0, 0, tzinfo=UTC),
        )
        mock_weather_provider.get_current_weather.return_value = expected_data

        service = GetCurrentWeatherService(mock_weather_provider)

        # Act
        result = await service.execute("Madrid")

        # Assert
        assert result == expected_data
        mock_weather_provider.get_current_weather.assert_awaited_once_with(
            "Madrid", country_code=None
        )

    async def test_execute_passes_country_code_to_provider(self, mock_weather_provider):
        """Service should forward the country code so the provider can filter."""
        mock_weather_provider.get_current_weather.return_value = WeatherData(
            location="Pamplona",
            resolved_location=ResolvedLocation(
                name="Pamplona", region="Navarre", country_code="ES"
            ),
            temperature=8.0,
            timestamp=datetime(2026, 11, 28, 20, 0, 0, tzinfo=UTC),
        )
        service = GetCurrentWeatherService(mock_weather_provider)

        await service.execute("Pamplona", country_code="ES")

        mock_weather_provider.get_current_weather.assert_awaited_once_with(
            "Pamplona", country_code="ES"
        )

    async def test_execute_propagates_location_not_found_error(
        self, mock_weather_provider
    ):
        """Service should propagate LocationNotFoundError when provider raises it."""
        # Arrange
        mock_weather_provider.get_current_weather.side_effect = LocationNotFoundError(
            "UnknownCity"
        )

        service = GetCurrentWeatherService(mock_weather_provider)

        # Act & Assert
        with pytest.raises(LocationNotFoundError) as exc_info:
            await service.execute("UnknownCity")

        assert str(exc_info.value.location) == "UnknownCity"
        mock_weather_provider.get_current_weather.assert_awaited_once_with(
            "UnknownCity", country_code=None
        )

    async def test_execute_logs_requested_country_and_resolved_location(
        self, mock_weather_provider, caplog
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
        service = GetCurrentWeatherService(mock_weather_provider)
        caplog.set_level(logging.INFO)

        await service.execute("Atlantis", country_code="US")

        request_log, result_log = caplog.messages
        assert "country_code=US" in request_log
        assert "Atlantis, Florida, US" in result_log
