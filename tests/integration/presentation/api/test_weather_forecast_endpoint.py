"""Integration tests for the /weather/forecast endpoint."""

# Cases, by section:
#
# --- Successful request ---
# - returns 200 with location, resolved_location and daily_forecasts
# - passes location, days and country_code to the service unchanged
# - uses 5 days and no country code when both are omitted
# - passes the country code in upper case
# - passes the location without surrounding spaces
#
# --- Invalid location and country code (shared validators) ---
# Every rejection also checks that the service is never awaited.
# - rejects a missing location with 400 INVALID_INPUT
# - rejects a blank location with 400 INVALID_INPUT
# - rejects a bad country_code with 400 INVALID_INPUT
#
# --- Invalid days ---
# Every rejection also checks that the service is never awaited.
# - rejects 0, 17 and a negative number with 400 INVALID_INPUT
# - rejects a non-integer ("abc", "2.5") with 400 INVALID_INPUT
# - accepts the limits 1 and 16 and passes them to the service
#
# --- Error mapping ---
# - maps each domain error to its status code and error body (same table as /current)
# - leaves the traceback of an unexpected error to the server (not logged twice)
#
# --- Wired endpoint ---
# - returns the forecast found by the real container (geocoding + forecast mocked)

from datetime import date
from unittest.mock import create_autospec

import pytest
from fastapi.testclient import TestClient

from weather_analytics_dashboard.application import GetForecastWeatherService
from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH
from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    LocationNotFoundError,
    ResolvedLocation,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from weather_analytics_dashboard.presentation.api.app import create_app
from weather_analytics_dashboard.presentation.api.dependencies import (
    get_forecast_weather_service,
)
from weather_analytics_dashboard.presentation.errors import error_message_for

INVALID_LOCATION_MESSAGE = (
    f"Invalid parameter 'location': must have 1 to {MAX_LOCATION_LENGTH} "
    "characters, not counting surrounding spaces"
)
INVALID_DAYS_MESSAGE = "Invalid parameter 'days': must be an integer from 1 to 16"


@pytest.fixture
def forecast_service():
    """Stand in for the use case, returning a two-day forecast of Atlantis (ZA)."""
    service = create_autospec(GetForecastWeatherService, instance=True)
    service.execute.return_value = ForecastData(
        location="Atlantis",
        resolved_location=ResolvedLocation(
            name="Atlantis", region="Western Cape", country_code="ZA"
        ),
        daily_forecasts=[
            DailyForecast(
                date=date(2026, 12, 6),
                min_temperature=12.1,
                max_temperature=19.3,
                avg_temperature=15.7,
            ),
            DailyForecast(
                date=date(2026, 12, 7),
                min_temperature=11.0,
                max_temperature=21.5,
                avg_temperature=16.2,
            ),
        ],
    )
    return service


@pytest.fixture
def api_client(forecast_service):
    """Create a client for a fresh app whose use case is the forecast_service double."""
    app = create_app()
    app.dependency_overrides[get_forecast_weather_service] = lambda: forecast_service
    return TestClient(app)


class TestGetForecastWeatherEndpoint:
    """Successful forecast request."""

    def test_returns_200_with_location_resolved_location_and_daily_forecasts(
        self, api_client
    ):
        response = api_client.get("/weather/forecast", params={"location": "Atlantis"})

        assert response.status_code == 200
        assert response.json() == {
            "location": "Atlantis",
            "resolved_location": {
                "name": "Atlantis",
                "region": "Western Cape",
                "country_code": "ZA",
            },
            "daily_forecasts": [
                {
                    "date": "2026-12-06",
                    "min_temperature": 12.1,
                    "max_temperature": 19.3,
                    "avg_temperature": 15.7,
                },
                {
                    "date": "2026-12-07",
                    "min_temperature": 11.0,
                    "max_temperature": 21.5,
                    "avg_temperature": 16.2,
                },
            ],
        }

    def test_passes_location_days_and_country_code_to_the_service_unchanged(
        self, api_client, forecast_service
    ):
        api_client.get(
            "/weather/forecast",
            params={"location": "Atlantis, Maryland", "days": 3, "country_code": "US"},
        )

        forecast_service.execute.assert_awaited_once_with(
            "Atlantis, Maryland", 3, country_code="US"
        )

    def test_uses_5_days_and_no_country_code_when_both_are_omitted(
        self, api_client, forecast_service
    ):
        api_client.get("/weather/forecast", params={"location": "Atlantis"})

        forecast_service.execute.assert_awaited_once_with(
            "Atlantis", 5, country_code=None
        )

    def test_passes_country_code_in_upper_case_to_the_service(
        self, api_client, forecast_service
    ):
        api_client.get(
            "/weather/forecast", params={"location": "Pamplona", "country_code": "es"}
        )

        forecast_service.execute.assert_awaited_once_with(
            "Pamplona", 5, country_code="ES"
        )

    def test_passes_the_location_without_surrounding_spaces_to_the_service(
        self, api_client, forecast_service
    ):
        api_client.get("/weather/forecast", params={"location": "  Pamplona  "})

        forecast_service.execute.assert_awaited_once_with(
            "Pamplona", 5, country_code=None
        )


