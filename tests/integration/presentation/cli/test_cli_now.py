"""Integration tests for the 'weather now' CLI command."""

from datetime import UTC, datetime
from unittest.mock import create_autospec

import pytest
from click.testing import CliRunner

from weather_analytics_dashboard.application import GetCurrentWeatherService
from weather_analytics_dashboard.domain import ResolvedLocation, WeatherData
from weather_analytics_dashboard.presentation.cli.main import cli


@pytest.fixture
def weather_service():
    """Stand in for the use case, returning the weather of Atlantis (ZA)."""
    service = create_autospec(GetCurrentWeatherService, instance=True)
    service.execute.return_value = WeatherData(
        location="Atlantis",
        resolved_location=ResolvedLocation(
            name="Atlantis", region="Western Cape", country_code="ZA"
        ),
        temperature=17.6,
        timestamp=datetime(2026, 11, 28, 12, 0, 0, tzinfo=UTC),
    )
    return service


@pytest.fixture
def run_cli(weather_service):
    """Run the CLI with the weather_service double as its use case."""

    def _run(args):
        return CliRunner().invoke(
            cli, args, obj=weather_service, catch_exceptions=False
        )

    return _run


class TestWeatherNowCommand:
    """Successful current weather request."""

    def test_prints_resolved_location_temperature_and_time_and_exits_with_0(
        self, run_cli
    ):
        result = run_cli(["now", "Atlantis"])

        assert result.exit_code == 0
        assert result.stdout == (
            "Atlantis, Western Cape, ZA\n"
            "Temperature: 17.6 °C\n"
            "Time: 2026-11-28 12:00 UTC\n"
        )
        assert result.stderr == ""


# --- Happy path ---
# leaves out the region and the country code when the provider does not know them
# passes location and country code to the service unchanged
# passes the country code in upper case to the service
# passes no country code to the service when omitted

# --- Invalid location ---
# rejects a missing location
# rejects a blank location with INVALID_INPUT
# accepts a location of one character
# rejects a location longer than the maximum with INVALID_INPUT
# accepts a location of exactly the maximum length

# --- Invalid country code ---
# rejects a country code that is not two letters with INVALID_INPUT

# --- Error mapping ---
# prints each error's code and message to stderr and exits with its exit code

# --- Wired command ---
# prints the weather found by the wired provider (bootstrap, httpx_mock)
