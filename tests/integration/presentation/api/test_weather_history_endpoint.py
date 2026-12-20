"""Integration tests for the /weather/history endpoint."""

import logging
import sqlite3
from datetime import UTC, date, datetime
from unittest.mock import create_autospec

import pytest
from fastapi.testclient import TestClient

from weather_analytics_dashboard.application import GetQueryHistoryService
from weather_analytics_dashboard.bootstrap import bootstrap
from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH
from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    HistoryEntry,
    HistoryStorageError,
    ResolvedLocation,
    WeatherData,
)
from weather_analytics_dashboard.presentation.api.app import create_app
from weather_analytics_dashboard.presentation.api.dependencies import (
    get_query_history_service,
)

INVALID_LOCATION_MESSAGE = (
    f"Invalid parameter 'location': must have 1 to {MAX_LOCATION_LENGTH} "
    "characters, not counting surrounding spaces"
)
LONDON = ResolvedLocation(name="London", region="England", country_code="GB")
LONDON_ONTARIO = ResolvedLocation(name="London", region="Ontario", country_code="CA")


@pytest.fixture
def history_service():
    """Stand in for the use case, returning a forecast and a current query.

    The forecast of London (GB) is the most recent; the current weather of London
    (CA) is older, so the places come in that order.
    """
    service = create_autospec(GetQueryHistoryService, instance=True)
    service.execute.return_value = (
        HistoryEntry(
            queried_at=datetime(2026, 12, 19, 9, 5, tzinfo=UTC),
            result=ForecastData(
                location="london",
                resolved_location=LONDON,
                daily_forecasts=(
                    DailyForecast(
                        date=date(2026, 12, 19),
                        min_temperature=3.0,
                        max_temperature=8.0,
                        avg_temperature=5.5,
                    ),
                ),
            ),
        ),
        HistoryEntry(
            queried_at=datetime(2026, 12, 19, 9, 0, tzinfo=UTC),
            result=WeatherData(
                location="London",
                resolved_location=LONDON_ONTARIO,
                temperature=-2.4,
                timestamp=datetime(2026, 12, 19, 8, 45, tzinfo=UTC),
            ),
        ),
    )
    return service


@pytest.fixture
def api_client(history_service):
    """Create a client for a fresh app whose use case is the history_service double."""
    app = create_app(bootstrap)
    app.dependency_overrides[get_query_history_service] = lambda: history_service
    return TestClient(app)


class TestGetQueryHistoryEndpoint:
    """Successful history request."""

    def test_returns_200_with_the_entries_grouped_by_place(self, api_client):
        response = api_client.get("/weather/history", params={"location": "london"})

        assert response.status_code == 200
        assert response.json() == {
            "location": "london",
            "places": [
                {
                    "resolved_location": {
                        "name": "London",
                        "region": "England",
                        "country_code": "GB",
                    },
                    "entries": [
                        {
                            "query_type": "forecast",
                            "queried_at": "2026-12-19T09:05:00Z",
                            "location": "london",
                            "daily_forecasts": [
                                {
                                    "date": "2026-12-19",
                                    "min_temperature": 3.0,
                                    "max_temperature": 8.0,
                                    "avg_temperature": 5.5,
                                }
                            ],
                        }
                    ],
                },
                {
                    "resolved_location": {
                        "name": "London",
                        "region": "Ontario",
                        "country_code": "CA",
                    },
                    "entries": [
                        {
                            "query_type": "current",
                            "queried_at": "2026-12-19T09:00:00Z",
                            "location": "London",
                            "temperature": -2.4,
                            "timestamp": "2026-12-19T08:45:00Z",
                        }
                    ],
                },
            ],
        }

    def test_returns_200_with_no_places_when_there_is_no_history(
        self, api_client, history_service
    ):
        history_service.execute.return_value = ()

        response = api_client.get("/weather/history", params={"location": "Atlantis"})

        assert response.status_code == 200
        assert response.json() == {"location": "Atlantis", "places": []}

    def test_passes_location_and_country_code_in_upper_case_to_the_service(
        self, api_client, history_service
    ):
        api_client.get(
            "/weather/history", params={"location": "  London  ", "country_code": "gb"}
        )

        history_service.execute.assert_awaited_once_with("London", country_code="GB")

    def test_passes_no_country_code_when_it_is_omitted(
        self, api_client, history_service
    ):
        api_client.get("/weather/history", params={"location": "London"})

        history_service.execute.assert_awaited_once_with("London", country_code=None)


