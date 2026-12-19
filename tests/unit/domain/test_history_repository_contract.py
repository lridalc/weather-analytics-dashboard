"""Contract tests for HistoryRepositoryPort.

They describe how any history repository must behave and run against every
implementation: the in-memory fake today, SQLite once it exists.
"""

from datetime import UTC, date, datetime, timedelta

import pytest

from weather_analytics_dashboard.config.constants import MAX_HISTORY_ENTRIES_PER_PLACE
from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    HistoryEntry,
    ResolvedLocation,
    WeatherData,
)

LONDON = ResolvedLocation(name="London", region="England", country_code="GB")
LONDON_ONTARIO = ResolvedLocation(name="London", region="Ontario", country_code="CA")
PARIS = ResolvedLocation(name="Paris", region="Ile-de-France", country_code="FR")
ZURICH = ResolvedLocation(name="Zürich", region="Zurich", country_code="CH")
GIESSEN = ResolvedLocation(name="Gießen", region="Hesse", country_code="DE")
# The provider does not always know the region or the country.
ATLANTIS = ResolvedLocation(name="Atlantis", region=None, country_code=None)


def make_entry(location: str, place: ResolvedLocation, minute: int) -> HistoryEntry:
    """Build a weather query made `minute` minutes after 09:00 of 2026-12-18."""
    queried_at = datetime(2026, 12, 18, 9, tzinfo=UTC) + timedelta(minutes=minute)
    return HistoryEntry(
        queried_at=queried_at,
        result=WeatherData(
            location=location,
            resolved_location=place,
            temperature=7.5,
            timestamp=queried_at,
        ),
    )


@pytest.fixture(params=["in_memory"])
def repository(request):
    """The repository under test, once per implementation."""
    return request.getfixturevalue(f"{request.param}_history_repository")


class TestSaveAndRead:
    """What is saved comes back, most recent first."""

    async def test_returns_the_saved_entries_most_recent_first(self, repository):
        older = make_entry("London", LONDON, minute=9)
        newer = make_entry("London", LONDON, minute=10)
        await repository.save(newer)
        await repository.save(older)

        assert await repository.get_last("London") == (newer, older)

    async def test_puts_the_one_saved_last_first_when_the_times_tie(self, repository):
        # Different texts, so the two entries are not equal.
        saved_first = make_entry("London", LONDON, minute=9)
        saved_last = make_entry("Lond", LONDON, minute=9)
        await repository.save(saved_first)
        await repository.save(saved_last)

        assert await repository.get_last("london") == (saved_last, saved_first)

    async def test_returns_nothing_when_the_text_leads_to_no_place(self, repository):
        await repository.save(make_entry("Paris", PARIS, minute=9))

        assert await repository.get_last("London") == ()

    async def test_keeps_forecasts_as_well_as_current_weather(self, repository):
        forecast = HistoryEntry(
            queried_at=datetime(2026, 12, 18, 9, tzinfo=UTC),
            result=ForecastData(
                location="London",
                resolved_location=LONDON,
                daily_forecasts=(
                    DailyForecast(
                        date=date(2026, 12, 18),
                        min_temperature=3.0,
                        max_temperature=9.0,
                        avg_temperature=6.0,
                    ),
                ),
            ),
        )
        await repository.save(forecast)

        assert await repository.get_last("London") == (forecast,)


