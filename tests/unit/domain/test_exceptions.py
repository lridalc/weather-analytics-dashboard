"""Unit tests for the domain exceptions."""

import itertools
import sqlite3

from weather_analytics_dashboard.domain import HistoryStorageError


def _chain(*errors: BaseException) -> BaseException:
    """Chain the errors as 'raise ... from ...' does: each one caused by the next."""
    for error, cause in itertools.pairwise(errors):
        error.__cause__ = cause
    return errors[0]


class TestHistoryStorageErrorRootCause:
    """The error at the bottom of the chain, which says what to fix."""

    def test_is_the_last_error_of_the_chain(self):
        driver_error = sqlite3.OperationalError("database is locked")
        exc = _chain(
            HistoryStorageError("Could not read the history"),
            RuntimeError("SQLAlchemy wrapper"),
            driver_error,
        )

        assert isinstance(exc, HistoryStorageError)
        assert exc.root_cause is driver_error

    def test_is_the_error_itself_when_nothing_caused_it(self):
        exc = HistoryStorageError("Could not read the history")

        assert exc.root_cause is exc