class TestInvalidLocationAndCountryCode:
    """Rejection through the validators shared with the other weather routes."""

    def test_rejects_a_missing_location_with_400_invalid_input(
        self, api_client, history_service
    ):
        response = api_client.get("/weather/history")

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert "location" in error["message"]
        history_service.execute.assert_not_awaited()

    def test_rejects_a_blank_location_with_400_invalid_input(
        self, api_client, history_service
    ):
        response = api_client.get("/weather/history", params={"location": "   "})

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == INVALID_LOCATION_MESSAGE
        history_service.execute.assert_not_awaited()

    def test_rejects_a_country_code_that_is_not_two_letters_with_400_invalid_input(
        self, api_client, history_service
    ):
        response = api_client.get(
            "/weather/history", params={"location": "London", "country_code": "GBR"}
        )

        assert response.status_code == 400
        error = response.json()["error"]
        assert error["code"] == "INVALID_INPUT"
        assert error["message"] == (
            "Invalid parameter 'country_code': "
            "must be a two-letter ISO-3166-1 code (e.g., ES)"
        )
        history_service.execute.assert_not_awaited()


class TestStorageError:
    """The history cannot be read."""

    def test_returns_500_without_the_details_of_the_error(
        self, api_client, history_service
    ):
        history_service.execute.side_effect = HistoryStorageError(
            "no such table: history in /srv/wad/data/history.db"
        )
        client = TestClient(api_client.app, raise_server_exceptions=False)

        response = client.get("/weather/history", params={"location": "London"})

        assert response.status_code == 500
        assert response.json() == {
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred.",
            }
        }
        assert "history.db" not in response.text

    def test_logs_the_error_as_one_error_line_with_its_root_cause(
        self, api_client, history_service, caplog
    ):
        exc = HistoryStorageError("Could not read the history")
        exc.__cause__ = sqlite3.OperationalError("database is locked")
        history_service.execute.side_effect = exc
        client = TestClient(api_client.app, raise_server_exceptions=False)

        client.get("/weather/history", params={"location": "London"})

        errors = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert [r.getMessage() for r in errors] == [
            (
                "Request failed with HistoryStorageError: "
                "OperationalError: database is locked"
            )
        ]
        assert errors[0].exc_info is None

    def test_logs_the_traceback_of_the_error_only_at_debug(
        self, api_client, history_service, caplog
    ):
        caplog.set_level(logging.DEBUG)
        exc = HistoryStorageError("Could not read the history")
        history_service.execute.side_effect = exc
        client = TestClient(api_client.app, raise_server_exceptions=False)

        client.get("/weather/history", params={"location": "London"})

        with_traceback = [r for r in caplog.records if r.exc_info]
        assert [r.levelno for r in with_traceback] == [logging.DEBUG]
        assert with_traceback[0].exc_info[1] is exc


class TestWiredEndpoint:
    """Request through the real container, with only the network mocked."""

    def test_returns_the_query_saved_by_the_current_weather_endpoint(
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
            client.get("/weather/current", params={"location": "Atlantis"})
            response = client.get("/weather/history", params={"location": "Atlantis"})

        assert response.status_code == 200
        body = response.json()
        assert body["location"] == "Atlantis"
        (place,) = body["places"]
        assert place["resolved_location"] == {
            "name": "Atlantis",
            "region": "Florida",
            "country_code": "US",
        }
        (entry,) = place["entries"]
        assert entry["query_type"] == "current"
        assert entry["location"] == "Atlantis"
        assert entry["temperature"] == 20.3
        assert entry["timestamp"] == "2026-11-29T16:00:00Z"
        assert len(httpx_mock.get_requests()) == 2
