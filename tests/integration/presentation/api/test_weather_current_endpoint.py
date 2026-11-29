"""Integration tests for the /weather/current endpoint."""

from datetime import UTC, datetime
from unittest.mock import create_autospec

from fastapi.testclient import TestClient

from weather_analytics_dashboard.application import GetCurrentWeatherService
from weather_analytics_dashboard.domain import ResolvedLocation, WeatherData
from weather_analytics_dashboard.presentation.api.app import create_app
from weather_analytics_dashboard.presentation.api.dependencies import (
    get_current_weather_service,
)


# --- Happy path ---
class TestGetCurrentWeatherEndpoint:
    """Successful current weather request."""

    def test_returns_200_with_requested_location_resolved_location_and_temperature(
        self,
    ):
        # Arrange
        service = create_autospec(GetCurrentWeatherService, instance=True)
        service.execute.return_value = WeatherData(
            location="Atlantis",
            resolved_location=ResolvedLocation(
                name="Atlantis", region="Western Cape", country_code="ZA"
            ),
            temperature=17.6,
            timestamp=datetime(2026, 11, 28, 12, 0, 0, tzinfo=UTC),
        )
        app = create_app()
        app.dependency_overrides[get_current_weather_service] = lambda: service
        client = TestClient(app)

        # Act
        response = client.get("/weather/current", params={"location": "Atlantis"})

        # Assert
        assert response.status_code == 200
        assert response.json() == {
            "location": "Atlantis",
            "resolved_location": {
                "name": "Atlantis",
                "region": "Western Cape",
                "country_code": "ZA",
            },
            "temperature": 17.6,
            "timestamp": "2026-11-28T12:00:00Z",
        }

    # passes location and country_code to the service unchanged
    # passes country_code in upper case to the service ("es" -> "ES")
    # passes country_code=None to the service when it is omitted


# --- Invalid location ---
# rejects a missing location with 400 INVALID_INPUT, naming the parameter
# rejects a blank location ("", "   ") with 400 INVALID_INPUT
# rejects a location longer than the maximum with 400 INVALID_INPUT

# --- Invalid country_code ---
# rejects a country_code that is not two letters ("E", "ESP", "E1"), 400 INVALID_INPUT

# --- Domain errors (step 3, one per ADR-028 row) ---
# LocationNotFoundError -> 404 LOCATION_NOT_FOUND
# WeatherProviderRateLimitError -> 503 RATE_LIMITED
# WeatherProviderUnavailableError -> 503 EXTERNAL_API_ERROR
# WeatherProviderInvalidResponseError -> 502 EXTERNAL_API_ERROR
# WeatherProviderInvalidRequestError -> 500 INTERNAL_ERROR
# any other exception -> 500 INTERNAL_ERROR
