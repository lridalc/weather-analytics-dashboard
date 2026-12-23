"""History rules shared by the interfaces (API, CLI and web dashboard).

The history comes as one list with the queries of every place a text leads to.
Grouping it here makes the three interfaces show it the same way. The CLI and the
web dashboard also share the one-line summary of each query.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from weather_analytics_dashboard.domain import (
    ForecastData,
    HistoryEntry,
    ResolvedLocation,
    WeatherData,
)

QUERY_TYPE_CURRENT = "current"
QUERY_TYPE_FORECAST = "forecast"


@dataclass(frozen=True, slots=True)
class PlaceHistory:
    """The queries made about one place found.

    Attributes:
        resolved_location: The place the queries belong to.
        entries: Its queries, in the order they were given.
    """

    resolved_location: ResolvedLocation
    entries: tuple[HistoryEntry, ...]


def group_by_place(entries: Sequence[HistoryEntry]) -> tuple[PlaceHistory, ...]:
    """Group history entries by the whole place found: name, region and country.

    Nothing is sorted: places come in the order of their first entry and each keeps
    its entries as given. With the entries most recent first, as the history use
    case returns them, the place asked about most recently comes first.

    Args:
        entries: History entries, as returned by the history use case.

    Returns:
        One PlaceHistory per place found. Empty if there are no entries.
    """
    grouped: dict[ResolvedLocation, list[HistoryEntry]] = {}
    for entry in entries:
        grouped.setdefault(entry.result.resolved_location, []).append(entry)
    return tuple(
        PlaceHistory(place, tuple(place_entries))
        for place, place_entries in grouped.items()
    )


def summarize(result: WeatherData | ForecastData) -> tuple[str, str]:
    """Return the type of a saved query and its one-line summary."""
    if isinstance(result, WeatherData):
        return (
            QUERY_TYPE_CURRENT,
            f"{result.temperature} °C at {result.timestamp:%Y-%m-%d %H:%M} UTC",
        )
    days = result.daily_forecasts
    if not days:
        # The provider never returns one, but a saved result may come from another
        # version or be written by hand.
        return QUERY_TYPE_FORECAST, "0 days"
    first, last = days[0].date, days[-1].date
    if len(days) == 1:
        return QUERY_TYPE_FORECAST, f"1 day, {first}"
    return QUERY_TYPE_FORECAST, f"{len(days)} days, {first} to {last}"
