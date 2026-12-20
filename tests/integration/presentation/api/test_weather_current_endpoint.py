"""Integration tests for the /weather/current endpoint."""

import logging
from datetime import UTC, datetime
from unittest.mock import create_autospec

import pytest
from fastapi.testclient import TestClient

from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    QueryOutcome,
)
from weather_analytics_dashboard.bootstrap import bootstrap
from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH
from weather_analytics_dashboard.domain import (
    LocationNotFoundError,
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    ResolvedLocation,
    WeatherData,
)
from weather_analytics_dashboard.presentation.api.app import create_app
from weather_analytics_dashboard.presentation.api.dependencies import (
    get_current_weather_service,
)
from weather_analytics_dashboard.presentation.errors import error_message_for

INVALID_LOCATION_MESSAGE = (
    f"Invalid parameter 'location': must have 1 to {MAX_LOCATION_LENGTH} "
    "characters, not counting surrounding spaces"
)


@pytest.fixture
def weather_service():
    """Stand in for the use case, returning the weather of Atlantis (ZA)."""
    service = create_autospec(GetCurrentWeatherService, instance=True)
    service.execute.return_value = QueryOutcome(
        result=WeatherData(
            location="Atlantis",
            resolved_location=ResolvedLocation(
                name="Atlantis", region="Western Cape", country_code="ZA"
            ),
            temperature=17.6,
            timestamp=datetime(2026, 11, 28, 12, 0, 0, tzinfo=UTC),
        ),
        saved=True,
    )
    return service


@pytest.fixture
def api_client(weather_service):
    """Create a client for a fresh app whose use case is the weather_service double."""
    app = create_app(bootstrap)
    app.dependency_overrides[get_current_weather_service] = lambda: weather_service
    return TestClient(app)


class TestGetCurrentWeatherEndpoint:
    """Successful current weather request."""

    def test_returns_200_with_requested_location_resolved_location_and_temperature(
        self, api_client
    ):
        response = api_client.get("/weather/current", params={"location": "Atlantis"})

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
            "saved_to_history": True,
        }

    def test_returns_200_saying_the_query_was_not_saved_when_saving_failed(
        self, api_client, weather_service
    ):
        weather_service.execute.return_value = QueryOutcome(
            result=weather_service.execute.return_value.result, saved=False
        )

        response = api_client.get("/weather/current", params={"location": "Atlantis"})

        assert response.status_code == 200
        assert response.json()["saved_to_history"] is False

    def test_passes_location_and_country_code_to_the_service_unchanged(
        self, api_client, weather_service
    ):
        api_client.get(
            "/weather/current",
            params={"location": "Atlantis, Maryland", "country_code": "US"},
        )

        weather_service.execute.assert_awaited_once_with(
            "Atlantis, Maryland", country_code="US"
        )

    def test_passes_country_code_in_upper_case_to_the_service(
        self, api_client, weather_service
    ):
        api_client.get(
            "/weather/current", params={"location": "Pamplona", "country_code": "es"}
        )

        weather_service.execute.assert_awaited_once_with("Pamplona", country_code="ES")

    def test_passes_no_country_code_to_the_service_when_omitted(
        self, api_client, weather_service
    ):
        api_client.get("/weather/current", params={"location": "Atlantis"})

        weather_service.execute.assert_awaited_once_with("Atlantis", country_code=None)

    def test_passes_the_location_without_surrounding_spaces_to_the_service(
        self, api_client, weather_service
    ):
        api_client.get("/weather/current", params={"location": "  Pamplona  "})

        weather_service.execute.assert_awaited_once_with("Pamplona", country_code=None)


class TestLocationLimits:
    """Accepted and rejected locations, including the shortest and longest allowed."""

    def test_rejects_a_missing_location_with_400_invalid_input(
        self, api_client, weather_service
    ):
        response = api_client.get("/weather/current")

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert "location" in error["message"]
        weather_service.execute.assert_not_awaited()

    @pytest.mark.parametrize("location", ["", "   "])
    def test_rejects_a_blank_location_with_400_invalid_input(
        self, api_client, weather_service, location
    ):
        response = api_client.get("/weather/current", params={"location": location})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == INVALID_LOCATION_MESSAGE
        weather_service.execute.assert_not_awaited()

    def test_accepts_a_location_of_one_character(self, api_client, weather_service):
        response = api_client.get("/weather/current", params={"location": "a"})

        assert response.status_code == 200
        weather_service.execute.assert_awaited_once_with("a", country_code=None)

    def test_rejects_a_location_longer_than_the_maximum_with_400_invalid_input(
        self, api_client, weather_service
    ):
        location = "a" * (MAX_LOCATION_LENGTH + 1)

        response = api_client.get("/weather/current", params={"location": location})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == INVALID_LOCATION_MESSAGE
        weather_service.execute.assert_not_awaited()

    def test_accepts_a_location_of_exactly_the_maximum_length(
        self, api_client, weather_service
    ):
        location = "a" * MAX_LOCATION_LENGTH

        response = api_client.get("/weather/current", params={"location": location})

        assert response.status_code == 200
        weather_service.execute.assert_awaited_once_with(location, country_code=None)


