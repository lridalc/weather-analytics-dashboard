# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [v0.6.0] - 2026-12-20

### Added
- **Weather cache**: a repeated query (the same location as typed, country code and, for a forecast, number of days) is answered from memory for `CACHE_TTL_WEATHER_SECONDS` (5 minutes by default; 0 turns it off), with at most `CACHE_MAX_SIZE_WEATHER` entries, the oldest evicted first. A failed request is never cached, and expired data is never served when the provider fails (ADR-035).
- `python -m weather_analytics_dashboard` runs the CLI, like the `weather` command.

### Changed
- **Breaking (configuration):** `CACHE_MAX_SIZE` is replaced by `CACHE_MAX_SIZE_WEATHER` and `CACHE_MAX_SIZE_GEOCODING` (100 each, at least 1). An unknown name in the `.env` file, the old `CACHE_MAX_SIZE` or a misspelling included, now stops the startup with an error that names it; set as a system environment variable, it is ignored (ADR-036). Check your `.env` against `.env.example`.
- A configuration error in the CLI ends with "Invalid configuration. See the messages above." instead of "An unexpected error occurred.", with the same exit code 1.
- For up to the cache TTL after the location's midnight, a cached forecast still starts on the day before.

### Fixed
- A location typed with combining marks ("u" plus a diaeresis for "ü") is composed (NFC), so the history and the caches see one place.
- A location with invisible format characters (bidi overrides, zero-width spaces, a byte order mark) or line and paragraph separators is rejected with `INVALID_INPUT` (HTTP 400, exit code 2). The zero-width joiner and non-joiner, used in real names, are still accepted.

## [v0.5.0] - 2026-12-19

### Added
- **Retries**: transient failures of the weather and geocoding APIs (connection errors, timeouts and HTTP 5xx) are retried with exponential backoff, from `RETRY_INITIAL_WAIT_SECONDS` and doubling, never above 10 s. Each retry logs one warning line. Any other 4xx, an HTTP 429, a redirect or a body that cannot be read is not retried (ADR-034).
- **Rate limit**: `RATE_LIMIT_RPM` is now enforced, as one limit per minute shared by both APIs that counts every attempt, retries included. A call over the limit is not sent and ends in `RATE_LIMITED` (HTTP 503, exit code 4), the same answer as an HTTP 429 from the provider.

### Changed
- **Breaking (configuration):** `RETRY_MAX_ATTEMPTS` counts the retries after the first attempt, defaults to 2 instead of 3 and allows at most 5; `RETRY_INITIAL_WAIT_SECONDS` allows at most 10. A value above either maximum stops the startup with a configuration error. Check your `.env` against `.env.example`.
- The provider errors are named `Provider*` (`ProviderUnavailableError`, `ProviderRateLimitError`, `ProviderInvalidRequestError`, `ProviderInvalidResponseError`, and `ProviderError` as their base) instead of `WeatherProvider*`, since the geocoding API raises them too. The logs show the new names.

### Fixed
- A provider response nested too deep to parse ends in `EXTERNAL_API_ERROR` (HTTP 502, exit code 5) instead of `INTERNAL_ERROR` (HTTP 500, exit code 1).

## [v0.4.1] - 2026-12-19

### Changed
- Dependencies upgraded to their latest versions, among them FastAPI 0.168, Starlette 1.11, uvicorn 0.58, SQLAlchemy 2.1 (now with its `asyncio` extra, which installs greenlet), Pydantic 2.14 and Click 8.5. httpx stays at 0.28, the latest that pytest-httpx supports; FastAPI's test client uses httpx2, a development dependency.

### Security
- The upgrade fixes the known vulnerabilities in Starlette, AnyIO, idna, certifi and pydantic-settings, and in virtualenv and filelock, which only the development tools use.

## [v0.4.0] - 2026-12-19

### Added
- **Query history**: every successful current weather or forecast query is saved to a local SQLite file (`HISTORY_DATABASE_PATH`, `data/history.db` by default) through SQLAlchemy and aiosqlite. It keeps the last 10 queries of each place found, survives restarts, and is searched by any text a place was asked with or by its name, ignoring case (ADR-031, ADR-032).
- **`GET /weather/history` API endpoint**: the saved queries of every place a `location` leads to, with the optional `country_code` filter, grouped by place found, the place asked about most recently first. Each query says its `query_type` (`current` or `forecast`), when it was made and its result. It never calls the weather provider.
- **`weather history <location>` CLI command**, with `--country-code`: one line per saved query (when it was made, its type and a summary of its result), grouped by place found.
- `saved_to_history` in the `/weather/current` and `/weather/forecast` responses. A query that cannot be saved still succeeds: the API says `false`, the CLI adds a note on stderr, and the log gets one warning line with the cause (ADR-033).
- A history that cannot be read ends in `INTERNAL_ERROR` (HTTP 500, exit code 1), logged as one error line with its root cause; its traceback is logged only at DEBUG.

### Changed
- `weather forecast` notes on stderr when it shows fewer days than requested, and the logs say how many days the provider had no data for (ADR-030).
- **Breaking (configuration):** `CACHE_TTL_WEATHER` is now `CACHE_TTL_WEATHER_SECONDS`, and `CACHE_TTL_GEOCODING` is now `CACHE_TTL_GEOCODING_SECONDS`, naming their unit like the other time settings. The old names are ignored. Update your `.env` from `.env.example`.
- `/docs` describes the service as current weather, daily forecast and query history.

