"""Unit tests for application settings configuration."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from weather_analytics_dashboard.config import Settings
from weather_analytics_dashboard.config.constants import (
    DEFAULT_CACHE_MAX_SIZE_GEOCODING,
    DEFAULT_CACHE_MAX_SIZE_WEATHER,
    DEFAULT_CACHE_TTL_GEOCODING_SECONDS,
    DEFAULT_CACHE_TTL_WEATHER_SECONDS,
    DEFAULT_ENVIRONMENT,
    DEFAULT_HISTORY_DATABASE_PATH,
    DEFAULT_LOG_LEVEL,
    DEFAULT_RATE_LIMIT_RPM,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
    DEFAULT_RETRY_INITIAL_WAIT_SECONDS,
    DEFAULT_RETRY_MAX_ATTEMPTS,
    MAX_RETRY_ATTEMPTS,
    MAX_RETRY_WAIT_SECONDS,
)


class TestOverrides:
    """Values from environment variables and keyword arguments."""

    def test_all_settings_can_be_overridden(self, monkeypatch):
        """All settings should be configurable via environment variables."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "30")
        monkeypatch.setenv("CACHE_TTL_WEATHER_SECONDS", "60")
        monkeypatch.setenv("CACHE_TTL_GEOCODING_SECONDS", "86400")
        monkeypatch.setenv("CACHE_MAX_SIZE_WEATHER", "50")
        monkeypatch.setenv("CACHE_MAX_SIZE_GEOCODING", "25")
        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "15")
        monkeypatch.setenv("RETRY_MAX_ATTEMPTS", "5")
        monkeypatch.setenv("RETRY_INITIAL_WAIT_SECONDS", "2")
        monkeypatch.setenv("ENVIRONMENT", "prod")
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")
        monkeypatch.setenv("HISTORY_DATABASE_PATH", "/var/lib/wad/history.db")

        settings = Settings()

        assert settings.rate_limit_rpm == 30
        assert settings.cache_ttl_weather_seconds == 60
        assert settings.cache_ttl_geocoding_seconds == 86400
        assert settings.cache_max_size_weather == 50
        assert settings.cache_max_size_geocoding == 25
        assert settings.request_timeout_seconds == 15
        assert settings.retry_max_attempts == 5
        assert settings.retry_initial_wait_seconds == 2
        assert settings.environment == "prod"
        assert settings.log_level == "DEBUG"
        assert settings.history_database_path == Path("/var/lib/wad/history.db")

    def test_kwargs_override_environment_variables(self, monkeypatch):
        """Direct kwargs should take precedence over environment variables."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "300")
        monkeypatch.setenv("CACHE_TTL_WEATHER_SECONDS", "100")
        monkeypatch.setenv("ENVIRONMENT", "prod")

        settings = Settings(
            rate_limit_rpm=350,
            cache_ttl_weather_seconds=999,
            environment="test",
        )

        assert settings.rate_limit_rpm == 350
        assert settings.cache_ttl_weather_seconds == 999
        assert settings.environment == "test"
        assert (
            settings.cache_ttl_geocoding_seconds == DEFAULT_CACHE_TTL_GEOCODING_SECONDS
        )

    @pytest.mark.no_test_environment
    def test_settings_can_be_created_with_kwargs_without_env(self):
        """Settings should be instantiable via kwargs (bypassing environment)."""
        settings = Settings(
            cache_ttl_weather_seconds=999,
            environment="test",
        )

        assert settings.cache_ttl_weather_seconds == 999
        assert settings.environment == "test"
        assert (
            settings.cache_ttl_geocoding_seconds == DEFAULT_CACHE_TTL_GEOCODING_SECONDS
        )


class TestDefaults:
    """Defaults when no optional variable is set."""

    @pytest.mark.no_test_environment
    def test_minimal_configuration_loads_with_defaults(
        self, monkeypatch, isolated_settings
    ):
        """When no optional variables are provided, all optional fields use defaults."""
        settings = isolated_settings()

        assert settings.rate_limit_rpm == DEFAULT_RATE_LIMIT_RPM
        assert settings.cache_ttl_weather_seconds == DEFAULT_CACHE_TTL_WEATHER_SECONDS
        assert (
            settings.cache_ttl_geocoding_seconds == DEFAULT_CACHE_TTL_GEOCODING_SECONDS
        )
        assert settings.cache_max_size_weather == DEFAULT_CACHE_MAX_SIZE_WEATHER
        assert settings.cache_max_size_geocoding == DEFAULT_CACHE_MAX_SIZE_GEOCODING
        assert settings.request_timeout_seconds == DEFAULT_REQUEST_TIMEOUT_SECONDS
        assert settings.retry_max_attempts == DEFAULT_RETRY_MAX_ATTEMPTS
        assert settings.retry_initial_wait_seconds == DEFAULT_RETRY_INITIAL_WAIT_SECONDS
        assert settings.environment == DEFAULT_ENVIRONMENT
        assert settings.log_level == DEFAULT_LOG_LEVEL
        assert settings.history_database_path == DEFAULT_HISTORY_DATABASE_PATH


class TestNumericTypes:
    """Numeric fields coerce strings and reject non-integers."""

    def test_string_numeric_values_are_coerced_to_int(self, monkeypatch):
        """Pydantic should coerce string numbers to int."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "70")
        monkeypatch.setenv("CACHE_TTL_WEATHER_SECONDS", "500")
        monkeypatch.setenv("CACHE_TTL_GEOCODING_SECONDS", "63542")
        monkeypatch.setenv("CACHE_MAX_SIZE_WEATHER", "200")
        monkeypatch.setenv("CACHE_MAX_SIZE_GEOCODING", "150")
        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "15")
        monkeypatch.setenv("RETRY_MAX_ATTEMPTS", "4")
        monkeypatch.setenv("RETRY_INITIAL_WAIT_SECONDS", "3")

        settings = Settings()

        assert isinstance(settings.rate_limit_rpm, int)
        assert isinstance(settings.cache_ttl_weather_seconds, int)
        assert isinstance(settings.cache_ttl_geocoding_seconds, int)
        assert isinstance(settings.cache_max_size_weather, int)
        assert isinstance(settings.cache_max_size_geocoding, int)
        assert isinstance(settings.request_timeout_seconds, int)
        assert isinstance(settings.retry_max_attempts, int)
        assert isinstance(settings.retry_initial_wait_seconds, int)
        assert settings.rate_limit_rpm == 70
        assert settings.cache_ttl_weather_seconds == 500
        assert settings.cache_ttl_geocoding_seconds == 63542
        assert settings.cache_max_size_weather == 200
        assert settings.cache_max_size_geocoding == 150
        assert settings.request_timeout_seconds == 15
        assert settings.retry_max_attempts == 4
        assert settings.retry_initial_wait_seconds == 3

    @pytest.mark.parametrize(
        ("field_name", "invalid_value"),
        [
            ("RATE_LIMIT_RPM", "1,5"),
            ("CACHE_TTL_WEATHER_SECONDS", "not-a-number"),
            ("CACHE_TTL_GEOCODING_SECONDS", "abc"),
            ("CACHE_MAX_SIZE_WEATHER", "12.5"),
            ("CACHE_MAX_SIZE_GEOCODING", "7.5"),
            ("REQUEST_TIMEOUT_SECONDS", "1-5"),
            ("RETRY_MAX_ATTEMPTS", "five"),
            ("RETRY_INITIAL_WAIT_SECONDS", "one-point-five"),
        ],
        ids=lambda val: f"{val[0]}='{val[1]}'" if isinstance(val, tuple) else str(val),
    )
    def test_invalid_numeric_fields_raise_validation_error(
        self, field_name, invalid_value, monkeypatch
    ):
        """Non-integer values for numeric fields should fail validation."""
        monkeypatch.setenv(field_name, invalid_value)

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any(field_name.lower() in e["loc"] for e in errors)


