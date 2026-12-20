# Weather Analytics Dashboard - Architecture Documentation

## Overview

The Weather Analytics Dashboard follows a layered architecture inspired by Clean Architecture and Ports & Adapters (Hexagonal Architecture). The system is designed to separate concerns clearly, isolate business logic from external dependencies, and enable multiple entry points (API, CLI and web dashboard) to interact with the same core functionality.

The architecture emphasizes:

- Clear boundaries between layers
- Independence of business logic from infrastructure concerns
- Testability through abstraction and dependency inversion
- Flexibility to replace external systems without impacting core logic

The core idea is simple:

> Business logic remains independent, while external concerns plug into it.

---

## High-Level Architecture

```
┌───────────────────────────────────────────────┐
│               PRESENTATION LAYER              │
│                                               │
│  API Interface  CLI Interface  Web Dashboard  │
└───────────────────────┬───────────────────────┘
                        │
                        ▼
┌───────────────────────────────────────────────┐
│              APPLICATION LAYER                │
│                                               │
│        Orchestrates use cases & flow          │
└───────────────────────┬───────────────────────┘
                        │
                        ▼
┌───────────────────────────────────────────────┐
│                DOMAIN LAYER                   │
│                                               │
│          Core models & business rules         │
└───────────────────────────────────────────────┘
                        ▲
                        │
┌───────────────────────┴───────────────────────┐
│            INFRASTRUCTURE LAYER               │
│                                               │
│   Weather Providers   Storage   Cache   HTTP  │
└───────────────────────────────────────────────┘
```

---

## Layer Responsibilities

### 1. Presentation Layer

The presentation layer handles all user interaction.

**Responsibilities:**

- Accept user input from API, CLI or web dashboard
- Validate request parameters
- Invoke application services
- Format and return responses (JSON for API, text for CLI, HTML for the web dashboard)

The presentation layer does **not** contain business logic. It serves purely as an entry point and response formatter.

The web dashboard is rendered on the server from templates and served by the same FastAPI application as the API, with its HTML routes kept apart from the JSON routes.

---

### 2. Application Layer

The application layer orchestrates the execution of use cases. It acts as the coordination layer between the presentation layer and the domain.

**Responsibilities:**

- Implement application-specific workflows
- Coordinate between domain logic and external systems
- Handle application-level errors
- Persist query history

This layer defines the operations that the system supports (e.g., retrieving current weather, forecasting, retrieving history).

---

### 3. Domain Layer

The domain layer contains the core business logic and domain models. It defines what weather data is and how it should be handled.

**Responsibilities:**

- Define domain entities and value objects
- Encapsulate business rules and transformations
- Define **ports (interfaces)** required by the application
- Remain **completely independent** of external systems and frameworks

The domain layer operates on **location as text** (e.g., `"Madrid"`), without knowledge of how that location is resolved.

---

### 4. Infrastructure Layer

The infrastructure layer provides concrete implementations for external dependencies required by the application.

**Responsibilities:**

- Implement weather providers (external APIs)
- Handle data persistence for query history (SQLite, through SQLAlchemy async and aiosqlite)
- Implement caching mechanisms
- Perform HTTP communication through one shared client, with retries and a rate limit
- Provide the shared geocoding service used by providers that require coordinate resolution

Infrastructure components implement **interfaces defined in the domain layer**, adhering to the Dependency Inversion Principle.

---

### 5. Composition Root and Entry Points

Outside the four layers, `bootstrap.py` builds the whole object graph once (the container) and two entry points start the program: `main.py` creates the API and `__main__.py` runs the `weather` command. They are the only modules that know every layer.

- Each entry point hands its interface the function that builds the container. The API calls it at startup; the CLI calls it for each command, after its arguments are validated
- The presentation layer describes what it needs from the container, the three use cases and how to close them, as a protocol of its own. It never imports `bootstrap.py`, which would bring every infrastructure module with it. A test checks that no presentation module imports the composition root or the infrastructure
- The `config` package (settings, limits and constants) is cross-cutting: every layer except the domain may use it

---

## External API Integration

Weather data retrieval is implemented through a **provider abstraction**.

### Core Principle

> Location resolution (e.g., geocoding) is an implementation detail of the provider, not a domain concern.

### Provider Model

The system defines a single domain port:

