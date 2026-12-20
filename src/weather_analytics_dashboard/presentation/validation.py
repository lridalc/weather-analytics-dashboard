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

# Line separator (Zl) and paragraph separator (Zp).
_SEPARATOR_CATEGORIES = frozenset({"Zl", "Zp"})

# Zero-width non-joiner (Persian names) and joiner (Indic scripts): the only format
# characters (Cf) a place name may need.
_JOINERS = frozenset({"\u200c", "\u200d"})


class InvalidInputError(ValueError):
    """Raised when user input breaks one of the shared rules."""


def normalize_location(location: str) -> str:
    """Return the location composed (NFC) and without surrounding spaces.

    Composing gives one spelling to a name typed with combining marks ("u" plus a
    diaeresis for "ü"), so the history and the caches see a single place.

    Control characters, line and paragraph separators and invisible format
    characters are rejected: no place name needs them, and they would reach the logs
    and the terminal as they are, breaking a line, reversing how the rest of it is
    shown (a bidi override) or hiding inside a name that looks right. The two joiners
    are the exception: they are part of the spelling of real names.

    Raises:
        InvalidInputError: If it is blank or longer than MAX_LOCATION_LENGTH once
            composed and stripped, or if it contains any of the rejected characters.
    """
    stripped = unicodedata.normalize("NFC", location).strip()
    if not 1 <= len(stripped) <= MAX_LOCATION_LENGTH:
        raise InvalidInputError(
            f"must have 1 to {MAX_LOCATION_LENGTH} characters, "
            "not counting surrounding spaces"
        )
    categories = {unicodedata.category(char) for char in stripped}
    if "Cc" in categories:
        raise InvalidInputError("must not contain control characters")
    if categories & _SEPARATOR_CATEGORIES:
        raise InvalidInputError("must not contain line separators")
    if any(
        unicodedata.category(char) == "Cf" and char not in _JOINERS for char in stripped
    ):
        raise InvalidInputError("must not contain invisible formatting characters")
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
