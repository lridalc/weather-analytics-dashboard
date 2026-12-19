"""Unit tests for GetForecastWeatherService."""

import logging
from datetime import date
from unittest.mock import create_autospec

import pytest

from weather_analytics_dashboard.application import GetForecastWeatherService
from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    LocationNotFoundError,
    ResolvedLocation,
    WeatherProviderPort,
)


class TestGetForecastWeatherService:
    """Test suite for GetForecastWeatherService use case."""

    @pytest.fixture
    def mock_weather_provider(self):
        """Create a mock weather provider port."""
        return create_autospec(WeatherProviderPort, instance=True)

    async def test_execute_returns_forecast_for_valid_location(
        self, mock_weather_provider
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

        service = GetForecastWeatherService(mock_weather_provider)

        # Act
        result = await service.execute("Madrid", days=5)

        # Assert
        assert result == expected_forecast
        mock_weather_provider.get_forecast_weather.assert_awaited_once_with(
            "Madrid", 5, country_code=None
        )

    async def test_execute_passes_requested_days_to_provider(
        self, mock_weather_provider
    ):
        """Service should forward the number of days, not a fixed value."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Soria",
            ResolvedLocation(
                name="Soria", region="Castille and León", country_code="ES"
            ),
        )
        service = GetForecastWeatherService(mock_weather_provider)

        await service.execute("Soria", days=3)

        mock_weather_provider.get_forecast_weather.assert_awaited_once_with(
            "Soria", 3, country_code=None
        )

    async def test_execute_passes_country_code_to_provider(self, mock_weather_provider):
        """Service should forward the country code so the provider can filter."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Pamplona",
            ResolvedLocation(name="Pamplona", region="Navarre", country_code="ES"),
        )
        service = GetForecastWeatherService(mock_weather_provider)

        await service.execute("Pamplona", days=5, country_code="ES")

        mock_weather_provider.get_forecast_weather.assert_awaited_once_with(
            "Pamplona", 5, country_code="ES"
        )

    async def test_execute_propagates_location_not_found_error(
        self, mock_weather_provider
    ):
        """Service should propagate LocationNotFoundError when provider raises it."""
        mock_weather_provider.get_forecast_weather.side_effect = LocationNotFoundError(
            "UnknownCity"
        )
        service = GetForecastWeatherService(mock_weather_provider)

        with pytest.raises(LocationNotFoundError) as exc_info:
            await service.execute("UnknownCity", days=5)

        assert exc_info.value.location == "UnknownCity"

    async def test_execute_logs_requested_days_country_and_resolved_location(
        self, mock_weather_provider, caplog
    ):
        """Logs should tell apart lookups of an ambiguous name (ADR-027)."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Atlantis",
            ResolvedLocation(name="Atlantis", region="Florida", country_code="US"),
        )
        service = GetForecastWeatherService(mock_weather_provider)
        caplog.set_level(logging.INFO)

        await service.execute("Atlantis", days=1, country_code="US")

        request_log, result_log = caplog.messages
        assert "days=1" in request_log
        assert "country_code=US" in request_log
        assert "Atlantis, Florida, US" in result_log

    async def test_execute_logs_days_the_provider_had_no_data_for(
        self, mock_weather_provider, caplog
    ):
        """A shorter forecast is not an error, but the logs must explain it."""
        mock_weather_provider.get_forecast_weather.return_value = _forecast_for(
            "Honolulu",
            ResolvedLocation(name="Honolulu", region="Hawaii", country_code="US"),
        )
        service = GetForecastWeatherService(mock_weather_provider)
        caplog.set_level(logging.INFO)

        await service.execute("Honolulu", days=3)

        assert caplog.messages[-1] == (
            "Provider had no data for 2 of the 3 days requested for Honolulu"
        )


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
