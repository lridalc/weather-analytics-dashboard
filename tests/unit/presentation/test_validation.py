"""Unit tests for the input rules shared by every interface."""

import pytest

from weather_analytics_dashboard.presentation.validation import normalize_location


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