class TestInvalidLocationAndCountryCode:
    """Rejection through the validators shared with /weather/current.

    Their limits are covered in test_weather_current_endpoint.py; these cases only
    check that this route uses them.
    """

    def test_rejects_a_missing_location_with_400_invalid_input(
        self, api_client, forecast_service
    ):
        response = api_client.get("/weather/forecast")

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert "location" in error["message"]
        forecast_service.execute.assert_not_awaited()

    def test_rejects_a_blank_location_with_400_invalid_input(
        self, api_client, forecast_service
    ):
        response = api_client.get("/weather/forecast", params={"location": "   "})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == INVALID_LOCATION_MESSAGE
        forecast_service.execute.assert_not_awaited()

    def test_rejects_a_country_code_that_is_not_two_letters_with_400_invalid_input(
        self, api_client, forecast_service
    ):
        response = api_client.get(
            "/weather/forecast", params={"location": "Pamplona", "country_code": "ESP"}
        )

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == (
            "Invalid parameter 'country_code': "
            "must be a two-letter ISO-3166-1 code (e.g., ES)"
        )
        forecast_service.execute.assert_not_awaited()


class TestInvalidDays:
    """Rejection of a days value outside 1 to 16, the range Open-Meteo accepts."""

    @pytest.mark.parametrize("days", ["0", "17", "-1"])
    def test_rejects_days_out_of_range_with_400_invalid_input(
        self, api_client, forecast_service, days
    ):
        response = api_client.get(
            "/weather/forecast", params={"location": "Pamplona", "days": days}
        )

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == INVALID_DAYS_MESSAGE
        forecast_service.execute.assert_not_awaited()

    @pytest.mark.parametrize("days", ["abc", "2.5"])
    def test_rejects_days_that_are_not_an_integer_with_400_invalid_input(
        self, api_client, forecast_service, days
    ):
        response = api_client.get(
            "/weather/forecast", params={"location": "Pamplona", "days": days}
        )

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == INVALID_DAYS_MESSAGE
        forecast_service.execute.assert_not_awaited()

    @pytest.mark.parametrize("days", [1, 16])
    def test_accepts_the_limits_of_the_range(self, api_client, forecast_service, days):
        response = api_client.get(
            "/weather/forecast", params={"location": "Pamplona", "days": days}
        )

        assert response.status_code == 200
        forecast_service.execute.assert_awaited_once_with(
            "Pamplona", days, country_code=None
        )


class TestErrorMapping:
    """Errors raised by the use case, rendered as the API error body."""

    @pytest.mark.parametrize(
        ("exc", "status_code", "code"),
        [
            (LocationNotFoundError("Atlantis"), 404, "LOCATION_NOT_FOUND"),
            (WeatherProviderRateLimitError(), 503, "RATE_LIMITED"),
            (WeatherProviderUnavailableError(), 503, "EXTERNAL_API_ERROR"),
            (WeatherProviderInvalidResponseError(), 502, "EXTERNAL_API_ERROR"),
            (WeatherProviderInvalidRequestError(), 500, "INTERNAL_ERROR"),
            (RuntimeError("boom"), 500, "INTERNAL_ERROR"),
        ],
        ids=[
            "location_not_found",
            "rate_limit",
            "unavailable",
            "invalid_response",
            "invalid_request",
            "other",
        ],
    )
    def test_maps_each_error_to_its_status_code_and_error_body(
        self, api_client, forecast_service, exc, status_code, code
    ):
        forecast_service.execute.side_effect = exc
        # A 500 must reach the test as a response, not as the re-raised exception.
        client = TestClient(api_client.app, raise_server_exceptions=False)

        response = client.get("/weather/forecast", params={"location": "Atlantis"})

        assert response.status_code == status_code
        assert response.json() == {
            "error": {"code": code, "message": error_message_for(exc)}
        }

    def test_leaves_the_traceback_of_an_unexpected_error_to_the_server(
        self, api_client, forecast_service, caplog
    ):
        # Starlette re-raises after the handler for Exception, and the server logs
        # that traceback: logging it here as well would print it twice.
        forecast_service.execute.side_effect = RuntimeError("boom")
        client = TestClient(api_client.app, raise_server_exceptions=False)

        client.get("/weather/forecast", params={"location": "Atlantis"})

        assert [record for record in caplog.records if record.exc_info] == []


class TestWiredEndpoint:
    """Request through the real container, with only the network mocked."""

    def test_returns_the_forecast_found_by_the_wired_provider(
        self, settings, httpx_mock
    ):
        httpx_mock.add_response(
            json={
                "results": [
                    {
                        "name": "Atlantis",
                        "latitude": 26.59,
                        "longitude": -80.05,
                        "admin1": "Florida",
                        "country_code": "US",
                    }
                ]
            }
        )
        httpx_mock.add_response(
            json={
                "daily": {
                    "time": ["2026-12-06", "2026-12-07"],
                    "temperature_2m_min": [18.4, 17.9],
                    "temperature_2m_max": [25.1, 24.6],
                    "temperature_2m_mean": [21.7, 21.2],
                }
            }
        )

        # The with block runs the lifespan, which builds and closes the container.
        with TestClient(create_app(settings)) as client:
            response = client.get(
                "/weather/forecast",
                params={"location": "Atlantis", "days": 2, "country_code": "us"},
            )

        assert response.status_code == 200
        assert response.json() == {
            "location": "Atlantis",
            "resolved_location": {
                "name": "Atlantis",
                "region": "Florida",
                "country_code": "US",
            },
            "daily_forecasts": [
                {
                    "date": "2026-12-06",
                    "min_temperature": 18.4,
                    "max_temperature": 25.1,
                    "avg_temperature": 21.7,
                },
                {
                    "date": "2026-12-07",
                    "min_temperature": 17.9,
                    "max_temperature": 24.6,
                    "avg_temperature": 21.2,
                },
            ],
        }
        forecast_request = httpx_mock.get_requests()[1]
        assert forecast_request.url.params["forecast_days"] == "2"