```python
class WeatherProviderPort:
    async def get_current_weather(location: str, country_code: str | None = None): ...
    async def get_forecast_weather(
        location: str, days: int, country_code: str | None = None
    ): ...
```

- The domain works with **location as a string**
- No mention of coordinates, geocoding, or provider-specific requirements
- All provider-specific logic is encapsulated in infrastructure

---

## Provider Implementations

Each provider adapter implements `WeatherProviderPort` differently depending on external API requirements.

### Example: Open-Meteo (MVP)

Flow inside the adapter:

1. Resolve location → coordinates and the place found (via shared `GeocodingService`)
2. Fetch weather data using coordinates
3. Return domain models, with the place found as the resolved location

This logic is **fully internal to the adapter** and invisible to the domain and application layers.

---

## Infrastructure Services

### Geocoding Service

- Responsibility: resolve location names into coordinates, together with the name, region and country code of the place found
- Accepts an optional country code to filter the search; the location text, which may include a region after a comma, is passed unchanged
- Scope: infrastructure-only, **shared across all providers that require it**
- Not exposed as a domain port
- Includes its own in-memory cache (7-day TTL) to avoid redundant lookups

Making the geocoding service shared (rather than duplicated per provider) prevents behavioral divergence and keeps the codebase DRY, while still treating it as a pure infrastructure concern.

Example:

```python
result = await geocoding_service.resolve("Pamplona", country_code="ES")
result.coordinates        # latitude and longitude
result.resolved_location  # ResolvedLocation(name="Pamplona", region="Navarre", country_code="ES")
```

---

## Resilience: Retry Logic and Rate Limit

Every call to an external API, the weather API and the geocoding API alike, goes through **one shared HTTP client** (`HttpClient`), built once in the composition root. It returns the decoded JSON body and turns every failure into a domain exception, so the services keep only their URL, parameters and parsing.

**Retries with exponential backoff:**

- Only transient failures are retried: transport errors (including timeouts) and 5xx responses
- Any other 4xx, HTTP 429, a redirect or a body that is not JSON fails at once: it would fail the same way again, and retrying a 429 would spend more of the quota
- `RETRY_MAX_ATTEMPTS` counts the retries after the first attempt (2 by default, at most 5, 0 disables them); the wait starts at `RETRY_INITIAL_WAIT_SECONDS` (at most 10 s) and doubles each time, never above 10 s
- When the retries run out, the last domain exception is raised; each retry logs one warning line with the wait, the attempt and the reason

**Rate limit (global quota protection):**

- A fixed one-minute window counts the requests (`RATE_LIMIT_RPM`), shared by both APIs, because they spend one provider quota
- Every attempt asks it first, retries included, because each one is a real call
- A full window fails at once, without a request, with the same error as the provider's own HTTP 429 (`RATE_LIMITED` for the user): for the user both mean "wait"
- It counts only the minute: not every provider has hourly or daily limits, and Open-Meteo's own 429 covers those

This keeps retry and quota logic out of the provider adapters and in one place.

---

## Caching Strategy

Caching is implemented using the **Decorator Pattern**.

### Principles

- The base provider **does not handle caching**
- Caching is applied transparently by wrapping the provider
- Keeps responsibilities separated (SRP)

### Structure

```
CachedWeatherProvider (decorator)
        ↓
Concrete Provider (e.g., Open-Meteo, OpenWeatherMapAdapter)
        ↓
GeocodingService (shared, with internal cache)
```

### Cache Types

| Cache     | TTL       | Default size | Scope                           |
| --------- | --------- | ------------ | ------------------------------- |
| Geocoding | 7 days    | 100 entries  | Shared infrastructure service   |
| Weather   | 5 minutes | 100 entries  | Provider decorator              |

Each cache has its own size setting, because one holds coordinates and the other whole answers. When a cache is full, the oldest entry is dropped (FIFO).

### Weather Cache Rules

- The key is the kind of query (current weather or forecast) plus the arguments of the call: location, country code and, for a forecast, the number of days. It never depends on the provider class
- The location is part of the key exactly as it arrives, because the answer carries it back unchanged: "london" and "London" are two entries. Before it gets there, every interface strips the surrounding spaces and composes the text (NFC), so a name typed with combining marks ("u" plus a diaeresis for "ü") is one entry, in the caches and in the history
- A failure of the provider reaches the caller unchanged and is never cached
- If the provider fails, no expired entry is served: the cache only answers with data still within its TTL. Transient failures are handled by the retries
- A TTL of 0 turns the cache off

