"""Integration tests for the 'weather now' CLI command."""

import logging
from datetime import UTC, datetime
from unittest.mock import create_autospec

import pytest
from click.testing import CliRunner

from weather_analytics_dashboard.application import (
    GetCurrentWeatherService,
    QueryOutcome,
)
from weather_analytics_dashboard.bootstrap import Container, bootstrap
from weather_analytics_dashboard.config import ConfigurationError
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
from weather_analytics_dashboard.presentation.cli.main import EXIT_CODES, cli
from weather_analytics_dashboard.presentation.errors import ErrorCode, error_message_for

INVALID_LOCATION_MESSAGE = (
    f"Invalid value for 'LOCATION': must have 1 to {MAX_LOCATION_LENGTH} "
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
def container(weather_service):
    """Stand in for the container, holding the weather_service double."""
    container = create_autospec(Container, instance=True)
    container.get_current_weather_service = weather_service
    return container


@pytest.fixture
def run_cli(container):
    """Run the CLI with the container double instead of the wired one."""

    def _run(args):
        return CliRunner().invoke(
            cli, args, obj=lambda: container, catch_exceptions=False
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

    def test_prints_a_note_on_stderr_and_exits_with_0_when_the_query_was_not_saved(
        self, run_cli, weather_service
    ):
        weather_service.execute.return_value = QueryOutcome(
            result=weather_service.execute.return_value.result, saved=False
        )

        result = run_cli(["now", "Atlantis"])

        assert result.exit_code == 0
        assert result.stdout.startswith("Atlantis, Western Cape, ZA\n")
        assert result.stderr == (
            "Note: this query could not be saved to the history.\n"
        )

    def test_leaves_out_region_and_country_code_when_the_provider_does_not_know_them(
        self, run_cli, weather_service
    ):
        weather_service.execute.return_value = QueryOutcome(
            result=WeatherData(
                location="Atlantis",
                resolved_location=ResolvedLocation(
                    name="Atlantis", region=None, country_code=None
                ),
                temperature=17.6,
                timestamp=datetime(2026, 11, 28, 12, 0, 0, tzinfo=UTC),
            ),
            saved=True,
        )

        result = run_cli(["now", "Atlantis"])

        assert result.stdout.splitlines()[0] == "Atlantis"

    def test_passes_location_and_country_code_to_the_service_unchanged(
        self, run_cli, weather_service
    ):
        run_cli(["now", "Atlantis, Maryland", "--country-code", "US"])

        weather_service.execute.assert_awaited_once_with(
            "Atlantis, Maryland", country_code="US"
        )

    def test_passes_country_code_in_upper_case_to_the_service(
        self, run_cli, weather_service
    ):
        run_cli(["now", "Pamplona", "--country-code", "es"])

        weather_service.execute.assert_awaited_once_with("Pamplona", country_code="ES")

    def test_passes_no_country_code_to_the_service_when_omitted(
        self, run_cli, weather_service
    ):
        run_cli(["now", "Atlantis"])

        weather_service.execute.assert_awaited_once_with("Atlantis", country_code=None)


class TestLocationLimits:
    """Accepted and rejected locations, including the shortest and longest allowed."""

    def test_rejects_a_missing_location_and_exits_with_2(
        self, run_cli, weather_service
    ):
        result = run_cli(["now"])

        assert result.exit_code == 2
        assert "LOCATION" in result.stderr
        weather_service.execute.assert_not_awaited()

    @pytest.mark.parametrize("location", ["", "   "])
    def test_rejects_a_blank_location_and_exits_with_2(
        self, run_cli, weather_service, location
    ):
        result = run_cli(["now", location])

        assert result.exit_code == 2
        assert INVALID_LOCATION_MESSAGE in result.stderr
        weather_service.execute.assert_not_awaited()

    def test_accepts_a_location_of_one_character(self, run_cli, weather_service):
        result = run_cli(["now", "a"])

        assert result.exit_code == 0
        weather_service.execute.assert_awaited_once_with("a", country_code=None)

    def test_rejects_a_location_longer_than_the_maximum_and_exits_with_2(
        self, run_cli, weather_service
    ):
        location = "a" * (MAX_LOCATION_LENGTH + 1)

        result = run_cli(["now", location])

        assert result.exit_code == 2
        assert INVALID_LOCATION_MESSAGE in result.stderr
        weather_service.execute.assert_not_awaited()

    def test_accepts_a_location_of_exactly_the_maximum_length(
        self, run_cli, weather_service
    ):
        location = "a" * MAX_LOCATION_LENGTH

        result = run_cli(["now", location])

        assert result.exit_code == 0
        weather_service.execute.assert_awaited_once_with(location, country_code=None)

    def test_passes_the_location_without_surrounding_spaces_to_the_service(
        self, run_cli, weather_service
    ):
        run_cli(["now", "  Pamplona  "])

        weather_service.execute.assert_awaited_once_with("Pamplona", country_code=None)


class TestInvalidCountryCode:
    """Rejection of a country code that is not an ISO-3166-1 alpha-2 code."""

    @pytest.mark.parametrize("country_code", ["E", "ESP", "E1"])
    def test_rejects_a_country_code_that_is_not_two_letters_and_exits_with_2(
        self, run_cli, weather_service, country_code
    ):
        result = run_cli(["now", "Pamplona", "--country-code", country_code])

        assert result.exit_code == 2
        assert (
            "Invalid value for '--country-code': "
            "must be a two-letter ISO-3166-1 code (e.g., ES)"
        ) in result.stderr
        weather_service.execute.assert_not_awaited()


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
        self, run_cli, weather_service, exc, exit_code
    ):
        weather_service.execute.side_effect = exc

        result = run_cli(["now", "Atlantis"])

        assert result.exit_code == exit_code
        assert result.stderr == f"Error: {error_message_for(exc)}\n"
        assert result.stdout == ""

    # Logging of domain errors
    # - a domain error that becomes INTERNAL_ERROR is logged as ERROR with its
    #   traceback
    # - a domain error with any other code stays a WARNING without traceback
    def test_logs_a_domain_error_that_becomes_internal_error_with_its_traceback(
        self, run_cli, weather_service, caplog
    ):
        exc = ProviderInvalidRequestError()
        weather_service.execute.side_effect = exc

        run_cli(["now", "Atlantis"])

        errors = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert len(errors) == 1
        assert errors[0].exc_info is not None
        assert errors[0].exc_info[1] is exc

    def test_logs_a_domain_error_with_another_code_as_a_warning_without_traceback(
        self, run_cli, weather_service, caplog
    ):
        weather_service.execute.side_effect = LocationNotFoundError("Atlantis")

        run_cli(["now", "Atlantis"])

        assert [r.levelno for r in caplog.records] == [logging.WARNING]
        assert caplog.records[0].exc_info is None


class TestContainerClosing:
    """The container's resources are released after every command."""

    def test_closes_the_container_after_a_successful_lookup(self, run_cli, container):
        run_cli(["now", "Atlantis"])

        container.aclose.assert_awaited_once()

    def test_closes_the_container_also_when_the_service_fails(
        self, run_cli, container, weather_service
    ):
        weather_service.execute.side_effect = ProviderUnavailableError()

        run_cli(["now", "Atlantis"])

        container.aclose.assert_awaited_once()


class TestExitCodesCompleteness:
    """Every error code has an explicit exit code."""

    def test_every_error_code_has_an_exit_code(self):
        missing = {code for code in ErrorCode if code not in EXIT_CODES}

        assert missing == set()


class TestHelp:
    """The command's help explains its option and its exit codes."""

    def test_explains_the_country_code_option(self, run_cli):
        result = run_cli(["now", "--help"])

        assert "Two-letter ISO-3166-1 country code" in result.stdout

    def test_lists_every_exit_code_with_its_error_code(self, run_cli):
        result = run_cli(["now", "--help"])

        assert "0  success" in result.stdout
        for code, exit_code in EXIT_CODES.items():
            assert f"{exit_code}  {code}" in result.stdout


class TestWiredCommand:
    """Command through the real container, with only the network mocked."""

    def test_prints_the_weather_found_by_the_wired_provider(self, httpx_mock):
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

        # Through bootstrap(), as the entry point hands it in.
        result = CliRunner().invoke(
            cli,
            ["now", "Atlantis", "--country-code", "us"],
            obj=bootstrap,
            catch_exceptions=False,
        )

        assert result.exit_code == 0
        assert result.stdout == (
            "Atlantis, Florida, US\nTemperature: 20.3 °C\nTime: 2026-11-29 16:00 UTC\n"
        )
        geocoding_request = httpx_mock.get_requests()[0]
        assert geocoding_request.url.params["countryCode"] == "US"

    def test_explains_an_invalid_configuration_and_exits_with_1_without_a_traceback(
        self, monkeypatch, httpx_mock
    ):
        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")

        result = CliRunner().invoke(
            cli, ["now", "Atlantis"], obj=bootstrap, catch_exceptions=False
        )

        assert result.exit_code == 1
        assert "REQUEST_TIMEOUT_SECONDS" in result.stderr
        assert "Traceback" not in result.stderr
        assert result.stderr.endswith(
            "Error: Invalid configuration. See the messages above.\n"
        )
        assert httpx_mock.get_requests() == []

    def test_logs_no_traceback_for_a_configuration_error_on_its_own(self, caplog):
        # Without get_settings(), nothing raises the log level to CRITICAL first:
        # the command itself must keep the traceback out.
        def failing_bootstrap():
            raise ConfigurationError("Configuration validation failed")

        result = CliRunner().invoke(
            cli, ["now", "Atlantis"], obj=failing_bootstrap, catch_exceptions=False
        )

        assert result.exit_code == 1
        assert (
            result.stderr == "Error: Invalid configuration. See the messages above.\n"
        )
        assert [record for record in caplog.records if record.exc_info] == []
