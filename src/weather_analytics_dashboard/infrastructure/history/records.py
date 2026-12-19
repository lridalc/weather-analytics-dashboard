"""The SQLite table of the history, described with SQLAlchemy.

These records are a storage detail: the repository turns them into domain
entries and never hands them out.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class UtcDateTime(TypeDecorator[datetime]):
    """A timezone-aware datetime, stored in UTC.

    SQLite keeps no time zone: a datetime would come back naive, and a naive
    datetime never equals an aware one.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        """Store the datetime in UTC, without its time zone."""
        if value is None:
            return None
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        """Give the stored datetime back its UTC time zone."""
        if value is None:
            return None
        return value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    """Base of the history tables."""


class HistoryRecord(Base):
    """One history entry, with the columns a query searches, groups or sorts by.

    The result is kept whole as JSON: only the repository reads it.
    """

    __tablename__ = "history_entries"

    # Grows with every entry saved: breaks ties between equal queried_at.
    id: Mapped[int] = mapped_column(primary_key=True)
    queried_at: Mapped[datetime] = mapped_column(UtcDateTime)
    location_folded: Mapped[str]
    resolved_name: Mapped[str]
    resolved_name_folded: Mapped[str]
    resolved_region: Mapped[str | None]
    resolved_country_code: Mapped[str | None]
    result_type: Mapped[str]
    result: Mapped[dict[str, Any]] = mapped_column(JSON)
