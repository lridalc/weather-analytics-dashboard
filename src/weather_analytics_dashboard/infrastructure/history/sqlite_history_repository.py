"""History repository on a SQLite file, through SQLAlchemy and aiosqlite."""

import asyncio
import logging
from pathlib import Path

from sqlalchemy import Delete, and_, delete, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from weather_analytics_dashboard.domain import (
    HistoryEntry,
    HistoryStorageError,
    ResolvedLocation,
)

from .records import Base, HistoryRecord
from .serialization import result_from_json, result_to_json

logger = logging.getLogger(__name__)


class SqliteHistoryRepository:
    """Keeps the history in a SQLite file, following HistoryRepositoryPort.

    The database is created the first time the repository is used, not at start
    up: a history that cannot be stored never stops the application.
    """

    def __init__(self, engine: AsyncEngine, max_entries_per_place: int) -> None:
        """Initialize the repository.

        Args:
            engine: Engine on the SQLite file; whoever created it disposes of it.
            max_entries_per_place: Entries kept per place found.
        """
        self._engine = engine
        self._max_entries_per_place = max_entries_per_place
        self._sessions = async_sessionmaker(engine)
        self._schema_ready = False
        # Without it, two calls on a fresh file would both create the table and
        # the second one would fail.
        self._schema_lock = asyncio.Lock()

    async def save(self, entry: HistoryEntry) -> None:
        """Save one query and drop the oldest of its place beyond the limit.

        Args:
            entry: The query to keep.

        Raises:
            HistoryStorageError: If the history cannot be written.
        """
        result_type, data = result_to_json(entry.result)
        place = entry.result.resolved_location
        record = HistoryRecord(
            queried_at=entry.queried_at,
            location_folded=entry.result.location.casefold(),
            resolved_name=place.name,
            resolved_name_folded=place.name.casefold(),
            resolved_region=place.region,
            resolved_country_code=place.country_code,
            result_type=result_type,
            result=data,
        )
        try:
            await self._ensure_schema()
            async with self._sessions() as session, session.begin():
                session.add(record)
                await session.flush()
                await session.execute(self._drop_beyond_limit(place))
        except (SQLAlchemyError, OSError) as err:
            raise HistoryStorageError("Could not save the history entry") from err

    async def get_last(
        self, location: str, country_code: str | None = None
    ) -> tuple[HistoryEntry, ...]:
        """Return every entry of the places a text leads to.

        Args:
            location: Text to match, ignoring case as str.casefold() does, with
                the location as requested or the name of the place found.
            country_code: Upper-case ISO-3166-1 alpha-2 code, to keep only the
                places of that country, or None for all of them.

        Returns:
            The entries, most recent first by queried_at; of two with the same
            queried_at, the one saved last comes first.

        Raises:
            HistoryStorageError: If the history cannot be read.
        """
        text = location.casefold()
        places = select(
            HistoryRecord.resolved_name,
            HistoryRecord.resolved_region,
            HistoryRecord.resolved_country_code,
        ).where(
            or_(
                HistoryRecord.location_folded == text,
                HistoryRecord.resolved_name_folded == text,
            )
        )
        if country_code is not None:
            places = places.where(HistoryRecord.resolved_country_code == country_code)
        place = places.distinct().subquery()
        # IS, not =: in SQL, NULL = NULL is not true, and a place may lack its
        # region or its country.
        query = (
            select(HistoryRecord)
            .join(
                place,
                and_(
                    HistoryRecord.resolved_name == place.c.resolved_name,
                    HistoryRecord.resolved_region.is_not_distinct_from(
                        place.c.resolved_region
                    ),
                    HistoryRecord.resolved_country_code.is_not_distinct_from(
                        place.c.resolved_country_code
                    ),
                ),
            )
            .order_by(HistoryRecord.queried_at.desc(), HistoryRecord.id.desc())
        )
        try:
            await self._ensure_schema()
            async with self._sessions() as session:
                records = (await session.scalars(query)).all()
            return tuple(
                HistoryEntry(
                    queried_at=record.queried_at,
                    result=result_from_json(record.result_type, record.result),
                )
                for record in records
            )
        # ValueError, KeyError and TypeError: a stored result this version cannot
        # read back, written by another version or by hand.
        except (SQLAlchemyError, OSError, ValueError, KeyError, TypeError) as err:
            raise HistoryStorageError("Could not read the history") from err

    def _drop_beyond_limit(self, place: ResolvedLocation) -> Delete:
        """Build the deletion of the entries of a place beyond the limit."""
        # Sorted as get_last returns them, so what is dropped is what it would
        # list last: the oldest by queried_at and, on a tie, the one saved first.
        beyond_limit = (
            select(HistoryRecord.id)
            .where(
                HistoryRecord.resolved_name == place.name,
                HistoryRecord.resolved_region.is_not_distinct_from(place.region),
                HistoryRecord.resolved_country_code.is_not_distinct_from(
                    place.country_code
                ),
            )
            .order_by(HistoryRecord.queried_at.desc(), HistoryRecord.id.desc())
            .offset(self._max_entries_per_place)
        )
        return delete(HistoryRecord).where(HistoryRecord.id.in_(beyond_limit))

    async def _ensure_schema(self) -> None:
        """Create the folder, the file and the table, once per repository."""
        if self._schema_ready:
            return
        async with self._schema_lock:
            # Checked again: another call may have finished while this one waited.
            if self._schema_ready:
                return
            path = Path(self._engine.url.database or "")
            is_new = not path.exists()
            path.parent.mkdir(parents=True, exist_ok=True)
            async with self._engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            if is_new:
                logger.info("Created the history database at %s", path)
            self._schema_ready = True
