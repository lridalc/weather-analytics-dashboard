"""Unit tests for the error mapping shared by every interface."""

import pytest

from weather_analytics_dashboard.domain import (
    DomainError,
    HistoryStorageError,
    LocationNotFoundError,
    WeatherProviderError,
    WeatherProviderInvalidRequestError,
    WeatherProviderInvalidResponseError,
    WeatherProviderRateLimitError,
    WeatherProviderUnavailableError,
)
from weather_analytics_dashboard.presentation.errors import (
    ERROR_CODES,
    ErrorCode,
    error_code_for,
    error_message_for,
)


class TestErrorCodeFor:
    """Error code of each exception."""

    @pytest.mark.parametrize(
        ("exc", "expected"),
        [
            (LocationNotFoundError("Atlantis"), ErrorCode.LOCATION_NOT_FOUND),
            (WeatherProviderRateLimitError(), ErrorCode.RATE_LIMITED),
            (WeatherProviderUnavailableError(), ErrorCode.EXTERNAL_API_ERROR),
            (WeatherProviderInvalidResponseError(), ErrorCode.EXTERNAL_API_ERROR),
            (WeatherProviderInvalidRequestError(), ErrorCode.INTERNAL_ERROR),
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
BASE_EXCEPTIONS = {DomainError, WeatherProviderError}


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
                WeatherProviderRateLimitError("429 from https://api.example/v1"),
                "Too many requests to the weather provider. Please retry later.",
            ),
            (
                WeatherProviderUnavailableError("timeout after 10s on 10.0.0.5"),
                "The weather provider is not available. Please retry later.",
            ),
            (
                WeatherProviderInvalidResponseError('body: {"secret": 1}'),
                "The weather provider is not available. Please retry later.",
            ),
            (
                WeatherProviderInvalidRequestError("400 for ?name=x&apikey=k"),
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
