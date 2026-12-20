# Weather Analytics Dashboard - Project Scope

## Project Overview

The Weather Analytics Dashboard is a portfolio project demonstrating proficiency in building a production-ready weather data service. The application provides real-time weather information, forecasts, and query history through a REST API, a command-line interface and a web dashboard, and it runs in a Docker container.

## Core Objectives

- Build a reliable weather data service that integrates with Open-Meteo.
- Implement efficient data fetching with appropriate caching strategies.
- Provide programmatic (API), interactive (CLI) and visual (web dashboard) access to weather information.
- Implement efficient caching to reduce external API calls and improve response times.
- Maintain a local history of weather queries for analytics and audit purposes.
- Handle transient external API failures gracefully through retry logic.
- Package the application in a container for reproducible local execution.
- Showcase clean architecture, testing practices, and professional documentation.

---

## Functional Requirements

### API Service

| Endpoint            | Method | Description                                 | Query Parameters                                                      |
| ------------------- | :----: | ------------------------------------------- | --------------------------------------------------------------------- |
| `/health`           | GET    | Health check                                | None                                                                  |
| `/weather/current`  | GET    | Retrieve current temperature for a location | `location` (required), `country_code` (optional)                      |
| `/weather/forecast` | GET    | Forecast data                               | `location` (required), `country_code` (optional), `days` (default: 5) |
| `/weather/history`  | GET    | Last 10 queries of each place found         | `location` (required), `country_code` (optional)                      |

**Location Input:**

- `country_code`: ISO-3166-1 alpha-2 code (e.g., `ES`), the recommended way to pick a country for an ambiguous location name
- `location` may include a region after a comma (e.g., `Atlantis, Maryland`), passed unchanged to the geocoding API
- Names are matched in English; without `country_code`, the first match is used

**Response Details:**

- Current: temperature in Celsius, plus the name, region and country code of the resolved location
- Forecast: min, max, avg per day, plus the resolved location, as in Current
- Current and Forecast: whether the query was saved to the history
- History: past queries grouped by place found, with when each was made and its result
- Consistent JSON responses

### Command Line Interface

| Command                       | Description                                    | Arguments/Options                                     |
| ----------------------------- | ---------------------------------------------- | ----------------------------------------------------- |
| `weather now <location>`      | Display current weather for specified location | Location (positional), `--country-code` option        |
| `weather forecast <location>` | Display forecast for specified location        | `--country-code` option, `--days` option (default: 5) |
| `weather history <location>`  | Display local query history per place found    | Location (positional), `--country-code` option        |

### Web Dashboard

Served by the same application as the API, at the root URL (`/`).

| View      | Description                                     | Inputs                                          |
| --------- | ----------------------------------------------- | ----------------------------------------------- |
| Dashboard | Location search and current temperature         | Location, country (optional)                    |
| Forecast  | Chart with min, max and avg temperature per day | Location, country (optional), days (default: 5) |
| History   | Table of the last 10 queries per place found    | Location, country (optional)                    |

- Errors are shown as human-readable messages, using the same error codes as the API

### Caching System

- In-memory dictionary cache
- TTL-based expiration
- Separate caches:
  - Geocoding (7 days) — managed by the shared geocoding service
  - Weather (5 minutes) — managed by the provider decorator
- FIFO eviction strategy

### Retry Logic

- Automatic retry on transient external API failures
- Exponential backoff strategy
- Configurable: number of retries and initial wait time
- Applies only to recoverable errors (network timeouts, 5xx responses)

### Query History Storage

- Store each successful weather query locally
- A failure to save never fails the query: the weather is returned, marked as not saved
- Record includes: when the query was made and its result: the location as requested, the place found and the current weather or the forecast
- Maximum 10 most recent entries per place found (FIFO eviction)
- A search matches the text with the location as requested or the name of the place found, and returns every entry of the places that match
- History persists across application restarts

### Containerization

- Docker image for the application
- Docker Compose to run it locally with a single command
- Query history stored in a volume, so it persists across container restarts
- Configuration through environment variables (same variables as a local run)
- CI checks that the image builds

---

## Non-Functional Requirements

### Performance
- <200ms for cached responses
- Non-blocking API calls

### Reliability
- Graceful API failure handling
- Retry with exponential backoff for transient errors
- A failed request is never cached, and expired cache data is never served

### Maintainability
- Clean architecture
- High test coverage

### Usability
- Simple CLI
- Clear API errors
- Web dashboard readable on desktop and mobile screens

---

## Error Handling

```json
{
  "error": {
    "code": "STRING",
    "message": "Human-readable message"
  }
}
```

### Error Codes

| Code               | Description                              |
| ------------------ | ---------------------------------------- |
| INVALID_INPUT      | Bad request parameters                   |
| LOCATION_NOT_FOUND | Geocoding failed — location not resolved |
| RATE_LIMITED       | Provider quota exceeded — retry later    |
| EXTERNAL_API_ERROR | External API failure after retries       |
| INTERNAL_ERROR     | Unexpected server-side error             |

---

## Configuration

| Variable                      | Description               | Default         |
| ----------------------------- | ------------------------- | --------------- |
| `WEATHER_API_URL`             | Weather API base URL      | https://api.open-meteo.com/v1           |
| `GEOCODING_API_URL`           | Geocoding API base URL    | https://geocoding-api.open-meteo.com/v1 |
| `RATE_LIMIT_RPM`              | Max requests per minute   | 250             |
| `CACHE_TTL_WEATHER_SECONDS`   | Weather TTL (seconds)     | 300             |
| `CACHE_TTL_GEOCODING_SECONDS` | Geocoding TTL (seconds)   | 604800          |
| `CACHE_MAX_SIZE_WEATHER`      | Weather cache entries     | 100             |
| `CACHE_MAX_SIZE_GEOCODING`    | Geocoding cache entries   | 100             |
| `REQUEST_TIMEOUT_SECONDS`     | Request timeout seconds   | 10              |
| `RETRY_MAX_ATTEMPTS`          | Retries after the first   | 2               |
| `RETRY_INITIAL_WAIT_SECONDS`  | Initial backoff (seconds) | 1               |
| `HISTORY_DATABASE_PATH`       | Query history SQLite file | data/history.db |
| `ENVIRONMENT`                 | Environment               | dev             |
| `LOG_LEVEL`                   | Logging verbosity         | INFO            |

---

## Risks & Mitigations

| Risk                        | Mitigation                           |
| --------------------------- | ------------------------------------ |
| Rate limiting               | Cache aggressively                   |
| Transient API failures      | Retry with exponential backoff       |
| Extended API downtime       | Retry, then a clear error            |
| Memory growth               | FIFO eviction                        |
| Geocoding logic duplication | Shared geocoding service             |
| Interfaces diverging        | API, CLI and web share the use cases |

---

## Out of Scope

- Authentication
- Multiple temperature units
- Native desktop or mobile apps
- Multi-provider support (v1.0)
- Publishing the Docker image to a registry
- Cloud deployment and container orchestration

## Success Criteria

1. All endpoints work correctly
2. CLI behaves correctly
3. Cache reduces external API calls by ~60%
4. Query history persists across restarts
5. Retry logic handles transient failures transparently
6. Web dashboard shows current weather, forecast chart and history
7. Application runs with Docker Compose, keeping history across container restarts
8. Tests pass

---

> [!NOTE]
> This document defines the project scope and requirements. Technical decisions regarding specific libraries, frameworks, or architectural patterns will be documented separately through Architecture Decision Records. See `architecture.md` and `decisions.md` for technical specifications.
