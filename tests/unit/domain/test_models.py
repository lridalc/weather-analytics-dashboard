"""Unit tests for the domain models."""

from dataclasses import FrozenInstanceError
from datetime import UTC, date, datetime

import pytest

from weather_analytics_dashboard.domain import (
    DailyForecast,
    ForecastData,
    HistoryEntry,
    ResolvedLocation,
    WeatherData,
)

PLACE = ResolvedLocation(name="London", region="England", country_code="GB")
DAY = DailyForecast(
    date=date(2026, 12, 14),
    min_temperature=3.0,
    max_temperature=9.0,
    avg_temperature=6.0,
)
WEATHER = WeatherData(
    location="Lond",
    resolved_location=PLACE,
    temperature=7.5,
    timestamp=datetime(2026, 12, 14, 12, tzinfo=UTC),
)
FORECAST = ForecastData(
    location="Lond", resolved_location=PLACE, daily_forecasts=(DAY,)
)
ENTRY = HistoryEntry(queried_at=datetime(2026, 12, 18, 9, tzinfo=UTC), result=WEATHER)


class TestImmutability:
    """Models can be shared (by a cache, by several requests) without copies."""

    @pytest.mark.parametrize(
        ("model", "attribute"),
        [
            (PLACE, "name"),
            (DAY, "min_temperature"),
            (WEATHER, "temperature"),
            (FORECAST, "location"),
            (ENTRY, "queried_at"),
        ],
        ids=[
            "ResolvedLocation",
            "DailyForecast",
            "WeatherData",
            "ForecastData",
            "HistoryEntry",
        ],
    )
    def test_attributes_cannot_be_reassigned(self, model, attribute):
        with pytest.raises(FrozenInstanceError):
            setattr(model, attribute, "changed")

    @pytest.mark.parametrize(
        "model",
        [PLACE, DAY, WEATHER, FORECAST, ENTRY],
        ids=[
            "ResolvedLocation",
            "DailyForecast",
            "WeatherData",
            "ForecastData",
            "HistoryEntry",
        ],
    )
    def test_attributes_cannot_be_added(self, model):
        with pytest.raises((AttributeError, TypeError)):
            object.__setattr__(model, "misspelled", "value")
