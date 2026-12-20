"""Pytest configuration and shared fixtures."""

import logging
from collections.abc import Callable
from typing import cast

import pytest
from click import Command
from click.testing import CliRunner
from fastapi.testclient import TestClient

from weather_analytics_dashboard.bootstrap import bootstrap
from weather_analytics_dashboard.config import Settings, get_settings
from weather_analytics_dashboard.config.constants import MAX_HISTORY_ENTRIES_PER_PLACE
from weather_analytics_dashboard.domain import (
    HistoryEntry,
    HistoryRepositoryPort,
    HistoryStorageError,
)
from weather_analytics_dashboard.presentation.api.app import create_app
from weather_analytics_dashboard.presentation.cli.main import cli


class FakeHistoryRepository:
    """Fake of HistoryRepositoryPort that keeps the entries in a list.

    The port has state (what is saved is read back), so tests use this fake and
    not a mock. The contract tests check that it behaves like the real ones.
    """

    def __init__(self, max_entries_per_place: int) -> None:
        """Initialize an empty history.

        Args:
            max_entries_per_place: Entries kept per place found.
        """
        self._max_entries_per_place = max_entries_per_place
        self._entries: list[HistoryEntry] = []

    async def save(self, entry: HistoryEntry) -> None:
        self._entries.append(entry)
        # Saved last first, as in get_last, so a tie keeps the one saved last.
        same_place = sorted(
            (
                e
                for e in reversed(self._entries)
                if e.result.resolved_location == entry.result.resolved_location
            ),
            key=lambda e: e.queried_at,
            reverse=True,
        )
        for dropped in same_place[self._max_entries_per_place :]:
            self._entries.remove(dropped)

    async def get_last(
        self, location: str, country_code: str | None = None
    ) -> tuple[HistoryEntry, ...]:
        text = location.casefold()
        places = {
            entry.result.resolved_location
            for entry in self._entries
            if text
            in (
                entry.result.location.casefold(),
                entry.result.resolved_location.name.casefold(),
            )
        }
        if country_code is not None:
            places = {place for place in places if place.country_code == country_code}
        # Saved last first, so that sorted(), which is stable, keeps that order
        # among entries with the same queried_at.
        found = [
            e for e in reversed(self._entries) if e.result.resolved_location in places
        ]
        return tuple(sorted(found, key=lambda e: e.queried_at, reverse=True))


class UnavailableHistoryRepository:
    """Fake of HistoryRepositoryPort whose storage cannot be reached.

    Every call raises the error it was given, as a real repository does when its
    file cannot be opened. A fake, not a mock, like FakeHistoryRepository: the
    port has state (ADR-020).
    """

    def __init__(self, error: HistoryStorageError) -> None:
        """Initialize the repository with the error every call raises.

        Args:
            error: What save and get_last raise.
        """
        self._error = error

    async def save(self, entry: HistoryEntry) -> None:
        raise self._error

    async def get_last(
        self, location: str, country_code: str | None = None
    ) -> tuple[HistoryEntry, ...]:
        raise self._error


@pytest.fixture(scope="session")
def app():
    """Create FastAPI app instance once per test session."""
    return create_app(bootstrap)


@pytest.fixture
def client(app):
    """Create test client for each test."""
    return TestClient(app)


@pytest.fixture
def cli_runner():
    """Run CLI commands in-process for integration tests.

    Uses Click's CliRunner for fast execution and coverage tracking.
    Use this for testing CLI behavior and logic.
    """
    runner = CliRunner()

    def _run(args: list[str]):
        return runner.invoke(cast(Command, cli), args, catch_exceptions=False)

    return _run


@pytest.fixture
def cli_subprocess():
    """Run CLI as subprocess for smoke tests.

    Tests the actual installed entrypoint script.
    No coverage tracking, but verifies real-world execution.
    Use this ONLY for smoke tests.
    """
    import subprocess
    from pathlib import Path

    project_root = Path(__file__).parent.parent

    def _run(args: list[str], check: bool = True):
        return subprocess.run(
            ["uv", "run", "weather"] + args,
            capture_output=True,
            text=True,
            cwd=project_root,
            check=check,
        )

    return _run


@pytest.fixture(autouse=True)
def clear_env(request, monkeypatch):
    """Clear all Weather Analytics Dashboard environment variables before each test.

    This fixture runs automatically (autouse=True) to ensure complete test isolation.
    No need to declare it as a test argument.
    """
    env_vars = [
        "WEATHER_API_URL",
        "GEOCODING_API_URL",
        "RATE_LIMIT_RPM",
        "CACHE_TTL_WEATHER_SECONDS",
        "CACHE_TTL_GEOCODING_SECONDS",
        "CACHE_MAX_SIZE_WEATHER",
        "CACHE_MAX_SIZE_GEOCODING",
        "REQUEST_TIMEOUT_SECONDS",
        "RETRY_MAX_ATTEMPTS",
        "RETRY_INITIAL_WAIT_SECONDS",
        "HISTORY_DATABASE_PATH",
        "ENVIRONMENT",
        "LOG_LEVEL",
    ]

    # Clear environment variables
    for var in env_vars:
        monkeypatch.delenv(var, raising=False)

    if not request.node.get_closest_marker("no_test_environment"):
        # Ensure all tests run with ENVIRONMENT=test.
        # This prevents accidental use of dev/prod settings in tests.
        monkeypatch.setenv("ENVIRONMENT", "test")

    # Return control to test with clean environment
    yield


@pytest.fixture(autouse=True)
def run_outside_the_repository(tmp_path, monkeypatch):
    """Run every test in its own temporary directory.

    Settings reads ".env" from the working directory, so a test run from the
    repository root would read the developer's own file and pass or fail depending
    on its contents. Tests that need a .env write it here (see isolated_settings).
    """
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Reset the get_settings() LRU cache before each test.

    This runs automatically to ensure that cached settings don't persist between tests,
    which would cause test isolation issues.
    """
    get_settings.cache_clear()

    yield


@pytest.fixture(autouse=True)
def restore_root_logger():
    """Undo the root logger changes made by get_settings() and setup_logging().

    Both may call logging.basicConfig(force=True), which leaves a plain StreamHandler
    bound to the stream pytest uses to capture this test's output. Once pytest
    closes that stream, any later record reaching the root logger fails with
    "I/O operation on closed file". pytest's own handlers are subclasses, so they
    are left alone.
    """
    root_logger = logging.getLogger()
    level = root_logger.level

    yield

    for handler in root_logger.handlers[:]:
        if type(handler) is logging.StreamHandler:
            root_logger.removeHandler(handler)
    root_logger.setLevel(level)


@pytest.fixture
def isolated_settings():
    """Return the Settings class, for tests that build their own instance.

    The isolation comes from the autouse fixtures: clear_env leaves no variables
    set and run_outside_the_repository runs the test in an empty directory.
    """
    return Settings


@pytest.fixture
def settings(request, isolated_settings):
    """Provide test settings."""
    return isolated_settings(
        rate_limit_rpm=100,
        log_level="DEBUG",
    )


@pytest.fixture
def in_memory_history_repository() -> HistoryRepositoryPort:
    """A fresh in-memory history repository.

    Typed as the port so mypy checks that the fake still fits it.
    """
    return FakeHistoryRepository(MAX_HISTORY_ENTRIES_PER_PLACE)


@pytest.fixture
def unavailable_history_repository() -> Callable[
    [HistoryStorageError], HistoryRepositoryPort
]:
    """Build a history repository whose every call raises the given error.

    Typed as the port so mypy checks that the fake still fits it.
    """
    return UnavailableHistoryRepository
