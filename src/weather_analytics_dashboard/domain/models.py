"""Domain models for weather data."""

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class ResolvedLocation:
    """The place a provider actually found for a requested location.

    The requested text can be ambiguous or partial ("Atlantis", "Lond"), so this
    tells the caller which place the weather data belongs to.

    Attributes:
        name: Name of the place found, as the provider spells it.
        region: First-level administrative area (state, region), if known.
        country_code: ISO-3166-1 alpha-2 country code, if known.
    """

    name: str
    region: str | None
    country_code: str | None


@dataclass(frozen=True, slots=True)
class WeatherData:
    """Current weather data for a specific location.

    This is a domain entity representing weather information at a specific point in
    time.

    Attributes:
        location: Location as requested, unchanged (e.g., "Lond", "Atlantis, Maryland").
        resolved_location: Place the provider actually found for it.
        temperature: Temperature in Celsius.
        timestamp: When the data was collected.
    """

    location: str
    resolved_location: ResolvedLocation
    temperature: float
    timestamp: datetime


@dataclass(frozen=True, slots=True)
class DailyForecast:
    """Forecast temperatures for one day at the forecast's location.

    Attributes:
        date: Day the temperatures belong to, in the location's local time.
        min_temperature: Lowest temperature of the day, in Celsius.
        max_temperature: Highest temperature of the day, in Celsius.
        avg_temperature: Mean temperature of the day, in Celsius.
    """

    date: date
    min_temperature: float
    max_temperature: float
    avg_temperature: float


@dataclass(frozen=True, slots=True)
class ForecastData:
    """Daily weather forecast for a specific location.

    The location is stored once for the whole forecast, so every day belongs to
    the same place.

    Attributes:
        location: Location as requested, unchanged (e.g., "Lond", "Atlantis, Maryland").
        resolved_location: Place the provider actually found for it.
        daily_forecasts: One entry per day, in date order, starting on the
            location's today when the provider answered (a cached answer may still
            start on the day before, shortly after local midnight); it may hold
            fewer days than requested.
    """

    location: str
    resolved_location: ResolvedLocation
    daily_forecasts: tuple[DailyForecast, ...]


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    """One successful query, as kept in the history.

    The result already holds the location as requested and the place found for it,
    so they are not repeated here.

    Attributes:
        queried_at: When the query was made, in UTC. It is not the time of the
            data, which is the provider's.
        result: What the query returned: the current weather or a forecast.
    """

    queried_at: datetime
    result: WeatherData | ForecastData
