# 🌦 Weather Analytics Dashboard

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168+-green.svg)](https://fastapi.tiangolo.com/)
[![uv](https://img.shields.io/badge/uv-Package%20Manager-purple.svg)](https://github.com/astral-sh/uv)
[![SQLite](https://img.shields.io/badge/SQLite-Async-blue.svg)](https://www.sqlite.org/)
[![Architecture](https://img.shields.io/badge/architecture-clean%20architecture-blue)](docs/architecture.md)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A production-style weather data service with intelligent caching, query history, and three interfaces: REST API and CLI today, web dashboard planned (v0.7.0). Runs locally; Docker is planned (v0.8.0). Built to demonstrate **clean architecture, async Python, and real-world backend patterns**.

> [!IMPORTANT]
> 🚧 **PROJECT STATUS:** v0.6.0 released: current weather, daily forecast and query history through the API (`/weather/current`, `/weather/forecast`, `/weather/history`) and the CLI (`weather now`, `weather forecast`, `weather history`), with retries for transient provider failures, a global rate limit and an in-memory cache of weather answers. Next: web dashboard (v0.7.0).

[![CI Pipeline](https://github.com/lridalc/weather-analytics-dashboard/actions/workflows/ci.yaml/badge.svg)](https://github.com/lridalc/weather-analytics-dashboard/actions/workflows/ci.yaml)

> [!NOTE]
> OpenWeatherMap was initially considered as first weather provider, but Open-Meteo has been selected as the preferred provider to simplify the MVP, as it does not require an API key. See [ADR-024](docs/decisions.md#adr-024-mvp-weather-provider-selection).

---

## 🎯 Why This Project Exists

This is a **portfolio project** designed to demonstrate:

- Clean Architecture (Ports & Adapters)
- Async Python across the entire stack
- Separation of concerns (API / domain / infrastructure)
- External API integration with caching and retry logic
- Professional engineering practices (ADRs, testing strategy, documentation)

---

## 🚀 Quick Start

```bash
git clone https://github.com/lridalc/weather-analytics-dashboard
cd weather-analytics-dashboard

# Install dependencies
make install-dev

# Configure environment
cp .env.example .env

# Run API
make dev

# Test endpoints
curl http://localhost:8000/health
curl "http://localhost:8000/weather/current?location=London"

# CLI usage
uv run weather now London
```

---

## 🗺️ Development Roadmap

This project follows a **vertical-slice, test-driven development approach**, where each milestone delivers a fully working feature across all layers.

> [!NOTE]
> For a more detailed insight, see [development plan](docs/development-plan.md).

---

### 📦 Version Milestones

| Version | Focus                                    | Status |
| :-----: | ---------------------------------------- | :----: |
| 0.1.0   | Foundation (`/health`)                   | ✅     |
| 0.2.0   | Current Weather API (`/weather/current`) | ✅     |
| 0.3.0   | Forecast System (`/weather/forecast`)    | ✅     |
| 0.4.0   | History Persistence (`/weather/history`) | ✅     |
| 0.4.1   | Dependency Upgrade (security fixes)      | ✅     |
| 0.5.0   | Retry & Resilience                       | ✅     |
| 0.6.0   | Caching Layer                            | ✅     |
| 0.7.0   | Web Dashboard                            | -      |
| 0.8.0   | Docker Support                           | -      |
| 1.0.0   | Production Release                       | -      |

---

### 🧱 Development Phases

#### 🚀 Foundation & Setup

- [x] Project scaffolding
- [x] Documentation structure (README, ADRs, scope)
- [x] Smoke tests (API + CLI)
- [x] CI/CD pipeline setup and automation
- [x] Settings & configuration system
- [x] Base FastAPI application bootstrap

---

#### Health Endpoint (Vertical Slice #0)

- [x] `/health` endpoint implementation
- [x] Health check tests
- [x] Minimal API wiring validation

---

#### Current Weather (Vertical Slice #1)

- [x] Domain models for weather
- [x] Use case: get current weather
- [x] Geocoding service (shared infrastructure)
- [x] Open-Meteo adapter integration
- [x] `/weather/current` endpoint with error mapping
- [x] CLI: `weather now <location>`
- [x] Full integration tests

---

#### Forecast (Vertical Slice #2)

- [x] Forecast domain model
- [x] Forecast use case implementation
- [x] Open-Meteo adapter extension for forecasts
- [x] `/weather/forecast` endpoint with error mapping
- [x] CLI: `weather forecast <location> --days N`

---

#### History System (Vertical Slice #3)

- [x] History domain contracts (port + models)
- [x] SQLite repository with aiosqlite
- [x] FIFO eviction (max 10 entries per place found)
- [x] History retrieval service
- [x] Automatic query persistence (current weather and forecast)
- [x] `/weather/history` endpoint with error mapping
- [x] CLI: `weather history <location>`

---

#### Resilience & Retry Logic

- [x] HTTP client with exponential backoff (tenacity)
- [x] Global rate limiting (quota protection)
- [x] Migration of OpenMeteoAdapter and the geocoding service to the retry-enabled client
- [x] Retry only on transient errors (5xx, timeouts)

---

#### Caching Layer

- [x] Weather cache decorator (5 min TTL)
- [x] FIFO eviction for weather cache
- [x] Geocoding cache (7 days TTL, internal to service)
- [x] Cache hit/miss integration tests
- [x] Dependency wiring for cached provider

---

#### Web Dashboard

- [ ] Dashboard at `/` with current weather search (Jinja2 + HTMX)
- [ ] Forecast view with chart (Chart.js)
- [ ] History view with last queries table
- [ ] Errors shown as HTML messages
- [ ] Responsive layout (desktop and mobile)

---

#### Docker

- [ ] Multi-stage Dockerfile with `uv`
- [ ] Docker Compose with data volume and healthcheck
- [ ] Docker targets in Makefile
- [ ] Image build check in CI

---

### 🎯 Final Release (v1.0.0)

- [ ] All endpoints complete
- [ ] CLI and web dashboard feature parity with API
- [ ] Full async execution (no blocking I/O)
- [ ] Clean Architecture enforced across layers
- [ ] High test coverage achieved
- [ ] Production-ready documentation

---

## ✨ Features

### 🌍 REST API

| Endpoint            | Description                     |
| ------------------- | ------------------------------- |
| `/weather/current`  | Current temperature             |
| `/weather/forecast` | Multi-day forecast              |
| `/weather/history`  | Last 10 queries per place found |
| `/health`           | Service health                  |

✔ Automatic OpenAPI docs at `/docs`

---

### 🖥 CLI Interface

```bash
weather now Madrid
weather now Atlantis --country-code US
weather forecast Paris --days 5
weather history Tokyo
```

Same business logic as API → different interface: the same input rules, the same error codes and the same messages.

`weather now` prints the place found, the temperature and the time (UTC) on stdout. `weather forecast` prints the place found and a table with the minimum, maximum and mean temperature of each day, starting today in the location's local time; `--days` takes 1 to 16 (5 by default). If the provider has no data yet for the last days, the table shows fewer days and a note on stderr says so. For example:

```text
$ weather forecast Pamplona --country-code ES --days 2
Pamplona, Navarre, ES
Date           Min    Max    Avg (°C)
2026-12-06     3.2   12.6    7.7
2026-12-07     1.1   12.2    5.6
```

Every query that succeeds is saved to the history. If it cannot be saved, the command still prints the weather and exits with 0, and a note on stderr says so (`Note: this query could not be saved to the history.`).

`weather history` prints the saved queries of the places the text leads to, grouped by place found, as the API does: the place asked about most recently first, and its queries most recent first, one line each with when it was made (UTC), its type and a summary of its result. With no saved queries it says so and exits with 0. For example:

```text
$ weather history pamplona
Pamplona, Navarre, ES
Queried at (UTC)  Type      Result
2026-12-19 18:02  current   7.4 °C at 2026-12-19 18:00 UTC
2026-12-19 17:55  forecast  5 days, 2026-12-19 to 2026-12-23
```

Logs go to stderr, so the output can be piped on its own; set `LOG_LEVEL=WARNING` for a quiet terminal. An error prints a message on stderr and exits with its code (also listed by each command's `--help`):

| Exit code | Error code           |
| :-------: | -------------------- |
| 0         | success              |
| 1         | `INTERNAL_ERROR`     |
| 2         | `INVALID_INPUT`      |
| 3         | `LOCATION_NOT_FOUND` |
| 4         | `RATE_LIMITED`       |
| 5         | `EXTERNAL_API_ERROR` |

---

### 📊 Web Dashboard (planned, v0.7.0)

To be served at `http://localhost:8000/` by the same application as the API:

- Current weather search
- Forecast chart (min, max and avg per day)
- Query history table

Server-rendered with Jinja2 and HTMX: no separate frontend build.

---

### ⚡ Smart Caching

Two-layer cache system:

| Layer     | TTL       | Purpose             |
| --------- | --------- | ------------------- |
| Geocoding | 7 days    | Location resolution |
| Weather   | 5 minutes | Weather data        |

✔ Reduces API calls significantly
✔ Improves response time (<200ms cached)
✔ FIFO eviction prevents memory leaks

**Architectural note:** These two caches operate at different layers:
- Weather cache wraps the domain port (system-wide)
- Geocoding cache is internal to the shared geocoding service (infrastructure detail)

From a user perspective, both contribute to performance optimization.

---

### 🔁 Resilience

- Automatic retry with exponential backoff on transient external API failures
- Global rate limiting (250 req/min by default) to protect the external API quota
- Graceful degradation when the provider is unavailable

---

### 📜 Query History

- SQLite persistence
- Every successful query saved automatically, current weather and forecasts
- A history that cannot be written never fails the query: the response says it was not saved
- Last 10 queries per place found
- FIFO eviction
- Survives restarts

---

### 🔄 Async Throughout

- FastAPI (ASGI)
- HTTPX (non-blocking HTTP)
- SQLAlchemy async + aiosqlite

✔ No blocking I/O
✔ Efficient concurrent handling

---

## 🏗 Architecture

This project follows **Clean Architecture + Ports & Adapters**:

```
Presentation (API / CLI / Web)
        ↓
Application (Use Cases)
        ↓
Domain (Business Logic)
        ↑
Infrastructure (DB, Cache, External APIs)
```

### Key Patterns

- **Provider Pattern (Port + Adapter)** → external weather services abstraction
- **Repository Pattern** → database abstraction
- **Decorator Pattern** → caching layer
- **Service Layer** → use case orchestration
- **Dependency Injection** → testability

📚 Documentation:

- [`docs/architecture.md`](docs/architecture.md)
- [`docs/decisions.md`](docs/decisions.md)

---

## 🌐 External API Integration

Weather data retrieval is **provider-driven**:

- The domain interacts with a single abstraction: `WeatherProvider`
- Each provider implementation decides how to resolve a location

### Example: Open-Meteo (MVP)

1. Resolve location → coordinates and the place found (via shared geocoding service)
2. Fetch weather data using coordinates
3. Return it with the place found, so the caller knows which location it belongs to

This logic is **fully encapsulated inside the provider adapter**, keeping the domain and application layers independent of provider-specific requirements.

✔ No geocoding concepts leak into the domain
✔ Shared geocoding service prevents logic duplication across providers
✔ Easy to swap providers without changing business logic

---

## 📁 Project Structure

The code follows clean architecture, with the layers and naming defined in [ADR-023](docs/decisions.md#adr-023-module-organization--naming-convention): `domain` depends on nothing, `bootstrap.py` wires the layers together, and only the entry points (`main.py`, `__main__.py`) hand it to the interfaces.

```bash
.
├── docs/                                  # Architecture, ADRs, and development planning
│   ├── architecture.md
│   ├── decisions.md
│   ├── development-plan.md
│   └── project-scope.md
│
├── src/weather_analytics_dashboard/
│   ├── application/                       # Use cases (business workflows)
│   │   ├── services/
│   │   │   ├── get_current_weather.py
│   │   │   ├── get_forecast_weather.py
│   │   │   └── get_query_history.py
│   │   └── query_outcome.py               # Result of a query and whether it was saved
│   ├── config/                            # Configuration, settings, constants, and exceptions
│   │   ├── constants.py
│   │   ├── exceptions.py
│   │   ├── logging.py
│   │   └── settings.py
│   ├── domain/                            # Core business logic and models
│   │   ├── exceptions.py
│   │   ├── models.py
│   │   └── ports.py
│   ├── infrastructure/                    # External systems (DB, APIs, cache)
│   │   ├── geocoding/
│   │   │   └── geocoding_service.py       # Shared geocoding with in-memory cache
│   │   ├── history/                       # Query history in SQLite (SQLAlchemy + aiosqlite)
│   │   │   ├── records.py
│   │   │   ├── serialization.py
│   │   │   └── sqlite_history_repository.py
│   │   ├── http/                          # Shared HTTP client: retries and rate limit
│   │   │   ├── http_client.py
│   │   │   └── rate_limiter.py
│   │   └── weather_providers/
│   │       ├── cached_weather_provider.py # In-memory cache decorator (TTL + FIFO)
│   │       └── open_meteo_adapter.py
│   ├── presentation/                      # Interfaces (API + CLI)
│   │   ├── api/
│   │   │   ├── app.py
│   │   │   ├── dependencies.py
│   │   │   ├── error_handlers.py
│   │   │   ├── routes/
│   │   │   │   ├── health.py
│   │   │   │   └── weather.py
│   │   │   └── schemas/
│   │   │       ├── errors.py
│   │   │       ├── health.py
│   │   │       ├── history.py
│   │   │       └── weather.py
│   │   ├── cli/
│   │   │   └── main.py
│   │   ├── errors.py                      # Error codes shared by every interface
│   │   ├── formatting.py                  # Text formatting shared by the CLI and the web
│   │   ├── history.py                     # History rules shared by the interfaces
│   │   ├── use_cases.py                   # What the interfaces need from the container
│   │   └── validation.py                  # Input rules shared by every interface
│   ├── __main__.py                        # CLI entry point (the 'weather' command)
│   ├── bootstrap.py                       # Composition root: builds the container
│   └── main.py                            # API entry point (uvicorn)
│
├── tests/
│   ├── contracts/                         # Port contracts, run against every implementation
│   ├── integration/                       # Integration tests (API, DB)
│   │   ├── bootstrap/
│   │   ├── config/
│   │   ├── infrastructure/                # HTTP mocked with pytest-httpx
│   │   ├── presentation/
│   │   │   ├── api/
│   │   │   └── cli/
│   │   └── test_00_smoke.py
│   ├── unit/                              # Unit tests (services, config, shared rules)
│   │   ├── application/
│   │   ├── config/
│   │   ├── domain/
│   │   ├── infrastructure/
│   │   └── presentation/
│   └── conftest.py                        # Pytest fixtures and configuration
│
├── .github/                               # CI/CD workflows, actions, and PR templates
│   ├── actions/
│   ├── workflows/
│   └── pull_request_template.md
│
├── Makefile                               # Development commands
├── pyproject.toml                         # Project configuration and dependencies
└── README.md
```

---

## 📡 Example API Responses

### ✅ Current Weather

```http
GET /weather/current?location=London&country_code=GB
```

`country_code` is optional (ISO-3166-1 alpha-2). Use it for ambiguous names: without it, the first match is used. A region can follow the location after a comma (`location=Atlantis, Maryland&country_code=US`).

```json
{
  "location": "London",
  "resolved_location": {
    "name": "London",
    "region": "England",
    "country_code": "GB"
  },
  "temperature": 18.5,
  "timestamp": "2026-04-08T12:00:00Z",
  "saved_to_history": true
}
```

`saved_to_history` is always present: `false` means the history could not be written, and the weather is returned all the same.

---

### 📅 Forecast

```http
GET /weather/forecast?location=London&country_code=GB&days=2
```

`days` is optional: 1 to 16, 5 by default. The first day is today, and dates follow the location's local time. The last day may be missing when the provider has no data for it yet: west of Europe and in the far Pacific, the 16th local day reaches past the forecast model's horizon. `country_code` works as in Current Weather.

```json
{
  "location": "London",
  "resolved_location": {
    "name": "London",
    "region": "England",
    "country_code": "GB"
  },
  "daily_forecasts": [
    {
      "date": "2026-04-08",
      "min_temperature": 12.1,
      "max_temperature": 19.3,
      "avg_temperature": 15.7
    },
    {
      "date": "2026-04-09",
      "min_temperature": 11.4,
      "max_temperature": 18.2,
      "avg_temperature": 14.9
    }
  ],
  "saved_to_history": true
}
```

---

### 🕘 Query History

```http
GET /weather/history?location=London
```

Returns every saved query of the places the text leads to, by a text they were asked with or by their name, ignoring case: once `lond` has found London, `location=lond` also brings what was asked as `London`. The queries come grouped by place found: the place asked about most recently comes first, with its last 10 queries, most recent first. `query_type` says whether an entry is a `current` or a `forecast` query, and so which fields it has; `queried_at` is when the query was made and `timestamp` when the provider collected the data. With no history, `places` is empty. `country_code` keeps only the places of that country. The endpoint never calls the weather provider, so its only errors are `INVALID_INPUT` (400) and `INTERNAL_ERROR` (500).

```json
{
  "location": "London",
  "places": [
    {
      "resolved_location": {
        "name": "London",
        "region": "England",
        "country_code": "GB"
      },
      "entries": [
        {
          "query_type": "forecast",
          "queried_at": "2026-04-08T12:05:00Z",
          "location": "London",
          "daily_forecasts": [
            {
              "date": "2026-04-08",
              "min_temperature": 12.1,
              "max_temperature": 19.3,
              "avg_temperature": 15.7
            }
          ]
        },
        {
          "query_type": "current",
          "queried_at": "2026-04-08T12:00:00Z",
          "location": "london",
          "temperature": 18.5,
          "timestamp": "2026-04-08T12:00:00Z"
        }
      ]
    }
  ]
}
```

---

### ❗ Error Response

```json
{
  "error": {
    "code": "LOCATION_NOT_FOUND",
    "message": "Location not found: Atlantiz. Try its English name or add a country code (e.g., ES)."
  }
}
```

---

## 🧪 Testing Strategy

| Type        | Scope              |
| ----------- | ------------------ |
| Unit        | Domain + services  |
| Integration | API + DB           |
| Mocks       | External providers |

```bash
make test
```

---

## ⚙️ Configuration

Settings are read from the environment or from a `.env` file in the working directory (start from `.env.example`). A name in the `.env` file that is not in this table stops the startup with an error that names it. The two provider URLs must be `http` or `https` with a host; a trailing slash is dropped.

| Variable                      | Required | Default         |
| ----------------------------- | :------: | --------------- |
| `WEATHER_API_URL`             | ❌       | https://api.open-meteo.com/v1           |
| `GEOCODING_API_URL`           | ❌       | https://geocoding-api.open-meteo.com/v1 |
| `RATE_LIMIT_RPM`              | ❌       | 250             |
| `CACHE_TTL_WEATHER_SECONDS`   | ❌       | 300             |
| `CACHE_TTL_GEOCODING_SECONDS` | ❌       | 604800          |
| `CACHE_MAX_SIZE_WEATHER`      | ❌       | 100             |
| `CACHE_MAX_SIZE_GEOCODING`    | ❌       | 100             |
| `REQUEST_TIMEOUT_SECONDS`     | ❌       | 10              |
| `RETRY_MAX_ATTEMPTS`          | ❌       | 2               |
| `RETRY_INITIAL_WAIT_SECONDS`  | ❌       | 1               |
| `HISTORY_DATABASE_PATH`       | ❌       | data/history.db |
| `ENVIRONMENT`                 | ❌       | dev             |
| `LOG_LEVEL`                   | ❌       | INFO            |

---

## 📊 Performance

| Metric          | Expected   |
| --------------- | ---------- |
| Cached response | <200ms     |
| Cache hit rate  | ~60–90%    |
| Memory usage    | <50MB      |

---

## 🛠️ Development Commands

This project uses a `Makefile` to standardize development workflows and ensure consistency across environments.

> [!TIP]  
> Running `make` without arguments shows all available commands (equivalent to `make help`).

> 💡 All commands use `uv run` internally, so you don’t need to manually activate a virtual environment.

---

### 📦 Installation

```bash
make all          # Install everything necessary for development (install-dev + pre-commit)
make install      # Install production dependencies
make install-dev  # Install all dependencies including development tools
```

---

### 🚀 Running the application

```bash
make dev  # Run API with hot reload (development)
make run  # Run API without reload (production-like)
make cli  # Run CLI tool
```

---

### 🧪 Testing

```bash
make test              # Run all tests
make test-smoke        # Run smoke tests
make test-bootstrap    # Run bootstrap tests
make test-unit         # Run unit tests
make test-integration  # Run integration tests
make test-cov          # Run tests with coverage report
```

All tests are run with verbose output.

---

### 🎨 Code Quality

```bash
make lint         # Run ruff linter
make format       # Auto-format code
make format-diff  # Show formatting differences without applying changes
make format-check # Check formatting without modifying files
make type-check   # Run mypy static type checking
```

---

### 🔧 Git Hooks

```bash
make pre-commit                    # Install pre-commit hooks
make pre-commit-force              # Force reinstall pre-commit hooks
make pre-commit-all                # Run all hooks on all files
make pre-commit-run HOOK=ruff      # Run specific hook
make pre-commit-update             # Update hooks to latest versions
make pre-commit-uninstall          # Uninstall pre-commit hooks
```

---

### ✅ Full project checks

```bash
make check
```

Runs all quality checks:

- Linting (ruff)
- Formatting validation (ruff)
- Tests (pytest)
- Type checking (mypy)

---

### 🧹 Cleanup

```bash
make clean
```

Removes cache files and temporary artifacts:

- `__pycache__`
- `.pyc`
- `.mypy_cache`
- `.pytest_cache`
- `.ruff_cache`

---

### 🚢 Release

```bash
make version                      # Show current version
make release VERSION=0.3.0        # Show the release steps (runs no git command)
```

---

### 🚦 CI Validation

```bash
make ci                           # Run complete CI pipeline locally (same as GitHub Actions)
```

---

### 📋 Help

```bash
make help
```

Displays all available commands (default).

---

## 🚢 Deployment

The application runs as a **single process**: the cache and the rate limiter live in memory, so several workers would each keep their own copy.

### Local

```bash
make run
```

### Docker (from v0.8.0)

```bash
cp .env.example .env
docker compose up --build

# Dashboard: http://localhost:8000
# API docs:  http://localhost:8000/docs

# CLI inside the container
docker compose run --rm app weather now London
```

The port is published only on `localhost`, and query history is kept in a Docker volume across restarts.

---

## 📈 Future Roadmap

- [ ] Metrics endpoint (Prometheus)
- [ ] Redis cache
- [ ] PostgreSQL support

---

## 🌦️ Data Attribution

[Weather data by Open-Meteo.com](https://open-meteo.com/), offered under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The location database behind its geocoding API comes from [GeoNames](https://www.geonames.org/), also under CC BY 4.0. The free Open-Meteo API is for non-commercial use (terms checked on 2026-11-29).

---

## 📝 License

[MIT License](LICENSE)

---

## 👤 Author

**lridalc** - <https://github.com/lridalc>

**Project Link** - <https://github.com/lridalc/weather-analytics-dashboard>

---

## 💡 What This Project Demonstrates

This project is intentionally designed to reflect **real-world backend engineering**, including:

- Clear architectural boundaries
- Explicit trade-offs (documented via ADRs)
- Provider abstraction without leaking infrastructure details
- Resilience patterns (retry with exponential backoff)
- Async-first design
- Several interfaces (API, CLI, web) over the same use cases
- Reproducible local execution with Docker
- Testable, modular components

This project was built to practice designing a production-ready backend system from scratch, focusing on maintainability, scalability, and real-world trade-offs.

It is not just a weather API wrapper—it is a **system design exercise implemented in code**.