class TestNumericBounds:
    """Minimum values and rejection of negatives."""

    def test_rate_limit_minimum_value_is_one(self, monkeypatch):
        """Rate limit minimum value should be 1."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "1")

        settings = Settings()
        assert settings.rate_limit_rpm == 1

        monkeypatch.setenv("RATE_LIMIT_RPM", "0")
        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any("rate_limit_rpm" in e["loc"] for e in errors)

    def test_cache_ttl_zero_is_allowed(self, monkeypatch):
        """Zero TTL should be allowed (disables cache)."""
        monkeypatch.setenv("CACHE_TTL_WEATHER_SECONDS", "0")
        monkeypatch.setenv("CACHE_TTL_GEOCODING_SECONDS", "0")

        settings = Settings()

        assert settings.cache_ttl_weather_seconds == 0
        assert settings.cache_ttl_geocoding_seconds == 0

    @pytest.mark.parametrize("name", ["weather", "geocoding"])
    def test_cache_max_size_minimum_value_is_one(self, monkeypatch, name):
        """Each cache max size minimum value should be 1."""
        variable = f"CACHE_MAX_SIZE_{name.upper()}"
        field = f"cache_max_size_{name}"
        monkeypatch.setenv(variable, "1")

        settings = Settings()
        assert getattr(settings, field) == 1

        monkeypatch.setenv(variable, "0")
        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any(field in e["loc"] for e in errors)

    def test_request_timeout_seconds_minimum_value_is_one(self, monkeypatch):
        """Request timeout minimum value should be 1: httpx reads 0 as no time."""
        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "1")

        settings = Settings()
        assert settings.request_timeout_seconds == 1

        monkeypatch.setenv("REQUEST_TIMEOUT_SECONDS", "0")
        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any("request_timeout_seconds" in e["loc"] for e in errors)

    def test_retry_max_attempts_zero_is_allowed(self, monkeypatch):
        """Zero retry attempts should be allowed (disables retries)."""
        monkeypatch.setenv("RETRY_MAX_ATTEMPTS", "0")

        settings = Settings()
        assert settings.retry_max_attempts == 0

    def test_retry_initial_wait_seconds_zero_is_allowed(self, monkeypatch):
        """Zero wait time should be allowed (no delay between retries)."""
        monkeypatch.setenv("RETRY_INITIAL_WAIT_SECONDS", "0")

        settings = Settings()
        assert settings.retry_initial_wait_seconds == 0

    def test_retry_max_attempts_maximum_value(self, monkeypatch):
        """Retries should stop at the maximum: a user waiting gains nothing past it."""
        monkeypatch.setenv("RETRY_MAX_ATTEMPTS", str(MAX_RETRY_ATTEMPTS))

        settings = Settings()
        assert settings.retry_max_attempts == MAX_RETRY_ATTEMPTS

        monkeypatch.setenv("RETRY_MAX_ATTEMPTS", str(MAX_RETRY_ATTEMPTS + 1))
        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any("retry_max_attempts" in e["loc"] for e in errors)

    def test_retry_initial_wait_seconds_maximum_is_the_wait_cap(self, monkeypatch):
        """An initial wait above the cap of every wait should fail at startup."""
        monkeypatch.setenv("RETRY_INITIAL_WAIT_SECONDS", str(MAX_RETRY_WAIT_SECONDS))

        settings = Settings()
        assert settings.retry_initial_wait_seconds == MAX_RETRY_WAIT_SECONDS

        monkeypatch.setenv(
            "RETRY_INITIAL_WAIT_SECONDS", str(MAX_RETRY_WAIT_SECONDS + 1)
        )
        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any("retry_initial_wait_seconds" in e["loc"] for e in errors)

    @pytest.mark.parametrize(
        ("field_name", "negative_value"),
        [
            ("RATE_LIMIT_RPM", "-7"),
            ("CACHE_TTL_WEATHER_SECONDS", "-1"),
            ("CACHE_TTL_GEOCODING_SECONDS", "-5"),
            ("CACHE_MAX_SIZE_WEATHER", "-10"),
            ("CACHE_MAX_SIZE_GEOCODING", "-4"),
            ("REQUEST_TIMEOUT_SECONDS", "-2"),
            ("RETRY_MAX_ATTEMPTS", "-3"),
            ("RETRY_INITIAL_WAIT_SECONDS", "-2"),
        ],
        ids=lambda val: f"{val[0]}='{val[1]}'" if isinstance(val, tuple) else str(val),
    )
    def test_negative_values_raise_validation_error(
        self, field_name, negative_value, monkeypatch
    ):
        """Negative values should fail validation for constrained fields."""
        monkeypatch.setenv(field_name, negative_value)

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any(field_name.lower() in e["loc"] for e in errors)


class TestEnvironment:
    """Only `dev`, `test` and `prod`, case-sensitive."""

    @pytest.mark.parametrize("valid_env", ["dev", "test", "prod"])
    def test_valid_environments_are_accepted(self, valid_env, monkeypatch):
        """'dev', 'test', and 'prod' should be valid environment values."""
        monkeypatch.setenv("ENVIRONMENT", valid_env)

        settings = Settings()
        assert settings.environment == valid_env

    @pytest.mark.parametrize(
        "invalid_env",
        ["staging", "production", "DEVELOPMENT", "Dev", "PROD", "", " "],
        ids=lambda x: f"'{x}'" if x.strip() else f"'{x!r}'",
    )
    def test_invalid_environment_raises_validation_error(
        self, invalid_env, monkeypatch
    ):
        """Only 'dev', 'test', 'prod' are valid environments (case-sensitive)."""
        monkeypatch.setenv("ENVIRONMENT", invalid_env)

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any("environment" in e["loc"] for e in errors)


class TestLogLevel:
    """Only standard Python levels, case-sensitive."""

    @pytest.mark.parametrize(
        "valid_level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    )
    def test_valid_log_levels_are_accepted(self, valid_level, monkeypatch):
        """Standard Python log levels should be valid."""
        monkeypatch.setenv("LOG_LEVEL", valid_level)

        settings = Settings()
        assert settings.log_level == valid_level

    @pytest.mark.parametrize(
        "invalid_level",
        ["VERBOSE", "WARN", "debug", "info", "warning", "", " ", "TRACE"],
        ids=lambda x: f"'{x}'" if x.strip() else f"'{x!r}'",
    )
    def test_invalid_log_level_raises_validation_error(
        self, invalid_level, monkeypatch
    ):
        """Only standard Python log levels are valid (case-sensitive)."""
        monkeypatch.setenv("LOG_LEVEL", invalid_level)

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        errors = exc_info.value.errors()
        assert any("log_level" in e["loc"] for e in errors)


class TestProviderUrls:
    """Provider URLs are checked at startup, not on the first request."""

    @pytest.mark.parametrize("variable", ["WEATHER_API_URL", "GEOCODING_API_URL"])
    @pytest.mark.parametrize(
        "url",
        [
            "api.open-meteo.com/v1",
            "ftp://api.open-meteo.com/v1",
            "not a url",
            "https://",
        ],
        ids=["no_scheme", "other_scheme", "not_a_url", "no_host"],
    )
    def test_rejects_a_url_that_is_not_http_or_https_with_a_host(
        self, monkeypatch, variable, url
    ):
        monkeypatch.setenv(variable, url)

        with pytest.raises(ValidationError) as exc_info:
            Settings()

        assert exc_info.value.errors()[0]["loc"] == (variable.lower(),)

    @pytest.mark.parametrize("variable", ["WEATHER_API_URL", "GEOCODING_API_URL"])
    def test_accepts_a_local_http_url_and_drops_its_trailing_slash(
        self, monkeypatch, variable
    ):
        monkeypatch.setenv(variable, "http://localhost:8080/v1/")

        settings = Settings()

        assert getattr(settings, variable.lower()) == "http://localhost:8080/v1"


class TestUnknownVariables:
    """Unknown names stop the settings in the file, not in the system environment."""

    # Tests run in their own tmp_path, so the file written here is the only one read.

    def test_a_known_variable_in_the_configuration_file_is_read(self):
        (Path.cwd() / ".env").write_text("LOG_LEVEL=DEBUG\n", encoding="utf-8")

        assert Settings().log_level == "DEBUG"

    def test_an_unknown_variable_in_the_configuration_file_is_rejected(self):
        # A renamed or misspelled variable must not be dropped without a word.
        (Path.cwd() / ".env").write_text("CACHE_MAX_SIZE=500\n", encoding="utf-8")

        with pytest.raises(ValidationError, match="cache_max_size"):
            Settings()

    def test_an_unknown_system_environment_variable_is_ignored(self, monkeypatch):
        # The system environment holds every other program's variables too, and
        # pydantic-settings only reads the names it knows from it.
        monkeypatch.setenv("CACHE_MAX_SIZE", "500")

        settings = Settings()

        assert not hasattr(settings, "cache_max_size")


class TestSerialization:
    """Settings serialize to a dict."""

    def test_settings_model_dump_returns_dict(self, monkeypatch):
        """Settings should be serializable to dict in Pydantic v2."""
        monkeypatch.setenv("RATE_LIMIT_RPM", "20")
        monkeypatch.setenv("CACHE_TTL_WEATHER_SECONDS", "999")

        settings = Settings()
        data = settings.model_dump()

        assert isinstance(data, dict)
        assert "rate_limit_rpm" in data
        assert data["rate_limit_rpm"] == 20
        assert "cache_ttl_weather_seconds" in data
        assert data["cache_ttl_weather_seconds"] == 999


class TestIsolationFromTheLocalEnvFile:
    """No test reads the developer's own .env from the repository root."""

    def test_tests_run_outside_the_repository_root(self):
        # Settings reads ".env" from the working directory: outside the repo, a
        # local .env cannot change what a test sees.
        assert not (Path.cwd() / "pyproject.toml").exists()
