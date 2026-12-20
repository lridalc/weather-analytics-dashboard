"""Integration tests for the 'weather history' CLI command."""

import logging
import sqlite3
from datetime import UTC, date, datetime, timedelta
from unittest.mock import create_autospec

import pytest
from click.testing import CliRunner

from weather_analytics_dashboard.application import GetQueryHistoryService
from weather_analytics_dashboard.bootstrap import Container
from weather_analytics_dashboard.config import ConfigurationError
from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH
from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    HistoryEntry,
    HistoryStorageError,
    ResolvedLocation,
    WeatherData,
)
from weather_analytics_dashboard.presentation.cli import main as cli_main
from weather_analytics_dashboard.presentation.cli.main import EXIT_CODES, cli
from weather_analytics_dashboard.presentation.errors import error_message_for

INVALID_LOCATION_MESSAGE = (
    f"Invalid value for 'LOCATION': must have 1 to {MAX_LOCATION_LENGTH} "
    "characters, not counting surrounding spaces"
)
PAMPLONA = ResolvedLocation(name="Pamplona", region="Navarre", country_code="ES")
PAMPLONA_COLOMBIA = ResolvedLocation(
    name="Pamplona", region="Norte de Santander", country_code="CO"
)


def make_forecast(resolved_location, days, first_day=date(2026, 12, 19)):
    """Build a forecast of the given number of days, starting on first_day."""
    return ForecastData(
        location="Pamplona",
        resolved_location=resolved_location,
        daily_forecasts=tuple(
            DailyForecast(
                date=first_day + timedelta(days=offset),
                min_temperature=3.0,
                max_temperature=8.0,
                avg_temperature=5.5,
            )
            for offset in range(days)
        ),
    )


def make_weather(resolved_location, temperature):
    """Build the current weather of a place, measured at 18:00 UTC."""
    return WeatherData(
        location="Pamplona",
        resolved_location=resolved_location,
        temperature=temperature,
        timestamp=datetime(2026, 12, 19, 18, 0, tzinfo=UTC),
    )


@pytest.fixture
def history_service():
    """Stand in for the use case, returning two queries about Pamplona (ES)."""
    service = create_autospec(GetQueryHistoryService, instance=True)
    service.execute.return_value = (
        HistoryEntry(
            queried_at=datetime(2026, 12, 19, 18, 2, tzinfo=UTC),
            result=make_weather(PAMPLONA, 7.4),
        ),
        HistoryEntry(
            queried_at=datetime(2026, 12, 19, 17, 55, tzinfo=UTC),
            result=make_forecast(PAMPLONA, 5),
        ),
    )
    return service


@pytest.fixture
def container(history_service):
    """Stand in for the container, holding the history_service double."""
    container = create_autospec(Container, instance=True)
    container.get_query_history_service = history_service
    return container


@pytest.fixture
def run_cli(container):
    """Run the CLI with the container double instead of the wired one."""

    def _run(args):
        return CliRunner().invoke(cli, args, obj=container, catch_exceptions=False)

    return _run


