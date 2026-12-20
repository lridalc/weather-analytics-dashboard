"""Integration tests for the 'weather forecast' CLI command."""

import logging
from dataclasses import replace
from datetime import date
from unittest.mock import create_autospec

import pytest
from click.testing import CliRunner

from weather_analytics_dashboard.application import (
    GetForecastWeatherService,
    QueryOutcome,
)
from weather_analytics_dashboard.bootstrap import Container
from weather_analytics_dashboard.config import ConfigurationError
from weather_analytics_dashboard.config.constants import MAX_LOCATION_LENGTH
from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    LocationNotFoundError,
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    ResolvedLocation,
)
from weather_analytics_dashboard.presentation.cli import main as cli_main
from weather_analytics_dashboard.presentation.cli.main import EXIT_CODES, cli
from weather_analytics_dashboard.presentation.errors import error_message_for

INVALID_LOCATION_MESSAGE = (
    f"Invalid value for 'LOCATION': must have 1 to {MAX_LOCATION_LENGTH} "
    "characters, not counting surrounding spaces"
)
INVALID_DAYS_MESSAGE = "Invalid value for '--days': must be an integer from 1 to 16"


@pytest.fixture
def forecast_service():
    """Stand in for the use case, returning a two-day forecast of Atlantis (ZA)."""
    service = create_autospec(GetForecastWeatherService, instance=True)
    service.execute.return_value = QueryOutcome(
        result=ForecastData(
            location="Atlantis",
            resolved_location=ResolvedLocation(
                name="Atlantis", region="Western Cape", country_code="ZA"
            ),
            daily_forecasts=(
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
            ),
        ),
        saved=True,
    )
    return service


@pytest.fixture
def container(forecast_service):
    """Stand in for the container, holding the forecast_service double."""
    container = create_autospec(Container, instance=True)
    container.get_forecast_weather_service = forecast_service
    return container


@pytest.fixture
def run_cli(container):
    """Run the CLI with the container double instead of the wired one."""

    def _run(args):
        return CliRunner().invoke(cli, args, obj=container, catch_exceptions=False)

    return _run


class TestWeatherForecastCommand:
    """Successful forecast request."""

    def test_prints_the_place_and_one_table_row_per_day_and_exits_with_0(self, run_cli):
        result = run_cli(["forecast", "Atlantis", "--days=2"])

        assert result.exit_code == 0
        assert result.stdout == (
            "Atlantis, Western Cape, ZA\n"
            "Date           Min    Max    Avg (°C)\n"
            "2026-12-06    12.1   19.3   15.7\n"
            "2026-12-07    11.0   21.5   16.2\n"
        )
        assert result.stderr == ""

    def test_leaves_out_region_and_country_code_when_the_provider_does_not_know_them(
        self, run_cli, forecast_service
    ):
        outcome = forecast_service.execute.return_value
        forecast_service.execute.return_value = replace(
            outcome,
            result=replace(
                outcome.result,
                resolved_location=ResolvedLocation(
                    name="Atlantis", region=None, country_code=None
                ),
            ),
        )

        result = run_cli(["forecast", "Atlantis"])

        assert result.stdout.splitlines()[0] == "Atlantis"

    def test_passes_location_days_and_country_code_to_the_service_unchanged(
        self, run_cli, forecast_service
    ):
        run_cli(
            ["forecast", "Atlantis, Maryland", "--days", "3", "--country-code", "US"]
        )

        forecast_service.execute.assert_awaited_once_with(
            "Atlantis, Maryland", 3, country_code="US"
        )

    def test_uses_5_days_and_no_country_code_when_both_are_omitted(
        self, run_cli, forecast_service
    ):
        run_cli(["forecast", "Atlantis"])

        forecast_service.execute.assert_awaited_once_with(
            "Atlantis", 5, country_code=None
        )

    def test_passes_the_country_code_in_upper_case_and_the_location_without_spaces(
        self, run_cli, forecast_service
    ):
        run_cli(["forecast", "  Pamplona  ", "--country-code", "es"])

        forecast_service.execute.assert_awaited_once_with(
            "Pamplona", 5, country_code="ES"
        )


