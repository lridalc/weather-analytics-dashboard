"""History grouping shared by every interface (API, CLI and web dashboard).

The history comes as one list with the queries of every place a text leads to.
Grouping it here makes the three interfaces show it the same way.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from weather_analytics_dashboard.domain import HistoryEntry, ResolvedLocation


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