class TestWeatherHistoryCommand:
    """Successful history request."""

    def test_prints_the_place_and_one_row_per_query_and_exits_with_0(self, run_cli):
        result = run_cli(["history", "Pamplona"])

        assert result.exit_code == 0
        assert result.stdout == (
            "Pamplona, Navarre, ES\n"
            "Queried at (UTC)  Type      Result\n"
            "2026-12-19 18:02  current   7.4 °C at 2026-12-19 18:00 UTC\n"
            "2026-12-19 17:55  forecast  5 days, 2026-12-19 to 2026-12-23\n"
        )
        assert result.stderr == ""

    def test_separates_the_places_with_one_blank_line_in_the_order_given(
        self, run_cli, history_service
    ):
        history_service.execute.return_value = (
            HistoryEntry(
                queried_at=datetime(2026, 12, 19, 18, 2, tzinfo=UTC),
                result=make_weather(PAMPLONA_COLOMBIA, 14.2),
            ),
            HistoryEntry(
                queried_at=datetime(2026, 12, 19, 17, 55, tzinfo=UTC),
                result=make_weather(PAMPLONA, 7.4),
            ),
            HistoryEntry(
                queried_at=datetime(2026, 12, 19, 17, 50, tzinfo=UTC),
                result=make_weather(PAMPLONA_COLOMBIA, 13.9),
            ),
        )

        result = run_cli(["history", "Pamplona"])

        assert result.stdout == (
            "Pamplona, Norte de Santander, CO\n"
            "Queried at (UTC)  Type      Result\n"
            "2026-12-19 18:02  current   14.2 °C at 2026-12-19 18:00 UTC\n"
            "2026-12-19 17:50  current   13.9 °C at 2026-12-19 18:00 UTC\n"
            "\n"
            "Pamplona, Navarre, ES\n"
            "Queried at (UTC)  Type      Result\n"
            "2026-12-19 17:55  current   7.4 °C at 2026-12-19 18:00 UTC\n"
        )

    def test_leaves_out_region_and_country_code_when_the_provider_does_not_know_them(
        self, run_cli, history_service
    ):
        history_service.execute.return_value = (
            HistoryEntry(
                queried_at=datetime(2026, 12, 19, 18, 2, tzinfo=UTC),
                result=make_weather(
                    ResolvedLocation(name="Pamplona", region=None, country_code=None),
                    7.4,
                ),
            ),
        )

        result = run_cli(["history", "Pamplona"])

        assert result.stdout.splitlines()[0] == "Pamplona"

    def test_says_day_in_the_singular_for_a_forecast_of_one_day(
        self, run_cli, history_service
    ):
        history_service.execute.return_value = (
            HistoryEntry(
                queried_at=datetime(2026, 12, 19, 17, 55, tzinfo=UTC),
                result=make_forecast(PAMPLONA, 1),
            ),
        )

        result = run_cli(["history", "Pamplona"])

        assert (
            result.stdout.splitlines()[2]
            == "2026-12-19 17:55  forecast  1 day, 2026-12-19"
        )

    def test_says_0_days_for_a_saved_forecast_without_days(
        self, run_cli, history_service
    ):
        # The provider never returns one, but the history may hold it, written by
        # another version or by hand.
        history_service.execute.return_value = (
            HistoryEntry(
                queried_at=datetime(2026, 12, 19, 17, 55, tzinfo=UTC),
                result=make_forecast(PAMPLONA, 0),
            ),
        )

        result = run_cli(["history", "Pamplona"])

        assert result.exit_code == 0
        assert result.stdout.splitlines()[2] == "2026-12-19 17:55  forecast  0 days"

    def test_prints_a_message_and_exits_with_0_when_there_are_no_saved_queries(
        self, run_cli, history_service
    ):
        history_service.execute.return_value = ()

        result = run_cli(["history", "Atlantis"])

        assert result.exit_code == 0
        assert result.stdout == "No saved queries found for 'Atlantis'.\n"
        assert result.stderr == ""

    def test_passes_location_and_country_code_to_the_service_unchanged(
        self, run_cli, history_service
    ):
        run_cli(["history", "Pamplona, Navarre", "--country-code", "ES"])

        history_service.execute.assert_awaited_once_with(
            "Pamplona, Navarre", country_code="ES"
        )

    def test_passes_country_code_in_upper_case_to_the_service(
        self, run_cli, history_service
    ):
        run_cli(["history", "Pamplona", "--country-code", "es"])

        history_service.execute.assert_awaited_once_with("Pamplona", country_code="ES")

    def test_passes_the_location_without_surrounding_spaces_to_the_service(
        self, run_cli, history_service
    ):
        run_cli(["history", "  Pamplona  "])

        history_service.execute.assert_awaited_once_with("Pamplona", country_code=None)

    def test_passes_no_country_code_to_the_service_when_omitted(
        self, run_cli, history_service
    ):
        run_cli(["history", "Pamplona"])

        history_service.execute.assert_awaited_once_with("Pamplona", country_code=None)


class TestInvalidArguments:
    """Rejection of arguments that are not valid, before the service is called."""

    def test_rejects_a_missing_location_and_exits_with_2(
        self, run_cli, history_service
    ):
        result = run_cli(["history"])

        assert result.exit_code == 2
        assert "LOCATION" in result.stderr
        history_service.execute.assert_not_awaited()

    @pytest.mark.parametrize("location", ["", "   "])
    def test_rejects_a_blank_location_and_exits_with_2(
        self, run_cli, history_service, location
    ):
        result = run_cli(["history", location])

        assert result.exit_code == 2
        assert INVALID_LOCATION_MESSAGE in result.stderr
        history_service.execute.assert_not_awaited()

    @pytest.mark.parametrize("country_code", ["E", "ESP", "E1"])
    def test_rejects_a_country_code_that_is_not_two_letters_and_exits_with_2(
        self, run_cli, history_service, country_code
    ):
        result = run_cli(["history", "Pamplona", "--country-code", country_code])

        assert result.exit_code == 2
        assert (
            "Invalid value for '--country-code': "
            "must be a two-letter ISO-3166-1 code (e.g., ES)"
        ) in result.stderr
        history_service.execute.assert_not_awaited()