---

## Data Flow

User → API/CLI/Web → Application → WeatherProvider → (Decorator Cache) → Provider Adapter → GeocodingService → External API → Response

---

## Weather Request Flow

1. Validate location
2. Call `WeatherProvider.get_current_weather(location)`
3. Check cache (decorator)
4. Delegate to provider adapter
5. Resolve location via shared `GeocodingService` (uses internal cache)
6. Call external API (with retry on transient failures)
7. Return data
8. Save query history
9. Return response

---

## Application Services

- GetCurrentWeatherService
- GetForecastWeatherService
- GetQueryHistoryService

The two weather services save every query that succeeds to the history, after the provider returns; a query the provider fails is not saved. They return the result together with whether it was saved, so each interface can tell the user, and the domain models stay as they are. The time saved is when the user asked: the services read it from a clock passed in at start up, just before calling the provider, so tests can fix it without touching the system clock.

The history service returns the entries that match a location as one list, most recent first, with current weather and forecasts mixed. Grouping them by place is a presentation concern, done in one module shared by the three interfaces, like the input rules: the entries of each place found go together, and the place asked about most recently comes first. The grouping sorts nothing, so it keeps the order the service gives. The API returns one block per place, with each entry marked as a current weather or a forecast query.

---

## Domain Models

```python
class ResolvedLocation:
    name: str
    region: str | None
    country_code: str | None

class WeatherData:
    location: str                         # as requested
    resolved_location: ResolvedLocation   # as found by the provider
    temperature: float
    timestamp: datetime

class DailyForecast:
    date: date                            # in the location's local time
    min_temperature: float
    max_temperature: float
    avg_temperature: float

class ForecastData:
    location: str                         # as requested
    resolved_location: ResolvedLocation   # as found by the provider
    daily_forecasts: tuple[DailyForecast, ...]  # in date order, from the local today

class HistoryEntry:
    queried_at: datetime                  # when the query was made, in UTC
    result: WeatherData | ForecastData    # what the query returned
```

Every domain model is immutable (a frozen dataclass with slots), and the days of a forecast are a tuple, so a model can be shared, for example by a cache serving several requests, without copies.

A forecast stores its location once, next to its days, so every day belongs to the same place. The days start today in the location's local time, not in the caller's. A forecast answered from the cache keeps the days it was given: for up to the cache's lifetime after local midnight, it still starts on the day before. A forecast may hold fewer days than requested: when the provider has no data at all for the last days, because they reach past its forecast model's horizon, the adapter leaves them out instead of failing the whole forecast.

A history entry keeps when a query was made and what it returned. The location as requested and the place found are already in the result, so the entry does not repeat them, and the kind of query is the kind of result: current weather and forecasts are both kept. The time of the query is not the time of the data, which is the provider's.

---

## Ports

```python
class WeatherProviderPort:
    async def get_current_weather(location, country_code=None): ...
    async def get_forecast_weather(location, days, country_code=None): ...

class HistoryRepositoryPort:
    async def save(entry): ...
    async def get_last(location, country_code=None): ...
```

The history of a place is everything asked about it, however it was typed: "lond" and "London" that both found London share one history. `get_last` compares the text, ignoring case as Python's `str.casefold()` does ("ß" equals "ss"), with the location as requested and with the name of the place found, and returns every entry of the places that matched, most recent first. A text that never led to a place finds nothing, and a place with the same name but another region or country is a different place, so a text that leads to two places returns both. A country code keeps only the places of that country. Nothing is looked up in the geocoding service: places are compared by the names the entries already hold. When nothing matches, the result is empty and it is up to each interface to say there is no history.

A repository keeps at most 10 entries per place found (name, region and country code) and drops the oldest when it saves one more. Both repositories, the in-memory one used by the tests and the SQLite one, must pass the same contract tests: the contract is a set of base test classes that pytest does not collect, and the tests of each repository inherit them in the folder of its layer, with a fresh repository for each test.

The SQLite repository keeps the history in one table. Only what a query searches, groups or sorts by has a column of its own: when the query was made, the texts it is searched by, folded in Python, and the exact name, region and country of the place found. The result is kept whole as JSON, with its type to read it back as. These records are a storage detail: the repository turns them into history entries and never hands them out. Places are compared with SQL's `IS`, not `=`, because a place may lack its region or its country, and the entries beyond the limit are dropped in the same transaction as the save, so a reader never sees more than 10.

