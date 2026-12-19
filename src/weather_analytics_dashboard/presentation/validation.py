"""Input rules shared by every interface (API, CLI and web dashboard).

Each function returns the normalized value or raises InvalidInputError with a
message for the user. It knows nothing about Pydantic or click: each interface turns
the error into its own kind of rejection.
"""

import re
import unicodedata

from weather_analytics_dashboard.config.constants import (
    MAX_FORECAST_DAYS,
    MAX_LOCATION_LENGTH,
    MIN_FORECAST_DAYS,
)


class InvalidInputError(ValueError):
    """Raised when user input breaks one of the shared rules."""


def normalize_location(location: str) -> str:
    """Return the location without surrounding spaces.

    Control characters are rejected: no place name has them, and a newline or an
    escape sequence would reach the logs and the terminal as they are.

    Raises:
        InvalidInputError: If it is blank or longer than MAX_LOCATION_LENGTH once
            stripped, or if it contains control characters.
    """
    stripped = location.strip()
    if not 1 <= len(stripped) <= MAX_LOCATION_LENGTH:
        raise InvalidInputError(
            f"must have 1 to {MAX_LOCATION_LENGTH} characters, "
            "not counting surrounding spaces"
        )
    if any(unicodedata.category(char) == "Cc" for char in stripped):
        raise InvalidInputError("must not contain control characters")
    return stripped


def normalize_country_code(country_code: str) -> str:
    """Accept a two-letter code in any case and return it upper case.

    ISO-3166-1 codes are upper case, so every interface hands them on that way.
    Surrounding spaces are ignored, as in the location.

    Raises:
        InvalidInputError: If it is not exactly two letters once stripped.
    """
    stripped = country_code.strip()
    if not re.fullmatch(r"[A-Za-z]{2}", stripped):
        raise InvalidInputError("must be a two-letter ISO-3166-1 code (e.g., ES)")
    return stripped.upper()


def normalize_days(days: str) -> int:
    """Return the number of forecast days as an integer.

    Surrounding spaces are ignored, as in the location. Only ASCII digits are
    accepted: int() alone would also take underscores ("1_6"), a sign and other
    scripts' digits. No more digits than MAX_FORECAST_DAYS has are read, so int()
    never sees a number long enough to refuse with its own message.

    Raises:
        InvalidInputError: If it is not a whole number from MIN_FORECAST_DAYS to
            MAX_FORECAST_DAYS once stripped.
    """
    message = f"must be an integer from {MIN_FORECAST_DAYS} to {MAX_FORECAST_DAYS}"
    stripped = days.strip()
    max_digits = len(str(MAX_FORECAST_DAYS))
    if not re.fullmatch(rf"[0-9]{{1,{max_digits}}}", stripped):
        raise InvalidInputError(message)
    number = int(stripped)
    if not MIN_FORECAST_DAYS <= number <= MAX_FORECAST_DAYS:
        raise InvalidInputError(message)
    return number