class TestErrorMapping:
    """Errors raised by the use case, rendered as a message and an exit code."""

    @pytest.mark.parametrize(
        ("exc", "exit_code"),
        [
            (HistoryStorageError("no such table: history"), 1),
            (RuntimeError("boom"), 1),
        ],
        ids=["history_storage", "other"],
    )
    def test_prints_each_error_message_to_stderr_and_exits_with_its_exit_code(
        self, run_cli, history_service, exc, exit_code
    ):
        history_service.execute.side_effect = exc

        result = run_cli(["history", "Pamplona"])

        assert result.exit_code == exit_code
        assert result.stderr == f"Error: {error_message_for(exc)}\n"
        assert result.stdout == ""

    def test_logs_a_history_storage_error_as_one_error_line_with_its_root_cause(
        self, run_cli, history_service, caplog
    ):
        exc = HistoryStorageError("Could not read the history")
        exc.__cause__ = sqlite3.OperationalError("database is locked")
        history_service.execute.side_effect = exc

        run_cli(["history", "Pamplona"])

        errors = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert [r.getMessage() for r in errors] == [
            (
                "Command failed with HistoryStorageError: "
                "OperationalError: database is locked"
            )
        ]
        assert errors[0].exc_info is None

    def test_logs_the_traceback_of_a_history_storage_error_only_at_debug(
        self, run_cli, history_service, caplog
    ):
        caplog.set_level(logging.DEBUG)
        exc = HistoryStorageError("Could not read the history")
        history_service.execute.side_effect = exc

        run_cli(["history", "Pamplona"])

        with_traceback = [r for r in caplog.records if r.exc_info]
        assert [r.levelno for r in with_traceback] == [logging.DEBUG]
        assert with_traceback[0].exc_info[1] is exc


class TestContainerClosing:
    """The container's resources are released after every command."""

    def test_closes_the_container_after_a_successful_lookup(self, run_cli, container):
        run_cli(["history", "Pamplona"])

        container.aclose.assert_awaited_once()

    def test_closes_the_container_also_when_the_service_fails(
        self, run_cli, container, history_service
    ):
        history_service.execute.side_effect = HistoryStorageError()

        run_cli(["history", "Pamplona"])

        container.aclose.assert_awaited_once()


class TestHelp:
    """The command's help explains its option and its exit codes."""

    def test_says_it_shows_every_place_the_location_leads_to_up_to_10_each(
        self, run_cli
    ):
        result = run_cli(["history", "--help"])

        # Click wraps the help to the terminal width.
        help_text = " ".join(result.stdout.split())
        assert (
            "Show the saved queries of every place LOCATION leads to. "
            "Up to 10 per place, grouped by place found."
        ) in help_text

    def test_explains_the_country_code_option(self, run_cli):
        result = run_cli(["history", "--help"])

        assert "Two-letter ISO-3166-1 country code" in result.stdout

    def test_lists_every_exit_code_with_its_error_code(self, run_cli):
        result = run_cli(["history", "--help"])

        assert "0  success" in result.stdout
        for code, exit_code in EXIT_CODES.items():
            assert f"{exit_code}  {code}" in result.stdout


class TestWiredCommand:
    """Command through the real container, with only the network mocked."""

    def test_prints_the_query_saved_by_the_now_command(self, httpx_mock):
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

        # No obj: the cli group must build the container itself, each time.
        CliRunner().invoke(cli, ["now", "Atlantis"], catch_exceptions=False)
        result = CliRunner().invoke(
            cli, ["history", "Atlantis"], catch_exceptions=False
        )

        assert result.exit_code == 0
        lines = result.stdout.splitlines()
        assert lines[0] == "Atlantis, Florida, US"
        assert lines[2].endswith("current   20.3 °C at 2026-11-29 16:00 UTC")

    def test_explains_an_invalid_configuration_and_exits_with_1_without_a_traceback(
        self, monkeypatch, httpx_mock
    ):
        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")

        result = CliRunner().invoke(
            cli, ["history", "Atlantis"], catch_exceptions=False
        )

        assert result.exit_code == 1
        assert "REQUEST_TIMEOUT_SECONDS" in result.stderr
        assert "Traceback" not in result.stderr
        assert result.stderr.endswith(
            "Error: Invalid configuration. See the messages above.\n"
        )
        assert httpx_mock.get_requests() == []

    def test_logs_no_traceback_for_a_configuration_error_on_its_own(
        self, monkeypatch, caplog
    ):
        def failing_bootstrap():
            raise ConfigurationError("Configuration validation failed")

        monkeypatch.setattr(cli_main, "bootstrap", failing_bootstrap)

        result = CliRunner().invoke(
            cli, ["history", "Atlantis"], catch_exceptions=False
        )

        assert result.exit_code == 1
        assert (
            result.stderr == "Error: Invalid configuration. See the messages above.\n"
        )
        assert [record for record in caplog.records if record.exc_info] == []