The file is set with `HISTORY_DATABASE_PATH` (`data/history.db` by default, relative to the working directory, like the `.env` file). The engine is built at start up without opening a connection and is closed with the container. The repository creates the folder, the file and the table the first time it is used, and logs it when it creates the file, so a path that cannot be written only breaks the history, never the start up. A stored entry that cannot be read back is a storage failure like any other.

---

## Error Handling

Errors are handled in layers, with explicit mapping at each boundary:

1. **Infrastructure Layer:** Catches external exceptions (e.g., HTTPX errors), wraps as domain exceptions
2. **Domain Layer:** Raises domain-specific exceptions only
3. **Application Layer:** Lets domain exceptions propagate, without mapping them
4. **Presentation Layer:** Maps each domain exception to an error code in a single module shared by the three interfaces, then renders it for each one (HTTP status and JSON for the API, message and exit code for the CLI, HTML message for the web dashboard)

The error code is an interface concern, like the HTTP status, so it is decided at the edge: one table serves the three interfaces, and the use cases stay thin orchestrators. Any exception without a mapping becomes `INTERNAL_ERROR`.

Infrastructure failures never leak to clients: provider and internal errors carry generic messages, and the details go only to the logs. The same error taxonomy is applied consistently across all three interfaces.

A failure of the history storage is a domain error of its own, not a provider error, raised by the repository when the history cannot be saved or read. When reading fails, it becomes `INTERNAL_ERROR` with the generic message, and the API and the CLI log it as one error line with its root cause; its traceback, through the database library, is logged only at DEBUG. Any other `INTERNAL_ERROR` keeps its traceback in the error, because it is a bug and the stack is what finds it. When saving fails after a successful query, the query still succeeds: the service logs a warning and returns the weather marked as not saved. The API response says `saved_to_history: false` and the CLI adds a note on stderr. The warning is one line with the root cause of the failure (for example, a file that cannot be opened) and no traceback, because in the CLI it shares the terminal with a command that worked, and the root cause already says what to fix. Only a storage failure is handled this way: any other error while saving is a bug, and it ends in `INTERNAL_ERROR` instead of hiding behind a successful response.

Input validation follows the same pattern. The rules for a location, a country code and a number of forecast days (trimming, length limits, two-letter format, upper case, a whole number within the provider's range) live in a single presentation module shared by the three interfaces. Each rule returns the normalized value or raises an error with the message for the user, and each interface only turns that error into its own kind of rejection (an `INVALID_INPUT` response for the API, a usage error with exit code 2 for the CLI), so the three interfaces accept the same input and explain a rejection with the same words.

---

## Cross-Cutting Concerns

### Configuration

- Centralized configuration via a `pydantic-settings` module
- Configuration is loaded from environment variables or a `.env` file
- A name in the `.env` file that is not a setting stops the startup with an error that names it, so a renamed or misspelled variable cannot be silently ignored. The system environment holds every program's variables, so an unknown one there is ignored. The `.env` file holds only the application's settings
- Infrastructure-specific details (such as the provider URLs) are read using generic variable names (e.g., `WEATHER_API_URL`, `GEOCODING_API_URL`) to maintain abstraction and avoid coupling the configuration layer to a specific vendor

### Logging

- Request logs
- External API call logs

### Observability (future)

- Cache metrics
- Latency tracking

---

## Deployment (v1.0)

- Single FastAPI application serving the API and the web dashboard
- Local file-based persistence (SQLite)
- In-memory cache
- Runs locally with `uv` or in a Docker container started with Docker Compose:
  - One `uvicorn` process per container, so the in-memory cache and rate limiter stay consistent
  - Port published only on the host loopback (`http://localhost:8000`)
  - SQLite file stored in a named volume, so history survives container restarts
  - Same environment variables as a local run

---

## Key Architectural Decisions Reflected

- Domain depends only on **abstractions, not implementations**
- External API details are **fully encapsulated in providers**
- Geocoding is treated as an **internal infrastructure concern**, implemented as a **shared service**
- Caching is applied via **composition (decorator), not inheritance**
- Retry logic is centralized at the **HTTP layer**, not scattered across adapters
- System is designed for **extensibility without modifying core logic**
- New interfaces (such as the web dashboard) are added as **presentation adapters** over the same application services
