"""Pytest configuration and shared fixtures."""

import logging
from typing import cast

import pytest
from click import Command
from click.testing import CliRunner
from fastapi.testclient import TestClient

from weather_analytics_dashboard.config import Settings, get_settings
from weather_analytics_dashboard.presentation.api.app import create_app
from weather_analytics_dashboard.presentation.cli.main import cli


@pytest.fixture(scope="session")
def app():
    """Create FastAPI app instance once per test session."""
    return create_app()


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
        "CACHE_MAX_SIZE",
        "REQUEST_TIMEOUT_SECONDS",
        "RETRY_MAX_ATTEMPTS",
        "RETRY_INITIAL_WAIT_SECONDS",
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
