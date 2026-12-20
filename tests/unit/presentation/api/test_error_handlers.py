"""Unit tests for the HTTP status table of the API error handlers."""

from weather_analytics_dashboard.presentation.api.error_handlers import _HTTP_STATUSES
from weather_analytics_dashboard.presentation.errors import ERROR_CODES, ErrorCode


class TestHttpStatusesCompleteness:
    """Every exception with a specific error code has an explicit HTTP status."""

    def test_every_non_internal_exception_has_an_explicit_http_status(self):
        # A missing row is not an error: the handler silently answers 500.
        mapped = {
            exc for exc, code in ERROR_CODES.items() if code != ErrorCode.INTERNAL_ERROR
        }

        missing = {exc.__name__ for exc in mapped if exc not in _HTTP_STATUSES}

        assert missing == set()