class TestSearch:
    """The text is matched with what was requested and with the place found."""

    async def test_finds_a_place_by_its_resolved_name_ignoring_case(self, repository):
        entry = make_entry("Lond", LONDON, minute=9)
        await repository.save(entry)

        assert await repository.get_last("lOnDoN") == (entry,)

    @pytest.mark.parametrize(
        ("place", "text"),
        [(ZURICH, "ZÜRICH"), (GIESSEN, "GIESSEN")],
        ids=["non-ascii-letter", "sharp-s-as-ss"],
    )
    async def test_ignores_case_beyond_ascii(self, repository, place, text):
        entry = make_entry(place.name, place, minute=9)
        await repository.save(entry)

        assert await repository.get_last(text) == (entry,)

    async def test_finds_a_place_by_the_text_that_was_requested(self, repository):
        entry = make_entry("Londres", LONDON, minute=9)
        await repository.save(entry)

        assert await repository.get_last("londres") == (entry,)

    async def test_widens_to_the_whole_place(self, repository):
        asked_as_lond = make_entry("Lond", LONDON, minute=9)
        asked_as_london = make_entry("London", LONDON, minute=10)
        await repository.save(asked_as_lond)
        await repository.save(asked_as_london)

        assert await repository.get_last("lond") == (asked_as_london, asked_as_lond)

    async def test_widens_to_a_place_with_no_region_or_country(self, repository):
        asked_as_atlant = make_entry("Atlant", ATLANTIS, minute=9)
        asked_as_atlantis = make_entry("Atlantis", ATLANTIS, minute=10)
        await repository.save(asked_as_atlant)
        await repository.save(asked_as_atlantis)

        assert await repository.get_last("atlant") == (
            asked_as_atlantis,
            asked_as_atlant,
        )

    async def test_leaves_out_the_places_the_text_never_led_to(self, repository):
        # Same name as LONDON, but "lond" never found it: widening goes by place.
        asked_as_lond = make_entry("Lond", LONDON, minute=9)
        await repository.save(asked_as_lond)
        await repository.save(make_entry("London", LONDON_ONTARIO, minute=10))

        assert await repository.get_last("lond") == (asked_as_lond,)

    async def test_shows_both_places_when_the_text_leads_to_two(self, repository):
        in_england = make_entry("London", LONDON, minute=9)
        in_ontario = make_entry("London", LONDON_ONTARIO, minute=10)
        await repository.save(in_england)
        await repository.save(in_ontario)

        assert await repository.get_last("london") == (in_ontario, in_england)

    async def test_keeps_only_the_places_of_the_country_code(self, repository):
        in_england = make_entry("London", LONDON, minute=9)
        in_ontario = make_entry("London", LONDON_ONTARIO, minute=10)
        await repository.save(in_england)
        await repository.save(in_ontario)

        assert await repository.get_last("london", country_code="CA") == (in_ontario,)


class TestRetention:
    """Each place keeps its most recent entries and nothing more."""

    async def test_keeps_the_limit_per_place_and_drops_the_oldest(self, repository):
        entries = [
            make_entry("London", LONDON, minute=minute)
            for minute in range(MAX_HISTORY_ENTRIES_PER_PLACE + 1)
        ]
        for entry in entries:
            await repository.save(entry)

        assert await repository.get_last("london") == tuple(reversed(entries[1:]))

    async def test_drops_an_entry_older_than_the_ones_kept(self, repository):
        kept = [
            make_entry("London", LONDON, minute=minute)
            for minute in range(1, MAX_HISTORY_ENTRIES_PER_PLACE + 1)
        ]
        for entry in kept:
            await repository.save(entry)

        await repository.save(make_entry("London", LONDON, minute=0))

        assert await repository.get_last("london") == tuple(reversed(kept))

    async def test_keeps_the_one_saved_last_when_the_oldest_times_tie(self, repository):
        entries = [
            make_entry("London", LONDON, minute=minute)
            for minute in range(MAX_HISTORY_ENTRIES_PER_PLACE)
        ]
        for entry in entries:
            await repository.save(entry)

        # Same time as the oldest kept, but another text, so they are not equal.
        tied = make_entry("Lond", LONDON, minute=0)
        await repository.save(tied)

        assert await repository.get_last("london") == (
            *reversed(entries[1:]),
            tied,
        )

    async def test_counts_the_limit_per_place(self, repository):
        in_england = [
            make_entry("London", LONDON, minute=minute)
            for minute in range(MAX_HISTORY_ENTRIES_PER_PLACE)
        ]
        in_ontario = make_entry(
            "London", LONDON_ONTARIO, minute=MAX_HISTORY_ENTRIES_PER_PLACE
        )
        for entry in [*in_england, in_ontario]:
            await repository.save(entry)

        assert await repository.get_last("london") == (
            in_ontario,
            *reversed(in_england),
        )

    async def test_keeps_the_limit_for_a_place_with_no_region_or_country(
        self, repository
    ):
        entries = [
            make_entry("Atlantis", ATLANTIS, minute=minute)
            for minute in range(MAX_HISTORY_ENTRIES_PER_PLACE + 1)
        ]
        for entry in entries:
            await repository.save(entry)

        assert await repository.get_last("atlantis") == tuple(reversed(entries[1:]))
