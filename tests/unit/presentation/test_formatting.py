"""Tests for the formatting shared by the CLI and the web dashboard."""

import pytest

from weather_analytics_dashboard.domain import ResolvedLocation
from weather_analytics_dashboard.presentation.formatting import format_place


@pytest.mark.parametrize(
    ("place", "expected"),
    [
        (ResolvedLocation("London", "England", "GB"), "London, England, GB"),
        (ResolvedLocation("London", None, "GB"), "London, GB"),
        (ResolvedLocation("London", "England", None), "London, England"),
        (ResolvedLocation("London", None, None), "London"),
    ],
    ids=["complete", "no region", "no country", "name only"],
)
def test_format_place_joins_the_known_parts(place, expected):
    assert format_place(place) == expected
