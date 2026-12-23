"""Unit tests for the error mapping shared by every interface."""

import logging
import sqlite3

import pytest

from weather_analytics_dashboard.domain import (
    DomainError,
    HistoryStorageError,
    LocationNotFoundError,
    ProviderError,
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from weather_analytics_dashboard.presentation.errors import (
    ERROR_CODES,
    ErrorCode,
    error_code_for,
    error_message_for,
    log_domain_error,
)


class TestErrorCodeFor:
    """Error code of each exception."""

    @pytest.mark.parametrize(
        ("exc", "expected"),
        [
            (LocationNotFoundError("Atlantis"), ErrorCode.LOCATION_NOT_FOUND),
            (ProviderRateLimitError(), ErrorCode.RATE_LIMITED),
            (ProviderUnavailableError(), ErrorCode.EXTERNAL_API_ERROR),
            (ProviderInvalidResponseError(), ErrorCode.EXTERNAL_API_ERROR),
            (ProviderInvalidRequestError(), ErrorCode.INTERNAL_ERROR),
            (HistoryStorageError(), ErrorCode.INTERNAL_ERROR),
        ],
        ids=lambda value: (
            value if isinstance(value, ErrorCode) else type(value).__name__
        ),
    )
    def test_maps_each_domain_exception_to_its_error_code(self, exc, expected):
        assert error_code_for(exc) == expected

    def test_maps_any_other_exception_to_internal_error(self):
        assert error_code_for(ValueError("boom")) == ErrorCode.INTERNAL_ERROR


# Base classes group the domain exceptions but are never raised, so they need no row.
BASE_EXCEPTIONS = {DomainError, ProviderError}


def all_subclasses(cls: type[object]) -> list[type[object]]:
    """Return every subclass of cls, at any depth."""
    subclasses = []
    for subclass in cls.__subclasses__():
        subclasses.append(subclass)
        subclasses.extend(all_subclasses(subclass))
    return subclasses


class TestErrorCodesCompleteness:
    """Every domain exception has an explicit row in the error table."""

    def test_every_raised_domain_exception_has_an_explicit_error_code(self):
        raised = set(all_subclasses(DomainError)) - BASE_EXCEPTIONS

        missing = {exc.__name__ for exc in raised if exc not in ERROR_CODES}

        assert missing == set()


class TestErrorMessageFor:
    """Message for the user of each exception."""

    def test_location_not_found_echoes_the_location_and_suggests_how_to_find_it(self):
        message = error_message_for(LocationNotFoundError("Londres"))

        assert message == (
            "Location not found: Londres. "
            "Try its English name or add a country code (e.g., ES)."
        )

    @pytest.mark.parametrize(
        ("exc", "expected"),
        [
            (
                ProviderRateLimitError("429 from https://api.example/v1"),
                "Too many requests to the weather provider. Please retry later.",
            ),
            (
                ProviderUnavailableError("timeout after 10s on 10.0.0.5"),
                "The weather provider is not available. Please retry later.",
            ),
            (
                ProviderInvalidResponseError('body: {"secret": 1}'),
                "The weather provider is not available. Please retry later.",
            ),
            (
                ProviderInvalidRequestError("400 for ?name=x&apikey=k"),
                "An unexpected error occurred.",
            ),
            (
                HistoryStorageError(
                    "sqlite3.OperationalError: /var/lib/wad/history.db"
                ),
                "An unexpected error occurred.",
            ),
            (
                ValueError("/home/app/settings.py line 3"),
                "An unexpected error occurred.",
            ),
        ],
        ids=[
            "rate_limit",
            "unavailable",
            "invalid_response",
            "invalid_request",
            "history_storage",
            "other",
        ],
    )
    def test_uses_a_generic_message_without_the_exception_details(self, exc, expected):
        assert error_message_for(exc) == expected


class TestLogDomainError:
    """How a domain error is logged, whichever interface it reached."""

    LOGGER = logging.getLogger("tests.interface")

    def test_names_the_action_and_logs_with_the_logger_of_the_interface(self, caplog):
        log_domain_error(self.LOGGER, LocationNotFoundError("Atlantis"), "Request")

        [record] = caplog.records
        assert record.name == "tests.interface"
        assert record.getMessage() == (
            "Request failed with LocationNotFoundError: Location not found: Atlantis"
        )

    def test_logs_an_error_the_user_can_understand_as_a_warning(self, caplog):
        log_domain_error(self.LOGGER, LocationNotFoundError("Atlantis"), "Command")

        assert [r.levelno for r in caplog.records] == [logging.WARNING]
        assert caplog.records[0].exc_info is None

    def test_logs_an_internal_error_with_its_traceback(self, caplog):
        exc = ProviderInvalidRequestError()

        log_domain_error(self.LOGGER, exc, "Command")

        assert [r.levelno for r in caplog.records] == [logging.ERROR]
        assert caplog.records[0].exc_info[1] is exc

    def test_logs_a_storage_error_as_its_root_cause_and_its_traceback_at_debug(
        self, caplog
    ):
        caplog.set_level(logging.DEBUG)
        exc = HistoryStorageError("Could not read the history")
        exc.__cause__ = sqlite3.OperationalError("database is locked")

        log_domain_error(self.LOGGER, exc, "Command")

        error, debug = caplog.records
        assert error.levelno == logging.ERROR
        assert error.getMessage() == (
            "Command failed with HistoryStorageError: "
            "OperationalError: database is locked"
        )
        assert error.exc_info is None
        assert debug.levelno == logging.DEBUG
        assert debug.exc_info[1] is exc
