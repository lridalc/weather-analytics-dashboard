"""Text formatting shared by the CLI and the web dashboard."""

from weather_analytics_dashboard.domain import ResolvedLocation


def format_place(place: ResolvedLocation) -> str:
    """Return "name, region, country code", leaving out the parts not known."""
    parts = (place.name, place.region, place.country_code)
    return ", ".join(part for part in parts if part)
