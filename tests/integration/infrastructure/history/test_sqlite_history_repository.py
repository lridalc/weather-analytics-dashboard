"""Integration tests for SqliteHistoryRepository, on a file in a temporary folder."""

import asyncio
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

from tests.contracts.history_repository import (
    LONDON,
    RetentionContract,
    SaveAndReadContract,
    SearchContract,
    make_entry,
)
from weather_analytics_dashboard.config.constants import MAX_HISTORY_ENTRIES_PER_PLACE
from weather_analytics_dashboard.domain import HistoryStorageError
from weather_analytics_dashboard.infrastructure.history import SqliteHistoryRepository


def sqlite_url(path: Path) -> URL:
    """The URL of a SQLite file, opened through aiosqlite, built as bootstrap does."""
    return URL.create("sqlite+aiosqlite", database=str(path))


@pytest.fixture
def database_path(tmp_path):
    """A file in a folder that does not exist yet, as on a fresh install."""
    return tmp_path / "data" / "history.db"


@pytest.fixture
async def engine(database_path):
    """An engine on the database file, disposed after the test."""
    engine = create_async_engine(sqlite_url(database_path))
    yield engine
    await engine.dispose()


@pytest.fixture
def repository(engine):
    """A repository on a fresh file."""
    return SqliteHistoryRepository(engine, MAX_HISTORY_ENTRIES_PER_PLACE)


class TestSaveAndRead(SaveAndReadContract):
    pass


class TestSearch(SearchContract):
    pass


class TestRetention(RetentionContract):
    pass


class TestPersistence:
    """The history outlives the repository and the engine that saved it."""

    async def test_reads_on_a_new_engine_what_another_one_saved(
        self, repository, engine, database_path
    ):
        entry = make_entry("London", LONDON, minute=0)
        await repository.save(entry)
        await engine.dispose()

        other_engine = create_async_engine(sqlite_url(database_path))
        try:
            other = SqliteHistoryRepository(other_engine, MAX_HISTORY_ENTRIES_PER_PLACE)
            assert await other.get_last("London") == (entry,)
        finally:
            await other_engine.dispose()


class TestFirstUse:
    """The repository creates its database the first time it is used."""

    async def test_creates_the_file_and_its_folder_and_logs_it(
        self, repository, database_path, caplog
    ):
        caplog.set_level(logging.INFO)

        await repository.get_last("London")

        assert database_path.is_file()
        assert [r.getMessage() for r in caplog.records] == [
            f"Created the history database at {database_path}"
        ]

    async def test_logs_nothing_when_the_file_already_exists(
        self, repository, engine, caplog
    ):
        await repository.get_last("London")
        caplog.set_level(logging.INFO)

        other = SqliteHistoryRepository(engine, MAX_HISTORY_ENTRIES_PER_PLACE)
        await other.get_last("London")

        assert caplog.records == []

    async def test_creates_the_table_once_when_the_first_calls_overlap(
        self, repository
    ):
        # Two requests that reach a fresh install at the same time.
        entry = make_entry("London", LONDON, minute=0)

        await asyncio.gather(repository.get_last("London"), repository.save(entry))

        assert await repository.get_last("London") == (entry,)


class TestStorageErrors:
    """A database that cannot be opened becomes a domain error, with its cause."""

    async def test_save_raises_history_storage_error(self, repository, database_path):
        # SQLite cannot open a folder as its database file.
        database_path.mkdir(parents=True)

        with pytest.raises(HistoryStorageError) as exc_info:
            await repository.save(make_entry("London", LONDON, minute=0))

        assert isinstance(exc_info.value.__cause__, SQLAlchemyError)

    async def test_get_last_raises_history_storage_error(
        self, repository, database_path
    ):
        database_path.mkdir(parents=True)

        with pytest.raises(HistoryStorageError) as exc_info:
            await repository.get_last("London")

        assert isinstance(exc_info.value.__cause__, SQLAlchemyError)

    @pytest.mark.parametrize(
        "corruption",
        [
            "UPDATE history_entries SET result_type = 'hourly'",
            "UPDATE history_entries SET result = '{}'",
        ],
        ids=["unknown_result_type", "result_without_its_fields"],
    )
    async def test_get_last_raises_history_storage_error_on_an_unreadable_entry(
        self, repository, database_path, corruption
    ):
        await repository.save(make_entry("London", LONDON, minute=0))
        # Written behind the repository's back, as another tool or version could.
        with closing(sqlite3.connect(database_path)) as database, database:
            database.execute(corruption)

        with pytest.raises(HistoryStorageError):
            await repository.get_last("London")
