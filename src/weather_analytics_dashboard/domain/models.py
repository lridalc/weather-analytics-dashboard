"""Domain models for weather data."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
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


@dataclass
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