### Fixed
- `/docs` shows each error status with its own example code and message; before, every status showed `INVALID_INPUT` with the location-not-found message.
- A domain error that ends in `INTERNAL_ERROR` (HTTP 500, exit code 1) is logged as an error with its traceback and chained cause; before, it was a warning with only its message. The user still gets the generic message.
- The country code and the number of days accept surrounding spaces in the API and the CLI, as the location already did.

## [v0.3.0] - 2026-12-06

### Added
- **`GET /weather/forecast` API endpoint**: the minimum, maximum and mean temperature of each day for a `location`, with the optional `country_code` filter and `resolved_location` of the current weather. `days` takes 1 to 16 (5 by default); the first day is today and dates follow the location's local time (ADR-029).
- **`weather forecast <location>` CLI command**, with `--days` and `--country-code`: it prints the place found and a table of the daily temperatures, with the same exit codes as `weather now`.
- Shared rule for the number of days in every interface: only ASCII digits from 1 to 16, and one `INVALID_INPUT` message for every rejected value.
- A forecast may hold fewer days than requested: when the provider has no data at all for the last day (the 16th local day west of Europe and in the far Pacific), that day is left out instead of failing the whole forecast (ADR-030).

### Changed
- `/docs` describes the service as current weather and daily forecast, and the forecast's 400 response covers `days`.
- `make release` only prints the release steps; it no longer creates branches, commits, merges or pushes.
- CI installs dependencies with `uv sync --locked`, so an out-of-date `uv.lock` fails the build.

### Removed
- The unused `weather_analytics_dashboard.__version__`, which still said 0.1.0; the version is read from the installed package.

## [v0.2.0] - 2026-11-30

### Added
- **`GET /weather/current` API endpoint**: current temperature for a `location`, with an optional ISO-3166-1 alpha-2 `country_code` filter. The response includes the place actually found (`resolved_location`: name, region and country code), so an ambiguous name never resolves silently (ADR-027).
- **`weather now <location>` CLI command**, with the same input rules and an optional `--country-code`. It prints the place found, the temperature and the time (UTC) on stdout; errors go to stderr with a documented exit code (`weather now --help`).
- Open-Meteo as weather and geocoding provider, with no API key (ADR-024), behind the domain port, and a shared geocoding service with an in-memory cache.
- One error taxonomy for every interface (ADR-028): `INVALID_INPUT`, `LOCATION_NOT_FOUND`, `RATE_LIMITED`, `EXTERNAL_API_ERROR` and `INTERNAL_ERROR`. API errors share the body `{"error": {"code", "message"}}`, documented in `/docs`; invalid input is a 400, not FastAPI's 422. Provider and internal errors carry generic messages, and the details go only to the logs.
- Shared input rules for the API and the CLI: a location has 1 to 256 characters once trimmed and no control characters; a country code has two letters in any case.
- `REQUEST_TIMEOUT_SECONDS` setting (minimum 1) for outbound HTTP requests.

### Changed
- **Breaking (configuration):** `RETRY_WAIT_SECONDS` is now `RETRY_INITIAL_WAIT_SECONDS`, and `RATE_LIMIT_REQUESTS` is now `RATE_LIMIT_RPM`. Update your `.env` from `.env.example`.
- Logs go to stderr instead of stdout, so command output is never mixed with log lines.
- uvicorn access lines (`GET ... 200`) are no longer silenced; start uvicorn with `--no-access-log` to hide them.
- Project scope extended with a web dashboard and Docker support (ADR-025, ADR-026).

### Removed
- `WEATHER_API_KEY` setting: Open-Meteo needs no key.

## [v0.1.0] - 2026-04-17

### Added
- **`/health` API endpoint** for service health checks with minimal status field.
- Minimal FastAPI application bootstrap.
- Configuration system using Pydantic Settings.
- Smoke tests to verify application integrity.
- Minimal FastAPI application with root ("/") endpoint.
- Minimal Click CLI entrypoint with help.
- CI/CD pipeline with layered testing strategy (Smoke, Unit, Integration).
- Project skeleton and development tooling (Makefile, uv, ruff, mypy, pre-commit hooks).
- Initial project documentation (Scope, Architecture, ADRs).

[Unreleased]: https://github.com/lridalc/weather-analytics-dashboard/compare/v0.6.0...HEAD
[v0.6.0]: https://github.com/lridalc/weather-analytics-dashboard/compare/v0.5.0...v0.6.0
[v0.5.0]: https://github.com/lridalc/weather-analytics-dashboard/compare/v0.4.1...v0.5.0
[v0.4.1]: https://github.com/lridalc/weather-analytics-dashboard/compare/v0.4.0...v0.4.1
[v0.4.0]: https://github.com/lridalc/weather-analytics-dashboard/compare/v0.3.0...v0.4.0
[v0.3.0]: https://github.com/lridalc/weather-analytics-dashboard/compare/v0.2.0...v0.3.0
[v0.2.0]: https://github.com/lridalc/weather-analytics-dashboard/compare/v0.1.0...v0.2.0
[v0.1.0]: https://github.com/lridalc/weather-analytics-dashboard/releases/tag/v0.1.0
