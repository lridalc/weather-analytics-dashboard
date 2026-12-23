"""Unit tests for the history rules shared by the interfaces."""

from datetime import UTC, date, datetime, timedelta

import pytest

from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    HistoryEntry,
    ResolvedLocation,
    WeatherData,
)
from weather_analytics_dashboard.presentation.history import (
    QUERY_TYPE_CURRENT,
    QUERY_TYPE_FORECAST,
    PlaceHistory,
    group_by_place,
    summarize,
)

LONDON = ResolvedLocation(name="London", region="England", country_code="GB")
LONDON_ONTARIO = ResolvedLocation(name="London", region="Ontario", country_code="CA")
NOWHERE = ResolvedLocation(name="Nowhere", region=None, country_code=None)


def queried_at(minute: int) -> datetime:
    """Return the moment `minute` minutes after 09:00 of 2026-12-19."""
    return datetime(2026, 12, 19, 9, tzinfo=UTC) + timedelta(minutes=minute)


def make_current(place: ResolvedLocation, minute: int) -> HistoryEntry:
    """Build a current weather query of `place`."""
    return HistoryEntry(
        queried_at=queried_at(minute),
        result=WeatherData(
            location="london",
            resolved_location=place,
            temperature=6.0,
            timestamp=queried_at(minute),
        ),
    )


def make_forecast(place: ResolvedLocation, minute: int) -> HistoryEntry:
    """Build a forecast query of `place`."""
    return HistoryEntry(
        queried_at=queried_at(minute),
        result=ForecastData(
            location="london",
            resolved_location=place,
            daily_forecasts=(
                DailyForecast(
                    date=date(2026, 12, 19),
                    min_temperature=3.0,
                    max_temperature=8.0,
                    avg_temperature=5.5,
                ),
            ),
        ),
    )


class TestGroupByPlace:
    """Entries are grouped by the whole place found, in order of appearance."""

    def test_groups_the_entries_of_each_place_found_together(self):
        in_london = make_current(LONDON, minute=5)
        in_ontario = make_forecast(LONDON_ONTARIO, minute=4)
        in_london_too = make_forecast(LONDON, minute=3)

        places = group_by_place([in_london, in_ontario, in_london_too])

        assert places == (
            PlaceHistory(LONDON, (in_london, in_london_too)),
            PlaceHistory(LONDON_ONTARIO, (in_ontario,)),
        )

    def test_puts_first_the_place_asked_about_most_recently(self):
        ontario = make_current(LONDON_ONTARIO, minute=9)
        london = make_current(LONDON, minute=2)

        places = group_by_place([ontario, london])

        assert [place.resolved_location for place in places] == [
            LONDON_ONTARIO,
            LONDON,
        ]

    def test_keeps_the_order_of_the_entries_inside_each_place(self):
        newest = make_current(LONDON, minute=9)
        middle = make_forecast(LONDON, minute=5)
        oldest = make_current(LONDON, minute=1)

        (place,) = group_by_place([newest, middle, oldest])

        assert place.entries == (newest, middle, oldest)

    def test_keeps_apart_places_with_the_same_name_and_another_region(self):
        in_england = make_current(LONDON, minute=2)
        in_ontario = make_current(LONDON_ONTARIO, minute=1)

        places = group_by_place([in_england, in_ontario])

        assert places == (
            PlaceHistory(LONDON, (in_england,)),
            PlaceHistory(LONDON_ONTARIO, (in_ontario,)),
        )

    def test_groups_a_place_without_region_and_country(self):
        first = make_current(NOWHERE, minute=2)
        second = make_forecast(NOWHERE, minute=1)

        assert group_by_place([first, second]) == (
            PlaceHistory(NOWHERE, (first, second)),
        )

    def test_returns_an_empty_tuple_for_no_entries(self):
        assert group_by_place([]) == ()


class TestSummarize:
    """Type and one-line summary of a saved query."""

    def test_current_weather_gives_its_temperature_and_time(self):
        entry = make_current(LONDON, minute=5)

        assert summarize(entry.result) == (
            QUERY_TYPE_CURRENT,
            "6.0 °C at 2026-12-19 09:05 UTC",
        )

    @pytest.mark.parametrize(
        ("days", "expected"),
        [
            (0, "0 days"),
            (1, "1 day, 2026-12-19"),
            (3, "3 days, 2026-12-19 to 2026-12-21"),
        ],
    )
    def test_forecast_gives_its_number_of_days_and_dates(self, days, expected):
        forecast = ForecastData(
            location="london",
            resolved_location=LONDON,
            daily_forecasts=tuple(
                DailyForecast(
                    date=date(2026, 12, 19) + timedelta(days=offset),
                    min_temperature=3.0,
                    max_temperature=8.0,
                    avg_temperature=5.5,
                )
                for offset in range(days)
            ),
        )

        assert summarize(forecast) == (QUERY_TYPE_FORECAST, expected)
