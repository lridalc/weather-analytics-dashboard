"""Unit tests for the input rules shared by every interface."""

import pytest

from weather_analytics_dashboard.presentation.validation import (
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
        with pytest.raises(ValueError, match="control characters"):
            normalize_location(location)

    def test_accepts_format_characters_used_in_real_names(self):
        # The zero-width non-joiner is part of the correct spelling of many
        # Persian names, so only control characters are rejected.
        location = "Mazandaran‌"

        assert normalize_location(f" {location} ") == location


class TestNormalizeDays:
    """Rules for the number of forecast days."""

    # int() accepts all of these, so each one would slip through as a valid number.
    @pytest.mark.parametrize(
        "days",
        [" 5 ", "1_6", "+5", "٥"],
        ids=["surrounding_spaces", "underscore", "plus_sign", "arabic_indic_digit"],
    )
    def test_rejects_anything_but_ascii_digits(self, days):
        with pytest.raises(ValueError, match="must be an integer"):
            normalize_days(days)
