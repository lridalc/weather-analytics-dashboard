"""Unit tests for the input rules shared by every interface."""

import pytest

from weather_analytics_dashboard.presentation.validation import (
    InvalidInputError,
    normalize_country_code,
    normalize_days,
    normalize_location,
)


class TestNormalizeLocation:
    """Rules for the location text."""

    @pytest.mark.parametrize(
        "location",
        ["Paris\n2026-11-29 - CRITICAL - forged", "Pa\x00ris", "\x1b[31mParis"],
        ids=["newline", "null", "escape"],
    )
    def test_rejects_control_characters(self, location):
        with pytest.raises(InvalidInputError, match="control characters"):
            normalize_location(location)

    @pytest.mark.parametrize(
        "location",
        ["\u202eLondon", "Lon\u2066don", "Lon\u200bdon", "\ufeffLondon"],
        ids=[
            "right_to_left_override",
            "isolate",
            "zero_width_space",
            "byte_order_mark",
        ],
    )
    def test_rejects_invisible_format_characters(self, location):
        # A bidi override reverses how the rest of the line is shown in the
        # terminal and the logs; the others hide inside a name that looks right.
        with pytest.raises(InvalidInputError, match="invisible"):
            normalize_location(location)

    @pytest.mark.parametrize(
        "location",
        ["Lon\u2028don", "Lon\u2029don"],
        ids=["line_separator", "paragraph_separator"],
    )
    def test_rejects_line_and_paragraph_separators(self, location):
        # Some log viewers and terminals break the line at them, like at "\n".
        with pytest.raises(InvalidInputError, match="line separators"):
            normalize_location(location)

    @pytest.mark.parametrize(
        "location",
        ["Mazandaran\u200c", "Kar\u200dnataka"],
        ids=["zero_width_non_joiner", "zero_width_joiner"],
    )
    def test_accepts_the_joiners_used_in_real_names(self, location):
        # The zero-width non-joiner is part of the correct spelling of many
        # Persian names, and the joiner shapes letters in Indic scripts: they are
        # the only format characters let through.
        assert normalize_location(f" {location} ") == location

    def test_composes_a_name_typed_in_decomposed_form(self):
        # "ü" may arrive as "u" plus a combining diaeresis (pasted text, macOS):
        # composed, it reaches the history and the caches as one spelling.
        assert normalize_location("Zu\u0308rich") == "Z\u00fcrich"


class TestNormalizeCountryCode:
    """Rules for the country code."""

    def test_ignores_surrounding_spaces_like_the_location(self):
        assert normalize_country_code(" es ") == "ES"

    @pytest.mark.parametrize(
        "country_code",
        ["E", "ESP", "E1", "E S"],
        ids=["one_letter", "three_letters", "digit", "inner_space"],
    )
    def test_rejects_anything_but_two_letters(self, country_code):
        with pytest.raises(InvalidInputError, match="two-letter"):
            normalize_country_code(country_code)


class TestNormalizeDays:
    """Rules for the number of forecast days."""

    def test_ignores_surrounding_spaces_like_the_location(self):
        assert normalize_days(" 5 ") == 5

    # int() accepts all of these, so each one would slip through as a valid number.
    @pytest.mark.parametrize(
        "days",
        ["1_6", "+5", "٥"],
        ids=["underscore", "plus_sign", "arabic_indic_digit"],
    )
    def test_rejects_anything_but_ascii_digits(self, days):
        with pytest.raises(InvalidInputError, match="must be an integer"):
            normalize_days(days)

    # int() refuses more than 4300 digits with its own message, which named an
    # internal Python setting in the response.
    @pytest.mark.parametrize(
        "days",
        ["9" * 5000, "0" * 5000 + "5"],
        ids=["too_many_digits", "too_many_leading_zeros"],
    )
    def test_rejects_long_numbers_with_the_shared_message(self, days):
        with pytest.raises(InvalidInputError) as error:
            normalize_days(days)

        assert str(error.value) == "must be an integer from 1 to 16"

    # int() reads "005" without complaint, so the limit is a rule of ours: no more
    # digits than the maximum has (two). The 5000-digit cases above cannot tell
    # a limit of two from a limit of three.
    def test_rejects_more_digits_than_the_maximum_has(self):
        with pytest.raises(InvalidInputError, match="must be an integer"):
            normalize_days("005")

    def test_accepts_leading_zeros_within_the_digit_limit(self):
        assert normalize_days("05") == 5
