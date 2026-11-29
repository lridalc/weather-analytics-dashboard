# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