class TestInvalidCountryCode:
    """Rejection of a country_code that is not an ISO-3166-1 alpha-2 code."""

    @pytest.mark.parametrize("country_code", ["E", "ESP", "E1"])
    def test_rejects_a_country_code_that_is_not_two_letters_with_400_invalid_input(
        self, api_client, weather_service, country_code
    ):
        response = api_client.get(
            "/weather/current",
            params={"location": "Pamplona", "country_code": country_code},
        )

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == (
            "Invalid parameter 'country_code': "
            "must be a two-letter ISO-3166-1 code (e.g., ES)"
        )
        weather_service.execute.assert_not_awaited()


class TestErrorMapping:
    """Errors raised by the use case, rendered as the API error body."""

    @pytest.mark.parametrize(
        ("exc", "status_code", "code"),
        [
            (LocationNotFoundError("Atlantis"), 404, "LOCATION_NOT_FOUND"),
            (ProviderRateLimitError(), 503, "RATE_LIMITED"),
            (ProviderUnavailableError(), 503, "EXTERNAL_API_ERROR"),
            (ProviderInvalidResponseError(), 502, "EXTERNAL_API_ERROR"),
            (ProviderInvalidRequestError(), 500, "INTERNAL_ERROR"),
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
        self, api_client, weather_service, exc, status_code, code
    ):
        weather_service.execute.side_effect = exc
        # A 500 must reach the test as a response, not as the re-raised exception.
        client = TestClient(api_client.app, raise_server_exceptions=False)

        response = client.get("/weather/current", params={"location": "Atlantis"})

        assert response.status_code == status_code
        assert response.json() == {
            "error": {"code": code, "message": error_message_for(exc)}
        }

    # Logging of domain errors
    # - a domain error that becomes INTERNAL_ERROR is logged as ERROR with its
    #   traceback
    # - a domain error with any other code stays a WARNING without traceback
    def test_logs_a_domain_error_that_becomes_internal_error_with_its_traceback(
        self, api_client, weather_service, caplog
    ):
        exc = ProviderInvalidRequestError()
        weather_service.execute.side_effect = exc
        client = TestClient(api_client.app, raise_server_exceptions=False)

        client.get("/weather/current", params={"location": "Atlantis"})

        errors = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert len(errors) == 1
        assert errors[0].exc_info is not None
        assert errors[0].exc_info[1] is exc

    def test_logs_a_domain_error_with_another_code_as_a_warning_without_traceback(
        self, api_client, weather_service, caplog
    ):
        weather_service.execute.side_effect = LocationNotFoundError("Atlantis")

        api_client.get("/weather/current", params={"location": "Atlantis"})

        assert [r.levelno for r in caplog.records] == [logging.WARNING]
        assert caplog.records[0].exc_info is None

    def test_leaves_the_traceback_of_an_unexpected_error_to_the_server(
        self, api_client, weather_service, caplog
    ):
        # Starlette re-raises after the handler for Exception, and the server logs
        # that traceback: logging it here as well would print it twice.
        weather_service.execute.side_effect = RuntimeError("boom")
        client = TestClient(api_client.app, raise_server_exceptions=False)

        client.get("/weather/current", params={"location": "Atlantis"})

        assert [record for record in caplog.records if record.exc_info] == []


class TestWiredEndpoint:
    """Request through the real container, with only the network mocked."""

    def test_returns_the_weather_found_by_the_wired_provider(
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
            json={"current": {"time": "2026-11-29T16:00", "temperature_2m": 20.3}}
        )

        # The with block runs the lifespan, which builds and closes the container.
        with TestClient(create_app(lambda: bootstrap(settings))) as client:
            response = client.get(
                "/weather/current",
                params={"location": "Atlantis", "country_code": "us"},
            )

        assert response.status_code == 200
        assert response.json() == {
            "location": "Atlantis",
            "resolved_location": {
                "name": "Atlantis",
                "region": "Florida",
                "country_code": "US",
            },
            "temperature": 20.3,
            "timestamp": "2026-11-29T16:00:00Z",
            "saved_to_history": True,
        }
        geocoding_request = httpx_mock.get_requests()[0]
        assert geocoding_request.url.params["countryCode"] == "US"