class TestFewerDaysThanRequested:
    """The provider may have no data yet for the last days (ADR-030)."""

    def test_prints_the_days_found_and_notes_the_shortfall_on_stderr(self, run_cli):
        result = run_cli(["forecast", "Atlantis", "--days=3"])

        assert result.exit_code == 0
        assert len(result.stdout.splitlines()) == 4  # place, header and two days
        assert result.stderr == (
            "Note: 2 of the 3 days requested are shown; "
            "the provider has no data for the rest yet.\n"
        )


class TestNotSaved:
    """A forecast that could not be saved is shown all the same, with a note."""

    def test_prints_the_forecast_and_a_note_on_stderr_and_exits_with_0(
        self, run_cli, forecast_service
    ):
        forecast_service.execute.return_value = replace(
            forecast_service.execute.return_value, saved=False
        )

        result = run_cli(["forecast", "Atlantis", "--days=2"])

        assert result.exit_code == 0
        assert len(result.stdout.splitlines()) == 4  # place, header and two days
        assert result.stderr == (
            "Note: this query could not be saved to the history.\n"
        )

    def test_prints_both_notes_when_days_are_missing_and_saving_failed(
        self, run_cli, forecast_service
    ):
        forecast_service.execute.return_value = replace(
            forecast_service.execute.return_value, saved=False
        )

        result = run_cli(["forecast", "Atlantis", "--days=3"])

        assert result.stderr == (
            "Note: 2 of the 3 days requested are shown; "
            "the provider has no data for the rest yet.\n"
            "Note: this query could not be saved to the history.\n"
        )


class TestInvalidLocationAndCountryCode:
    """Rejection through the validators shared with 'weather now'.

    Their limits are covered in test_cli_now.py; these cases only check that this
    command uses them.
    """

    def test_rejects_a_missing_location_and_exits_with_2(
        self, run_cli, forecast_service
    ):
        result = run_cli(["forecast"])

        assert result.exit_code == 2
        assert "LOCATION" in result.stderr
        forecast_service.execute.assert_not_awaited()

    def test_rejects_a_blank_location_and_exits_with_2(self, run_cli, forecast_service):
        result = run_cli(["forecast", "   "])

        assert result.exit_code == 2
        assert INVALID_LOCATION_MESSAGE in result.stderr
        forecast_service.execute.assert_not_awaited()

    def test_rejects_a_country_code_that_is_not_two_letters_and_exits_with_2(
        self, run_cli, forecast_service
    ):
        result = run_cli(["forecast", "Pamplona", "--country-code", "ESP"])

        assert result.exit_code == 2
        assert (
            "Invalid value for '--country-code': "
            "must be a two-letter ISO-3166-1 code (e.g., ES)"
        ) in result.stderr
        forecast_service.execute.assert_not_awaited()


class TestDaysRange:
    """Accepted and rejected --days values: 1 to 16, the range Open-Meteo accepts.

    The value goes as --days=VALUE so that click never reads -1 as another option.
    """

    @pytest.mark.parametrize("days", ["0", "17", "-1", "abc", "2.5"])
    def test_rejects_days_that_are_not_an_integer_from_1_to_16_and_exits_with_2(
        self, run_cli, forecast_service, days
    ):
        result = run_cli(["forecast", "Pamplona", f"--days={days}"])

        assert result.exit_code == 2
        assert INVALID_DAYS_MESSAGE in result.stderr
        forecast_service.execute.assert_not_awaited()

    @pytest.mark.parametrize("days", [1, 16])
    def test_accepts_the_limits_of_the_range(self, run_cli, forecast_service, days):
        result = run_cli(["forecast", "Pamplona", f"--days={days}"])

        assert result.exit_code == 0
        forecast_service.execute.assert_awaited_once_with(
            "Pamplona", days, country_code=None
        )


