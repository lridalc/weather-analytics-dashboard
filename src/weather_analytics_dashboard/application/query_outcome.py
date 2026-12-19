"""What a weather query returns to the interfaces."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class QueryOutcome[T]:
    """The result of a weather query and whether it was saved to the history.

    Saving can fail after the query has succeeded: the result is still returned,
    with saved set to False, so each interface can tell the user why the query
    will be missing from the history.

    Attributes:
        result: What the provider returned, such as WeatherData.
        saved: Whether the query was saved to the history.
    """

    result: T
    saved: bool