class TestErrorMapping:
    """Errors raised by the use case, rendered as a message and an exit code."""

    @pytest.mark.parametrize(
        ("exc", "exit_code"),
        [
            (LocationNotFoundError("Atlantis"), 3),
            (ProviderRateLimitError(), 4),
            (ProviderUnavailableError(), 5),
            (ProviderInvalidResponseError(), 5),
            (ProviderInvalidRequestError(), 1),
            (RuntimeError("boom"), 1),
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
    def test_prints_each_error_message_to_stderr_and_exits_with_its_exit_code(
        self, run_cli, forecast_service, exc, exit_code
    ):
        forecast_service.execute.side_effect = exc

        result = run_cli(["forecast", "Atlantis"])

        assert result.exit_code == exit_code
        assert result.stderr == f"Error: {error_message_for(exc)}\n"
        assert result.stdout == ""

    # Logging of domain errors
    # - a domain error that becomes INTERNAL_ERROR is logged as ERROR with its
    #   traceback
    # - a domain error with any other code stays a WARNING without traceback
    def test_logs_a_domain_error_that_becomes_internal_error_with_its_traceback(
        self, run_cli, forecast_service, caplog
    ):
        exc = ProviderInvalidRequestError()
        forecast_service.execute.side_effect = exc

        run_cli(["forecast", "Atlantis"])

        errors = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert len(errors) == 1
        assert errors[0].exc_info is not None
        assert errors[0].exc_info[1] is exc

    def test_logs_a_domain_error_with_another_code_as_a_warning_without_traceback(
        self, run_cli, forecast_service, caplog
    ):
        forecast_service.execute.side_effect = LocationNotFoundError("Atlantis")

        run_cli(["forecast", "Atlantis"])

        assert [r.levelno for r in caplog.records] == [logging.WARNING]
        assert caplog.records[0].exc_info is None


class TestContainerClosing:
    """The container's resources are released after every command."""

    def test_closes_the_container_after_a_successful_forecast(self, run_cli, container):
        run_cli(["forecast", "Atlantis"])

        container.aclose.assert_awaited_once()

    def test_closes_the_container_also_when_the_service_fails(
        self, run_cli, container, forecast_service
    ):
        forecast_service.execute.side_effect = ProviderUnavailableError()

        run_cli(["forecast", "Atlantis"])

        container.aclose.assert_awaited_once()


class TestHelp:
    """The command's help explains --days and its exit codes."""

    def test_explains_the_days_option_with_its_range_and_default(self, run_cli):
        result = run_cli(["forecast", "--help"])

        # click wraps the help to the terminal width, so line breaks are ignored.
        help_text = " ".join(result.stdout.split())
        assert "from 1 to 16" in help_text
        assert "[default: 5]" in help_text

    def test_lists_every_exit_code_with_its_error_code(self, run_cli):
        result = run_cli(["forecast", "--help"])

        assert "0  success" in result.stdout
        for code, exit_code in EXIT_CODES.items():
            assert f"{exit_code}  {code}" in result.stdout


class TestWiredCommand:
    """Command through the real container, with only the network mocked."""

    def test_prints_the_forecast_found_by_the_wired_provider(self, httpx_mock):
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
                    "temperature_2m_min": [18.4, -0.5],
                    "temperature_2m_max": [25.1, 24.6],
                    "temperature_2m_mean": [21.7, 12.0],
                }
            }
        )

        # No obj: the command must build the container itself.
        result = CliRunner().invoke(
            cli,
            ["forecast", "Atlantis", "--days=2", "--country-code", "us"],
            catch_exceptions=False,
        )

        assert result.exit_code == 0
        assert result.stdout == (
            "Atlantis, Florida, US\n"
            "Date           Min    Max    Avg (°C)\n"
            "2026-12-06    18.4   25.1   21.7\n"
            "2026-12-07    -0.5   24.6   12.0\n"
        )
        forecast_request = httpx_mock.get_requests()[1]
        assert forecast_request.url.params["forecast_days"] == "2"

    def test_explains_an_invalid_configuration_and_exits_with_1_without_a_traceback(
        self, monkeypatch, httpx_mock
    ):
        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")

        result = CliRunner().invoke(
            cli, ["forecast", "Atlantis"], catch_exceptions=False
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
        # Without get_settings(), nothing raises the log level to CRITICAL first:
        # the command itself must keep the traceback out.
        def failing_bootstrap():
            raise ConfigurationError("Configuration validation failed")

        monkeypatch.setattr(cli_main, "bootstrap", failing_bootstrap)

        result = CliRunner().invoke(
            cli, ["forecast", "Atlantis"], catch_exceptions=False
        )

        assert result.exit_code == 1
        assert (
            result.stderr == "Error: Invalid configuration. See the messages above.\n"
        )
        assert [record for record in caplog.records if record.exc_info] == []
