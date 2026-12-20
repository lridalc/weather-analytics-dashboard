# Weather Analytics Dashboard - Architecture Decision Records (ADRs)

## Project Context

**Purpose:** Portfolio project demonstrating modern Python practices for a data-focused web application.

**Scale:** Local development, optionally in Docker (<100 requests/day expected)

**Core constraint:** External provider quota (Open-Meteo; RATE_LIMIT_RPM defaults to 250 calls/minute, see [ADR-024](#adr-024-mvp-weather-provider-selection))

---

## Guiding Principles

1. **Simplicity until proven otherwise (YAGNI)** – Start minimal, add complexity only when metrics justify it
2. **Async everywhere** – Consistency across layers > micro-optimizations
3. **Clear boundaries** – Domain must remain independent from infrastructure
4. **Encapsulation of external complexity** – Provider-specific logic must not leak into the domain
5. **Pragmatic abstraction** – Introduce abstractions only when they provide clear value
6. **Documentation as code** – ADRs + OpenAPI + type hints + docstrings

---

## Non-decisions (obvious choices not requiring ADRs)

- Python 3.12+ with `uv` as package manager
- `ruff` for linting/formatting (fast, replaces flake8/black/isort), including docstrings in the Google convention
- Type hints on all public APIs, checked by mypy (not strict mode: `warn_return_any` and `possibly-undefined` on top of the defaults)

---

## How to read these ADRs

Each ADR follows this structure:

- **Status:** Accepted / Deprecated / Superseded, with any later change: Amended, Extended, Clarified or Corrected, naming the ADR that made it
- **Context:** Why we need to decide this
- **Decision:** What we chose
- **Consequences:** Positive and negative outcomes
- **When to revisit:** Conditions that would trigger reconsideration

---

# SUMMARY

## Summary Table

| ADR     | Category       | Title                            | Decision                           |     |
| ------- | -------------- | -------------------------------- | ---------------------------------- | :-: |
| ADR-001 | Architecture   | Ports location                   | In domain layer                    | [🔗](#adr-001-ports-interfaces-location-domain-vs-application-layer) |
| ADR-002 | Architecture   | Async strategy                   | Async throughout                   | [🔗](#adr-002-async-strategy-async-throughout-vs-mixed-syncasync) |
| ADR-003 | Validation     | Data validation tool             | Pydantic v2                        | [🔗](#adr-003-data-validation-pydantic-v2) |
| ADR-004 | Error Handling | Error handling strategy          | Layered with explicit mapping      | [🔗](#adr-004-error-handling-strategy-layered-with-mapping) |
| ADR-005 | External       | Weather provider port            | Single port interface              | [🔗](#adr-005-weather-provider-port-single-port-interface) |
| ADR-006 | External       | Geocoding responsibility         | Shared infrastructure service      | [🔗](#adr-006-geocoding-shared-infrastructure-service) |
| ADR-007 | External       | Weather provider implementation  | Adapter pattern                    | [🔗](#adr-007-weather-provider-adapter-pattern) |
| ADR-008 | External       | HTTP client                      | HTTPX (async)                      | [🔗](#adr-008-http-client-httpx-async-vs-requests) |
| ADR-009 | Resilience     | Retry strategy                   | Tenacity with exponential backoff  | [🔗](#adr-009-retry-tenacity-with-exponential-backoff) |
| ADR-010 | Data           | Database                         | SQLite + aiosqlite                 | [🔗](#adr-010-local-persistence-sqlite-vs-postgresql) |
| ADR-011 | Data           | Database access pattern          | Repository pattern                 | [🔗](#adr-011-database-access-repository-pattern) |
| ADR-012 | Data           | Domain vs ORM models             | Separate (dataclass ≠ SQLAlchemy)  | [🔗](#adr-012-domain-vs-orm-separate-models) |
| ADR-013 | Cache          | Cache type                       | In-memory cache                    | [🔗](#adr-013-cache-type-in-memory-cache-vs-external-cache) |
| ADR-014 | Cache          | Cache application method         | Decorator pattern                  | [🔗](#adr-014-cache-application-decorator-pattern) |
| ADR-015 | Cache          | Cache eviction                   | FIFO + TTL                         | [🔗](#adr-015-cache-eviction-strategy-fifo--ttl) |
| ADR-016 | Config         | Configuration management         | Pydantic settings                  | [🔗](#adr-016-configuration-management-pydantic-settings) |
| ADR-017 | Observability  | Logging                          | Standard library logging           | [🔗](#adr-017-logging-standard-library-logging-vs-structlog) |
| ADR-018 | Presentation   | CLI framework                    | Click                              | [🔗](#adr-018-cli-framework-click-vs-typer) |
| ADR-019 | Deployment     | Containerization                 | No Docker initially (superseded)   | [🔗](#adr-019-containerization-no-docker-initially) |
| ADR-020 | Testing        | Testing strategy                 | Layered testing approach           | [🔗](#adr-020-testing-strategy-layered-testing-approach) |
| ADR-021 | Resilience     | Rate limiting strategy           | Global quota protection            | [🔗](#adr-021-rate-limiting-strategy-global-quota-protection) |
| ADR-022 | Architecture   | Dependency injection strategy    | Composition root (manual DI)       | [🔗](#adr-022-dependency-injection-strategy-composition-root-manual-di) |
| ADR-023 | Architecture   | Module organization & naming     | Layer-first structure              | [🔗](#adr-023-module-organization--naming-convention) |
| ADR-024 | External       | MVP weather provider             | Open-Meteo (no API key)            | [🔗](#adr-024-mvp-weather-provider-selection) |
| ADR-025 | Presentation   | Web dashboard                    | Jinja2 + HTMX (server-rendered)    | [🔗](#adr-025-web-dashboard-server-rendered-templates-jinja2--htmx) |
| ADR-026 | Deployment     | Containerization                 | Docker + Docker Compose            | [🔗](#adr-026-containerization-docker-with-docker-compose) |
| ADR-027 | External       | Location disambiguation          | Country filter + resolved location | [🔗](#adr-027-location-disambiguation-country-filter-and-resolved-location) |
| ADR-028 | Error Handling | Error mapping location           | Presentation layer                 | [🔗](#adr-028-error-mapping-in-the-presentation-layer) |
| ADR-029 | External       | Daily forecast                   | Local days, 1-16 range             | [🔗](#adr-029-daily-forecast-local-days-two-part-model-and-day-range) |
| ADR-030 | External       | Forecast days without data       | Trailing empty days left out       | [🔗](#adr-030-forecast-days-without-data-left-out) |
| ADR-031 | Data           | History search and retention     | By place found, 10 per place       | [🔗](#adr-031-history-entries-search-by-place-found-and-retention-per-place) |
| ADR-032 | Data           | History storage                  | One SQLite table, result as JSON   | [🔗](#adr-032-history-storage-one-sqlite-table-through-sqlalchemy) |
| ADR-033 | Data           | Saving each query                | In the use case, with a saved flag | [🔗](#adr-033-history-saving-each-query-in-its-use-case) |
| ADR-034 | Resilience     | Retries and rate limit           | One shared HttpClient, 2 retries   | [🔗](#adr-034-resilience-one-shared-http-client-for-retries-and-rate-limit) |
| ADR-035 | Cache          | Weather cache details            | Exact key, no expired data         | [🔗](#adr-035-weather-cache-exact-key-and-no-expired-data-when-the-provider-fails) |
| ADR-036 | Config         | Unknown variables                | Rejected in the .env file          | [🔗](#adr-036-configuration-unknown-variables-in-the-env-file-stop-the-startup) |
| ADR-037 | Architecture   | Entry points and composition     | Entry points hand bootstrap in     | [🔗](#adr-037-entry-points-hand-the-composition-root-to-the-interfaces) |
| ADR-038 | Architecture   | Module layout as built           | Folders named after their content  | [🔗](#adr-038-module-layout-as-built) |
| ADR-039 | Testing        | Test database and smoke tests    | SQLite on a file, smoke run once   | [🔗](#adr-039-testing-sqlite-on-a-file-and-the-smoke-tests) |

---

# FOUNDATIONAL ARCHITECTURE DECISIONS

## ADR-001: Ports (Interfaces) Location: Domain vs Application Layer

### Status

Accepted

### Context

Clean Architecture requires clear abstraction boundaries between business logic and infrastructure. A key design question is where these abstractions should be defined.

### Decision

All ports (interfaces) are defined in the domain layer (`domain/ports.py`).

### Rationale

- The domain defines **what capabilities are required**
- Infrastructure provides implementations
- Application orchestrates interactions

This enforces Dependency Inversion across the system.

### Consequences

**Positive:**

- Clear dependency direction (outer → inner)
- High testability via mocks
- Infrastructure can be replaced without affecting core logic

**Negative:**

- Requires discipline to keep ports technology-agnostic
- Adds boilerplate

### When to Revisit

If a port becomes purely technical and loses business meaning.

---

## ADR-002: Async Strategy: Async throughout vs Mixed Sync/Async

### Status

Accepted

### Context

The system performs multiple I/O-bound operations:

- External API calls
- Database access
- Concurrent request handling

Mixing sync and async introduces complexity and risk of blocking.

### Decision

Use async/await consistently across all layers.

### Chosen Stack

- FastAPI
- HTTPX
- SQLAlchemy async + aiosqlite

### Consequences

**Positive:**

- Efficient concurrency
- No blocking I/O
- Unified programming model

**Negative:**

- Higher complexity for debugging
- Async testing setup required

### When to Revisit

If CPU-bound workloads dominate execution time.

---

## ADR-003: Data validation: Pydantic v2

### Status

Accepted. Amended by [ADR-032](#adr-032-history-storage-one-sqlite-table-through-sqlalchemy) (the domain models are frozen dataclasses) and [ADR-038](#adr-038-module-layout-as-built) (input rules are plain functions shared by every interface; Pydantic stays at the boundaries).

### Context

Validation is required for API input, external responses, and internal data consistency.

### Decision

Use Pydantic v2 for all validation and serialization.

### Consequences

**Positive:**

- Single source of truth for data schemas
- Automatic OpenAPI generation
- Strong typing and validation

**Negative:**

- Learning curve
- Slight overhead vs raw structures

### When to Revisit

If validation becomes a performance bottleneck or requirements change significantly.

---

## ADR-004: Error Handling Strategy: Layered with mapping

### Status

Accepted (error code `CITY_NOT_FOUND` renamed to `LOCATION_NOT_FOUND` by [ADR-027](#adr-027-location-disambiguation-country-filter-and-resolved-location); mapping moved to the presentation layer and `RATE_LIMITED` added by [ADR-028](#adr-028-error-mapping-in-the-presentation-layer))

### Context

Errors can occur at multiple architectural layers:

- Presentation: invalid inputs, malformed requests
- Application: business rule violations, orchestration failures
- Domain: domain invariants broken
- Infrastructure: network failures, API errors, database issues

Without a consistent strategy, errors become:

- Leaky (infrastructure details exposed to clients)
- Inconsistent (different formats per layer)
- Untestable (tight coupling to implementation)

### Decision

Implement layered error handling with explicit mapping at each boundary:

1. **Infrastructure Layer:** Catch external exceptions, wrap as domain errors
2. **Domain Layer:** Raise domain-specific exceptions only
3. **Application Layer:** Map domain exceptions to application error codes
4. **Presentation Layer:** Format errors for interface (JSON for API, text for CLI, HTML message for the web dashboard)

### Error Code Taxonomy

| Code               | Description                              |
| ------------------ | ---------------------------------------- |
| INVALID_INPUT      | Bad request parameters                   |
| CITY_NOT_FOUND     | Geocoding failed — location not resolved |
| EXTERNAL_API_ERROR | External API failure after retries       |
| INTERNAL_ERROR     | Unexpected server-side error             |

Cache misses are **not** exposed as error codes. They are an internal infrastructure state and must not leak to clients.

### Error Flow Example

```
OpenWeatherMap API timeout
  ↓ (infrastructure catches httpx.TimeoutException, retries exhausted)
WeatherProviderUnavailableError (domain exception)
  ↓ (application maps to error code)
ErrorCode.EXTERNAL_API_ERROR
  ↓ (API formats as JSON, CLI formats as text)
{"error": {"code": "EXTERNAL_API_ERROR", "message": "..."}}
```

### Consequences

**Positive:**

- Consistent error experience across interfaces
- Infrastructure failures never leak to clients
- Testable at each layer independently
- Clear error code taxonomy

**Negative:**

- Requires explicit mapping code at each boundary
- Some duplication in error definitions

### When to Revisit

If error taxonomy becomes unwieldy (>20 error codes) or if interfaces need fundamentally different error formats.

---

# EXTERNAL INTEGRATION DECISIONS

## ADR-005: Weather Provider Port: Single Port Interface

### Status

Accepted (port signature amended by [ADR-027](#adr-027-location-disambiguation-country-filter-and-resolved-location): optional country code)

### Context

Weather providers differ in how they accept input:

- Some require city names
- Others require coordinates
- Some may introduce additional constraints

Exposing these differences at the domain level would couple business logic to infrastructure.

### Decision

Define a single domain port:

```python
class WeatherProviderPort:
    async def get_current(location: str): ...
    async def get_forecast(location: str, days: int): ...
```

### Rationale

- The domain operates on **location as text**
- Location is treated as an opaque value by the domain. The domain does not parse, validate, or attempt to interpret this string. It is purely a reference token passed to the infrastructure layer
- Provider requirements (e.g., city ID vs. lat/lon) are implementation details

### Consequences

**Positive:**

- Stable and minimal domain interface
- Easy provider replacement
- Clear separation of concerns

**Negative:**

- Providers may require internal orchestration logic

### When to Revisit

If new providers require fundamentally different interaction models.

---

## ADR-006: Geocoding: Shared Infrastructure Service

### Status

Accepted

### Context

Some providers require coordinates instead of location names, introducing a geocoding step.

The design question is whether geocoding should be exposed to the domain, duplicated inside each provider, or extracted as a shared infrastructure service.

Three options were considered:

1. **Expose to domain** — Unnecessary complexity; geocoding is not a business concept
2. **Duplicate per provider** — Simple initially, but causes behavioral divergence if multiple providers implement it differently (e.g., one uses exact match, another uses fuzzy search)
3. **Shared infrastructure service** — Encapsulated, reusable, consistent

### Decision

Implement geocoding as a **shared infrastructure service** (`GeocodingService`), injected into provider adapters that require it.

The service is not exposed as a domain port. It remains an infrastructure-only component.

### Consequences

**Positive:**

- Single implementation → consistent behavior across providers
- DRY: no duplication of geocoding logic
- Includes its own cache (7-day TTL) managed in one place
- Easy to update or replace without touching provider logic

**Negative:**

- Requires dependency injection into adapters
- Slightly more wiring at startup

### When to Revisit

If geocoding requirements diverge significantly between providers (e.g., one requires a completely different resolution strategy). In that case, provider-specific geocoding implementations would be acceptable.

---

## ADR-007: Weather Provider: Adapter Pattern

### Status

Accepted

### Context

External APIs must be integrated without coupling them to domain logic.

### Decision

Use adapter implementations of `WeatherProviderPort`.

### Consequences

**Positive:**

- Clear separation of concerns
- Easy mocking in tests
- Extensible to multiple providers

**Negative:**

- Additional abstraction layer

### When to Revisit

If multiple providers require shared abstraction or base classes.

---

## ADR-008: HTTP Client: HTTPX (async) vs Requests

### Status

Accepted

### Context

External API calls must be non-blocking.

### Decision

Use HTTPX as the HTTP client.

### Consequences

**Positive:**

- Native async support
- Connection pooling
- Modern API

**Negative:**

- Additional dependency

### When to Revisit

If alternative protocols (e.g., gRPC) are introduced.

---

## ADR-009: Retry: Tenacity with Exponential Backoff

### Status

Accepted. Amended by [ADR-034](#adr-034-resilience-one-shared-http-client-for-retries-and-rate-limit): `RETRY_MAX_ATTEMPTS` counts the retries after the first attempt and defaults to 2, and an HTTP 429 is not retried.

### Context

External APIs can fail transiently (network timeouts, temporary 5xx errors). Without retry logic, these failures surface directly to users even when a second attempt would succeed.

Options considered:

1. **No retry** — Simple, but poor resilience
2. **Manual retry in each adapter** — Duplicates logic across providers
3. **Centralized retry at HTTP client level** — Single implementation, transparent to all callers

### Decision

Use `tenacity` to apply retry with exponential backoff at the HTTP client level, wrapping all outbound calls uniformly.

Configuration (via settings):

- `RETRY_MAX_ATTEMPTS` (default: 3)
- `RETRY_INITIAL_WAIT_SECONDS` initial wait (default: 1s, doubles each attempt)

Retry applies only to recoverable errors: connection errors, timeouts, and 5xx responses. 4xx errors (e.g., invalid API key, city not found) are not retried.

After retries are exhausted, a domain exception is raised and handled by the layered error strategy (see [ADR-004](#adr-004-error-handling-strategy-layered-with-mapping)).

### Consequences

**Positive:**

- Transparent resilience for all external calls
- No retry logic in provider adapters (SRP)
- Configurable without code changes

**Negative:**

- `tenacity` adds a dependency
- Retry delays can increase response latency in degraded scenarios

### When to Revisit

If circuit breaker patterns become necessary (e.g., to avoid hammering a failing provider).

---

# DATA LAYER DECISIONS

## ADR-010: Local Persistence: SQLite vs PostgreSQL

### Status

Accepted

### Context

The system requires persistence for query history with low expected load.

### Decision

Use SQLite with async support (`aiosqlite`).

### Consequences

**Positive:**

- Zero configuration
- Simple setup
- Ideal for project scale

**Negative:**

- Limited scalability
- Single-writer constraint

### When to Revisit

- High traffic (>1000 users/day)
- Increased write contention

---

## ADR-011: Database Access: Repository Pattern

### Status

Accepted

### Context

Need abstraction between business logic and persistence.

### Decision

Use Repository pattern for database interactions. **The repository interface returns Domain Entities, not SQLAlchemy ORM objects.** This reinforces separation of models (see [ADR-012](#adr-012-domain-vs-orm-separate-models)) and prevents database implementation details from leaking into the application or domain layers.

### Consequences

**Positive:**

- Decoupled persistence logic
- Easy database replacement
- Testability

**Negative:**

- Additional layer

### When to Revisit

If persistence becomes trivial or tightly coupled to domain.

---

## ADR-012: Domain vs ORM: Separate Models

### Status

Accepted. Amended by [ADR-032](#adr-032-history-storage-one-sqlite-table-through-sqlalchemy): the domain models are frozen dataclasses, not Pydantic models, and the SQLAlchemy records live in the infrastructure, apart from them.

### Context

Validation models and database models serve different purposes.

### Decision

Keep Pydantic (domain) and SQLAlchemy (ORM) models separate.

### Consequences

**Positive:**

- Clear separation of concerns
- Independent evolution

**Negative:**

- Mapping overhead

### When to Revisit

If model duplication becomes excessive.

---

# CACHING STRATEGY DECISIONS

## ADR-013: Cache Type: In-Memory Cache vs External Cache

### Status

Accepted. Clarified by [ADR-035](#adr-035-weather-cache-exact-key-and-no-expired-data-when-the-provider-fails): the weather cache never serves expired data when the provider fails.

### Context

Caching is required to reduce API calls and improve performance. The data fetching pipeline creates two distinct caching opportunities at different architectural layers:

1. **Weather Provider Cache (Domain Layer boundary):** Caches complete weather responses using the domain `location` string as key. This is a system-wide concern, applied via decorator.

2. **Geocoding Cache (Infrastructure Layer):** Caches city→coordinate mappings inside the shared `GeocodingService`. This is an internal optimization invisible to upper layers.

### Decision

Use in-memory caches (Python dictionary with TTL) for both purposes:

- **Weather cache:** 5-minute TTL, managed at the `WeatherProviderPort` boundary
- **Geocoding cache:** 7-day TTL, managed internally by `GeocodingService`

### Critical Distinction

These are **not peer layers** in the architecture:

- The Weather cache is a **decorator** wrapping any `WeatherProviderPort` implementation
- The Geocoding cache is an **internal detail** of the shared `GeocodingService`

This explains why the system is described as having "two-layer caching" in user-facing documentation, while ADRs treat geocoding as an infrastructure concern.

### Consequences

**Positive:**

- Weather cache provides fast responses for repeated city queries regardless of provider
- Geocoding cache prevents redundant coordinate lookups, centralized in one service
- Both are simple, fast, and require no external dependencies

**Negative:**

- Not shared across instances
- Lost on restart

### When to Revisit

If scaling beyond a single instance or requiring cache persistence.

---

## ADR-014: Cache Application: Decorator Pattern

### Status

Accepted

### Context

Caching should not be embedded inside provider logic.

### Decision

Apply caching via a decorator wrapping `WeatherProviderPort`.

**Implementation Constraint:** The decorator must be **idempotent with respect to the provider**. The cache key must depend **only on the method arguments** (e.g., `location` string), not on the specific adapter class name or its internal state. This ensures consistency: swapping the underlying adapter implementation results in the same cache key for the same input, preventing cache fragmentation or stale data confusion.

### Consequences

**Positive:**

- Single responsibility for providers
- Composable design
- Clean separation

**Negative:**

- Additional indirection

### When to Revisit

If caching requirements become tightly coupled to provider logic.

---

## ADR-015: Cache Eviction Strategy: FIFO + TTL

### Status

Accepted. Amended by [ADR-035](#adr-035-weather-cache-exact-key-and-no-expired-data-when-the-provider-fails): each cache has its own maximum size (`CACHE_MAX_SIZE_WEATHER` and `CACHE_MAX_SIZE_GEOCODING`).

### Context

Cache size must be bounded to prevent memory growth. Leverages Python's guaranteed dict insertion order (since 3.7).

### Decision

Use FIFO eviction combined with TTL expiration.

### Consequences

**Positive:**

- Simple and predictable
- Efficient implementation
- Leverages native dict ordering

**Negative:**

- Not optimal for all access patterns

### When to Revisit

If cache miss rate becomes unacceptable.

---

# CONFIGURATION & OBSERVABILITY DECISIONS

## ADR-016: Configuration Management: Pydantic Settings

### Status

Accepted. Amended by [ADR-036](#adr-036-configuration-unknown-variables-in-the-env-file-stop-the-startup): an unknown variable in the `.env` file stops the startup. Amended by [ADR-032](#adr-032-history-storage-one-sqlite-table-through-sqlalchemy): the history file is set with `HISTORY_DATABASE_PATH`.

### Context

The application requires structured configuration for provider URLs, cache settings, and retry parameters. To maintain a clean abstraction over infrastructure, the configuration layer uses generic variable names (e.g., `WEATHER_API_URL` rather than `OPEN_METEO_API_URL`). Database connections are not exposed for configuration as the v1.0 deployment relies on a fixed local SQLite file.

### Decision

Use Pydantic Settings for configuration management.

### Consequences

**Positive:**

- Type-safe configuration
- Centralized management
- Environment variable support

**Negative:**

- Additional dependency

### When to Revisit

If configuration becomes distributed or requires remote sources.

---

## ADR-017: Logging: Standard Library Logging vs Structlog

### Status

Accepted

### Context

Logging is required for debugging and observability.

### Decision

Use Python's standard `logging` module.

### Rationale

- Zero additional dependencies
- Sufficient for project scale
- Any Python developer understands it immediately

### Consequences

**Positive:**

- No dependencies
- Simple and familiar
- Works out of the box

**Negative:**

- Limited structured logging capabilities

### When to Revisit

If advanced observability or log aggregation is required.

---

# PRESENTATION LAYER DECISIONS

## ADR-018: CLI Framework: Click vs Typer

### Status

Accepted

### Context

The CLI requires a simple interface with a small number of commands.

### Decision

Use Click for CLI implementation.

### Consequences

**Positive:**

- Mature and stable
- No additional dependencies beyond Click itself
- Explicit command definitions

**Negative:**

- More verbose than Typer

### When to Revisit

If CLI complexity grows significantly.

---

# DEPLOYMENT DECISIONS

## ADR-019: Containerization: No Docker Initially

### Status

Superseded by [ADR-026](#adr-026-containerization-docker-with-docker-compose)

### Context

The project is intended for portfolio use and easy local execution.

### Decision

Do not include Docker in v1.0.

### Consequences

**Positive:**

- Simpler setup
- Faster development cycle
- Lower barrier for reviewers

**Negative:**

- Less environment consistency
- Harder to scale deployment

### When to Revisit

If deploying to production or multiple environments.

---

# LATER DECISIONS

## ADR-020: Testing Strategy: Layered Testing Approach

### Status

Accepted. Amended by [ADR-028](#adr-028-error-mapping-in-the-presentation-layer) (no error mapping in the application layer) and [ADR-039](#adr-039-testing-sqlite-on-a-file-and-the-smoke-tests) (SQLite tests on a file, and what the smoke tests check).

### Context

The system spans multiple architectural layers (Presentation, Application, Domain, Infrastructure) and integrates with external systems (OpenWeatherMap API, SQLite database).

A testing strategy must:

- Ensure correctness across layers
- Preserve domain independence from infrastructure
- Provide fast feedback during development
- Avoid reliance on external systems (network, API limits)

Naive approaches (full end-to-end testing or excessive mocking) introduce trade-offs:

- **E2E-heavy:** Slow, fragile, dependent on external APIs
- **Mock-heavy:** Unrealistic, brittle, low confidence

### Decision

Adopt a **layered testing strategy** strictly aligned with the system architecture (Clean Architecture / Ports & Adapters), combining unit, integration, and end-to-end tests:

#### 1. Domain Layer

- **Type:** Pure Unit Tests
- **Dependencies:** None (no mocks, no I/O)
- **Validation:** Business rules, value objects, and domain invariants

#### 2. Application Layer

- **Type:** Solitary Unit Tests
- **Dependencies:** **Fakes** for stateful ports (e.g., `FakeHistoryRepository`), **Mocks** for stateless ports (e.g., `WeatherProviderPort`)
- **Validation:** Orchestration logic, use case workflows, and error mapping from domain exceptions to application errors

#### 3. Infrastructure Layer

- **Type:** Sociable Integration Tests (Component Tests)
- **Constraint:** These tests validate adapters against the **contract of the HTTPX client**, not the OpenWeatherMap API itself

**HTTP Integration (`pytest-httpx`):**

- Intercept all outbound HTTP calls
- Validate:
    - Request URL and query parameter construction
    - JSON response parsing
    - **Retry behavior (Tenacity):** Simulate `HTTP_500` or `TimeoutException` to verify exponential backoff is triggered
    - Translation of HTTP errors to Domain Exceptions

**Persistence Integration (`aiosqlite`):**

- Use SQLite **in-memory** database (`sqlite+aiosqlite:///:memory:`)
- Test the real `Repository` implementation against a real SQL engine without file I/O

#### 4. Presentation Layer

- **API:** `FastAPI TestClient` with dependency overrides (injecting Application Layer Fakes/Mocks)
- **CLI:** Subprocess execution or `CliRunner` with dependency overrides
- **Web:** `FastAPI TestClient` with dependency overrides, asserting on the rendered HTML (content and error messages)
- **Validation:** Input parsing, HTTP status codes, JSON response structure, rendered HTML, and CLI exit codes

#### 5. Smoke Tests (CI Gate)

- **Type:** Entrypoint Verification
- **Location:** `tests/integration/test_00_smoke.py`
- **Purpose:** Fast CI gate to catch catastrophic failures before running full suite
- **Validates:**
  - CLI entrypoint can be invoked without import or wiring errors (`uv run weather --help`)
  - FastAPI app can be created with complete dependency graph
  - Root endpoint (`GET /`) responds successfully (JSON until v0.7.0, then the web dashboard HTML)
  - OpenAPI documentation is accessible (`/docs`, `/openapi.json`)

**Important:** Smoke tests are intentionally minimal and do **NOT** grow with new features. They verify only that the application can start, not that business logic works correctly.

The `00_` prefix ensures smoke tests execute first when pytest runs files in alphabetical order.

### Testing Principles

- **Boundary Mocking:** Mocks/Fakes are applied **only at architectural boundaries (domain ports)**
- **No Internal Mocking:** Core domain and application logic is **never mocked**
- **Zero External Calls:** The test suite makes zero network calls to `api.openweathermap.org`
- **Determinism:** Tests are fast and repeatable regardless of network conditions

### Consequences

**Positive:**

- **Fast Feedback:** The entire suite runs in seconds, enabling rapid TDD
- **High Confidence:** Validates both business logic (Unit) and integration wiring (Component)
- **Verifiable Resilience:** Allows testing of retry logic (Tenacity) and cache TTLs without waiting
- **Clean Architecture Validation:** The test suite proves the Domain layer has no dependency on external frameworks

**Negative:**

- **Discipline Required:** Developers must consciously decide which test layer is appropriate for new code
- **Fixture Maintenance:** Requires maintaining realistic JSON fixtures (`pytest-httpx`) for OpenWeatherMap responses
- **Complexity:** Multiple test types increase initial cognitive load

### Testing Performance Expectations (Non-Normative Guidance)

The following metrics serve as design targets, not strict failure criteria:

| Layer                    | Scope                              | Expected Execution Time (Target) |
| ------------------------ | ---------------------------------- | -------------------------------- |
| **Domain / Application** | Solitary Unit Tests                | **< 10 seconds**                 |
| **Infrastructure**       | Sociable Component Tests (DB/HTTP) | **< 15 seconds**                 |
| **Full Suite**           | All tests (Unit + Integration)     | **< 25 seconds**                 |

*Note: These targets assume local execution on standard development hardware. CI runners may exhibit slight variance due to resource constraints.*

### When to Revisit

This ADR should be re-evaluated if the test suite exhibits signs of architectural decay rather than simply growing in size. Triggers for revisiting include:

- **Degraded Developer Experience:** Core unit and application layer tests **exceed 10 seconds**. This indicates accidental I/O or heavy mocking overhead that breaks the fast feedback loop required for TDD
- **Systemic Slowness:** The full integration suite **exceeds 25 seconds**. This threshold signals that infrastructure setup/teardown has become a bottleneck (e.g., database migrations running per-test instead of per-session)
- **Flakiness:** Introduction of "flaky" tests (tests that fail randomly without code changes), often caused by shared async state or improper `freezegun` usage with retry logic
- **False Confidence:** Bugs repeatedly slipping through to production/staging that indicate the `pytest-httpx` fixtures have drifted from the real OpenWeatherMap API contract

---

## ADR-021: Rate Limiting Strategy: Global Quota Protection

### Status

Accepted (limit amended by [ADR-024](#adr-024-mvp-weather-provider-selection): 55 → 250 requests/minute). Amended by [ADR-034](#adr-034-resilience-one-shared-http-client-for-retries-and-rate-limit): the limiter lives in the shared `HttpClient` and raises the existing `ProviderRateLimitError`, not a new `ProviderQuotaExceededError`; it counts only the minute.

### Context

The system depends on the **OpenWeatherMap Free Tier**, which imposes a hard limit of:

- 60 API calls per minute

Exceeding this limit results in failed requests (HTTP 429) and potential API key suspension.

Given the project constraints:

- Expected load: **<100 requests/day**
- No multi-instance deployment
- No user-level authentication

A rate limiting strategy is required to **protect the external dependency**, not to enforce fairness between users.

### Decision

Implement a **Global Quota Protection (Fail Fast)** strategy at the **Infrastructure Layer**.

- **Location:** `HttpClientManager`
- **Mechanism:** In-memory fixed window counter
- **Limit:** **55 requests/minute** (safety margin)
- **Behavior:**
  - If limit is exceeded → **do not perform HTTP call**
  - Raise domain exception: `ProviderQuotaExceededError`
  - No queuing, no sleeping

### Rationale

- **Protects external dependency** from accidental overuse
- **Encapsulates provider constraints** within Infrastructure (aligned with ADR-001)
- **Avoids unnecessary complexity** (no Redis, no token bucket)
- **Integrates cleanly with error strategy** (see ADR-004)

### Consequences

**Positive:**

- Prevents API key throttling or bans
- Extremely simple implementation (~10–15 LOC)
- Zero operational overhead
- Fully transparent to Domain and Application layers

**Negative:**

- **Burst sensitivity:** Short spikes can exhaust quota early in the window
- **Fail-fast UX:** Users receive immediate errors instead of delayed responses
- **Single-instance only:** Not safe for multi-worker deployments

### When to Revisit

- Running multiple instances or workers
- Sustained traffic approaching provider limits
- Need for user-level fairness or prioritization

---

## ADR-022: Dependency Injection Strategy: Composition Root (Manual DI)

### Status

Accepted. Amended by [ADR-037](#adr-037-entry-points-hand-the-composition-root-to-the-interfaces): `bootstrap.py` builds the container, and the entry points `main.py` and `__main__.py` hand it to the interfaces.

### Context

The system requires dependency injection to:

- Enforce **dependency inversion** (ADR-001)
- Enable **testability** via mocks/fakes (ADR-020)
- Allow **infrastructure substitution** (providers, repositories)

Available approaches:

1. Framework-driven DI (FastAPI `Depends`)
2. External DI containers (`dependency-injector`, `punq`)
3. Manual DI (pure Python)

### Decision

Use **Manual Dependency Injection via a Composition Root**.

No external DI framework will be introduced.

### Implementation Approach

#### 1. Composition Root

- Located in:
  - `main.py` (FastAPI entrypoint)
  - CLI bootstrap module
- Responsible for building the **entire object graph**

**Construction order:**

```
Infrastructure → Decorators → Application Services → Presentation wiring
```

#### 2. Injection Pattern

- **Constructor Injection only**
- No service locators
- No global singletons

#### 3. FastAPI Integration

- FastAPI `Depends` is used **only as a retrieval mechanism**
- Dependencies are retrieved from a pre-built container (`AppState`)

**Constraint:**

- `Depends` must NOT:
  - Instantiate objects
  - Contain business logic
  - Perform I/O

### Rationale

- Aligns with Clean Architecture (explicit boundaries)
- Keeps dependency graph **fully explicit and inspectable**
- Avoids framework lock-in
- Keeps complexity proportional to project size (YAGNI)

### Consequences

**Positive:**

- Full control over object lifecycle
- No hidden magic or runtime indirection
- Excellent testability (direct constructor injection)
- Debuggable and predictable

**Negative:**

- Manual wiring required when adding dependencies
- Composition root can grow over time

### When to Revisit

- Dependency graph grows beyond ~20–30 services
- Need for runtime/dynamic wiring based on configuration
- Introduction of scoped lifetimes (e.g., request-scoped DB sessions)

---

## ADR-023: Module Organization & Naming Convention

### Status

Accepted. Directory structure extended by [ADR-025](#adr-025-web-dashboard-server-rendered-templates-jinja2--htmx) (`presentation/web/`). Amended by [ADR-037](#adr-037-entry-points-hand-the-composition-root-to-the-interfaces): presentation never imports the composition root, and `config` may be used by every layer except the domain. Amended by [ADR-035](#adr-035-weather-cache-exact-key-and-no-expired-data-when-the-provider-fails) and [ADR-038](#adr-038-module-layout-as-built): the directory tree as built.

### Context

The project follows Clean Architecture with strict separation between:

- Domain
- Application
- Infrastructure
- Presentation

Without enforced structure:

- Boundaries are easily violated
- Imports become inconsistent
- Codebase becomes harder to navigate and reason about

### Decision

Adopt a **layer-first module organization** using Python **regular packages**, strictly mirroring architectural boundaries.

### Directory Structure

```
weather-analytics-dashboard/
├── src/
│   └── weather_analytics_dashboard/
│       ├── main.py                      # API entry point (minimal)
│       ├── bootstrap.py                 # Composition Root
│       │
│       ├── presentation/                # Interface Adapters layer
│       │   ├── api/
│       │   │   ├── app.py               # FastAPI factory + lifespan
│       │   │   ├── dependencies.py      # Depends injection retrieval
│       │   │   ├── routes/              # Endpoints grouped by feature
│       │   │   └── schemas/             # Request/Response models
│       │   └── cli/
│       │       ├── main.py              # CLI entry point
│       │       └── commands/            # CLI commands by feature
│       │
│       ├── application/                 # Use Cases layer
│       │   └── services/                # Orchestration logic
│       │
│       ├── domain/                      # Enterprise Business Rules layer
│       │   ├── models.py                # Entities & value objects
│       │   ├── ports.py                 # Abstract interfaces
│       │   └── exceptions.py            # Domain errors
│       │
│       ├── infrastructure/              # Frameworks & Drivers layer
│       │   ├── weather_providers/       # External API adapters
│       │   ├── geocoding/               # Location resolution
│       │   ├── cache/                   # Caching decorators
│       │   ├── persistence/             # Database repositories
│       │   └── http/                    # HTTP client + retry logic
│       │
│       └── config/                      # Cross-cutting configuration
│           ├── settings.py              # Pydantic Settings
│           ├── logging.py               # Logging setup
│           └── exceptions.py            # Base exceptions
│
├── tests/
│   ├── unit/                            # Domain & service tests
│   ├── integration/                     # API & infrastructure tests
│   └── conftest.py
│
├── docs/                                # ADRs and architecture
└── pyproject.toml                       # Project metadata
```

### Naming Conventions

| Scope          | Convention                 | Example                    |
| -------------- | -------------------------- | -------------------------- |
| Files/Modules  | `snake_case`               | `weather_service.py`       |
| Classes        | `PascalCase`               | `OpenWeatherAdapter`       |
| Domain Ports   | `*Port`                    | `WeatherProviderPort`      |
| Infrastructure | `*Adapter` / `*Repository` | `SqliteHistoryRepository`  |
| Application    | `*Service`                 | `GetCurrentWeatherService` |

### Architectural Constraints

Strict dependency rules:

| From → To      | Allowed                |
| -------------- | ---------------------- |
| Domain         | ❌ none                |
| Application    | ✅ Domain              |
| Infrastructure | ✅ Domain              |
| Presentation   | ✅ Application, Domain |

**Explicitly forbidden:**

- Domain → anything
- Application → Infrastructure
- Infrastructure → Application
- Presentation → Infrastructure

### Test Structure Alignment

The `tests/` directory mirrors `src/`:

- `tests/unit/` → Domain & Application
- `tests/integration/` → Infrastructure & Presentation

This reinforces the testing strategy defined in ADR-020.

### Consequences

**Positive:**

- Strong architectural clarity
- Easier onboarding and navigation
- Prevents accidental coupling between layers
- Aligns directly with testing strategy

**Negative:**

- Longer import paths
- Requires discipline to maintain boundaries

### When to Revisit

- If modules exceed ~15–20 files → consider feature-based grouping
- If extracting services into separate deployables (microservices)

---

## ADR-024: MVP Weather Provider Selection

### Context
The initial design considered OpenWeatherMap as the primary provider.

However, this introduces:
- API key requirement
- Additional setup complexity
- Friction for local development and testing

### Decision
For the MVP, the system will use Open-Meteo as the initial weather provider.

### Rationale
- No API key required
- Works out-of-the-box after cloning the repository
- Simpler integration
- Faster iteration

### Consequences
- API key management is postponed
- Default rate limit is increased from 55 calls/min up to 250 calls/min
- OpenWeatherMap remains a supported future provider
- The system remains fully extensible for additional providers

### Status
Accepted

---

## ADR-025: Web Dashboard: Server-Rendered Templates (Jinja2 + HTMX)

### Status

Accepted

### Context

The scope adds a web dashboard (current weather, forecast chart, history table) as a third interface next to the API and the CLI. Options considered:

- **Server-rendered templates (Jinja2 + HTMX):** FastAPI renders HTML; HTMX swaps page fragments without a full reload
- **Single-page application (React/Vue):** separate frontend consuming the REST API
- **Streamlit:** separate Python app with its own process and execution model

### Decision

Build the dashboard with **Jinja2 templates served by FastAPI and HTMX** for partial updates, as a new entry point of the presentation layer:

- Location: `presentation/web/` with `routes/`, `templates/` and `static/`, extending the structure of [ADR-023](#adr-023-module-organization--naming-convention)
- HTML routes are separate from the JSON API routes (`/weather/*`) and call the same application services
- The dashboard is served at the root URL (`/`), replacing the JSON root endpoint; `/health` and `/docs` keep covering service checks and API discovery, and the smoke test for `/` is updated in the same phase
- Charts with Chart.js
- HTMX and Chart.js files are vendored in `static/` with pinned versions (no CDN at runtime)
- Errors are rendered as HTML messages using the same error mapping as the API ([ADR-004](#adr-004-error-handling-strategy-layered-with-mapping))

### Consequences

**Positive:**

- No changes to domain or application layers: the web is one more adapter
- Single process, single language toolchain and single Docker image
- Tested with pytest and FastAPI's `TestClient`, asserting on the returned HTML
- Works offline and without external services

**Negative:**

- Limited client-side interactivity compared to a SPA
- New dependency (Jinja2) and a small amount of JavaScript for charts, not covered by Python tests
- Does not showcase modern frontend tooling

### When to Revisit

If the dashboard needs rich client-side state (live updates, complex filtering) or a separate frontend team.

---

## ADR-026: Containerization: Docker with Docker Compose

### Status

Accepted. Supersedes [ADR-019](#adr-019-containerization-no-docker-initially).

### Context

[ADR-019](#adr-019-containerization-no-docker-initially) postponed Docker to keep the setup simple. The scope now includes running the application in a container, so reviewers can start it with one command and the same environment everywhere.

### Decision

- **Dockerfile:** multi-stage build on the official Python 3.12 slim image, dependencies installed with `uv` from `uv.lock` (no dev dependencies), running as a non-root user
- **Process:** a single `uvicorn` process per container, because the cache ([ADR-013](#adr-013-cache-type-in-memory-cache-vs-external-cache)) and the rate limiter ([ADR-021](#adr-021-rate-limiting-strategy-global-quota-protection)) live in process memory. Inside the container it listens on `0.0.0.0`, since the default `127.0.0.1` only accepts connections from the container itself
- **Docker Compose:** one service, configuration from `.env`, a named volume for the SQLite file so history survives container restarts, and a healthcheck on `/health`
- **Data directory:** the SQLite file lives at a fixed path ([ADR-016](#adr-016-configuration-management-pydantic-settings)) inside a dedicated data directory, which is the only directory mounted as the volume, so the volume never hides application code
- **Port:** published only on the host loopback (`127.0.0.1:8000:8000`), so the dashboard and API are reachable at `http://localhost:8000` but not from other machines on the network (there is no authentication). Outbound calls to the weather provider are not affected
- **CLI:** available inside the container (`docker compose run --rm app weather now London`)
- **CI:** builds the image on every pull request; the image is not published to a registry

### Consequences

**Positive:**

- Reproducible environment for reviewers and CI
- One-command start (`docker compose up`)
- Local execution with `uv` keeps working unchanged

**Negative:**

- Docker becomes an optional prerequisite and adds files to maintain (Dockerfile, compose file, `.dockerignore`)
- Scaling to several containers requires an external cache and rate limiter (Redis)

### When to Revisit

If deploying to the cloud, running more than one instance, or publishing the image.

---

## ADR-027: Location Disambiguation: Country Filter and Resolved Location

### Status

Accepted. Amends [ADR-005](#adr-005-weather-provider-port-single-port-interface) (port signature).

### Context

A city name alone is often ambiguous, and the geocoding service silently keeps the first match. Checks against the real Open-Meteo geocoding API on 2026-11-28:

- `Atlantis` resolves to Atlantis, Western Cape (South Africa), not to either of the two places with that name in the United States
- `Pamplona` resolves to Pamplona, Navarre (Spain); there is also a Pamplona in Colombia
- The response only echoed the requested text, so the caller could not tell which place the data belonged to. Names of three or more characters use prefix matching, so `Lond` resolves to London while the response still said `Lond`

The geocoding API offers two ways to narrow a search ([documentation](https://open-meteo.com/en/docs/geocoding-api), read on 2026-11-28):

- A `countryCode` parameter (ISO-3166-1 alpha-2), documented as the unambiguous country filter
- A qualifier after a comma in the name (`Atlantis, Maryland`), which accepts country names, 2-letter country codes, first-level administrative areas and their abbreviations. Area abbreviations take precedence over country codes, so `Pamplona, ES` returns no results (`ES` is also the abbreviation of Espírito Santo, Brazil), while `Atlantis, US` works
- The query language (`language`, English by default) affects matching. In English, Spanish country names return no results (`Pamplona, España`), and Spanish city names can silently resolve to another place (`Londres` to Londres, Argentina; `Lisboa` to Lisboa, Mozambique). In Spanish, both Spanish and most English names match, but not all (`Seville, Andalusia` resolves to the Seville airport), and names and regions come back in Spanish

### Decision

- **Country filter:** the weather provider port accepts an optional ISO-3166-1 alpha-2 country code, `get_current_weather(location, country_code=None)`, sent to the geocoding API as `countryCode`. The API (`country_code` query parameter), the CLI (`--country-code` option) and the web dashboard expose it as optional input wherever a location is requested, validating the two-letter format at the presentation boundary
- **Region:** no separate parameter. The geocoding API only accepts it as a qualifier in the name, so the location text keeps passing through unchanged (`Atlantis, Maryland`)
- **Resolved location:** `WeatherData` keeps `location` as requested and adds `resolved_location`, a `ResolvedLocation(name, region, country_code)` value object describing the place that was actually found. `name` is required; `region` (first-level administrative area) and `country_code` are optional, because the geocoding API omits empty fields. `name` is not called `city` because a match is not always a city (villages, districts, airports)
- **Naming:** for the same reason, the input is called `location` everywhere (the API query parameter, formerly `city`, and the CLI argument), and responses echo it as `location` next to `resolved_location`, the same pair as in the domain. The error code `CITY_NOT_FOUND` becomes `LOCATION_NOT_FOUND`, matching `LocationNotFoundError`
- **Language:** queries stay in English (the API default), so names and regions in responses are English (`Navarre`)
- **Ambiguity:** without a country code, the first match is still used. The `LOCATION_NOT_FOUND` message (formerly `CITY_NOT_FOUND`) suggests the `country_code` parameter and English names

### Rationale

- The country code is the only unambiguous filter; the comma qualifier stays available for regions and for English country names
- A separate region parameter would add no precision: it would only move the comma from the user to the adapter
- Returning the resolved name, region and country code lets the caller detect a wrong match (`ZA` instead of `US`, `AR` for `Londres`, `London` for `Lond`)
- Grouping them in a value object keeps the requested text (`location`) and the place found (`resolved_location`) apart, and names them as a pair
- No query language works for every input, so English is kept for consistency with the rest of the API
- The country code is stable across languages; country names are not
- The location text stays opaque to the domain: the domain knows what a country is, which is part of the problem, not a detail of one provider

### Consequences

**Positive:**

- Ambiguous names can be resolved precisely (`Pamplona` with `ES`, `Atlantis, Maryland` with `US`)
- Responses state where the data comes from
- All changes are backward compatible: new input is optional and new response fields are additive

**Negative:**

- The port signature changes, so every adapter must accept the country code. Adapters that use the shared geocoding service get the filter for free; how an adapter handles a provider without country filtering (filter the results itself, raise an explicit error, or ignore it and flag it in the response) is decided when such a provider is added
- The geocoding cache and the future weather cache ([ADR-014](#adr-014-cache-application-decorator-pattern)) must include the country code in their keys
- The comma qualifier with an ISO code is unreliable and is documented as such
- Spanish names are not recognized (`España`) or resolve to another place (`Londres`) while queries are in English

### When to Revisit

If users need non-English input or output (a configurable query language), or a way to choose among several matches.

---

## ADR-028: Error Mapping in the Presentation Layer

### Status

Accepted. Amends [ADR-004](#adr-004-error-handling-strategy-layered-with-mapping) (where domain exceptions are mapped, and one new error code). Amended by [ADR-031](#adr-031-history-entries-search-by-place-found-and-retention-per-place) (history storage errors). Error names changed by [ADR-034](#adr-034-resilience-one-shared-http-client-for-retries-and-rate-limit): `WeatherProvider*` became `Provider*`.

### Context

ADR-004 maps domain exceptions to error codes in the application layer and leaves only formatting to the presentation layer. Building the first endpoint (`GET /weather/current`) showed three problems:

- The HTTP status is an interface concern, so the API still needs a second table from error code to status: two mappings for one error
- The use case would catch domain exceptions only to raise them again with a code, adding no logic
- `EXTERNAL_API_ERROR` covered rate limiting too, so a client could not tell "the provider is down" from "too many requests, wait", which call for different reactions

### Decision

- **Location:** the application layer lets domain exceptions propagate. A single presentation module maps each exception to an error code, shared by the API, the CLI and the web dashboard. Each interface adds only its own rendering: HTTP status and JSON body for the API, message and exit code for the CLI, HTML message for the web dashboard
- **New code:** `RATE_LIMITED`, for `WeatherProviderRateLimitError`
- **Fallback:** any exception without a mapping becomes `INTERNAL_ERROR`, and a test checks that every domain exception has an explicit mapping
- **Messages:** `INVALID_INPUT` names the parameter that failed and what is expected. `LOCATION_NOT_FOUND` may echo the requested location. Provider and internal errors use generic messages; the details go only to the logs

API mapping:

| Source                                                                               | Code                 | HTTP |
| ------------------------------------------------------------------------------------ | -------------------- | ---- |
| Request validation (missing, blank or too long `location`, malformed `country_code`) | `INVALID_INPUT`      | 400  |
| `LocationNotFoundError`                                                              | `LOCATION_NOT_FOUND` | 404  |
| `WeatherProviderRateLimitError`                                                      | `RATE_LIMITED`       | 503  |
| `WeatherProviderUnavailableError`                                                    | `EXTERNAL_API_ERROR` | 503  |
| `WeatherProviderInvalidResponseError`                                                | `EXTERNAL_API_ERROR` | 502  |
| `WeatherProviderInvalidRequestError`                                                 | `INTERNAL_ERROR`     | 500  |
| Any other exception                                                                  | `INTERNAL_ERROR`     | 500  |

### Rationale

- One table for all interfaces keeps the error experience consistent, which was the goal of ADR-004
- The use case stays a thin orchestrator, and its tests do not change
- Request validation returns 400 instead of FastAPI's 422, so every error response has the same shape
- Rate limiting returns 503, not 429: the quota belongs to the provider and is shared by every client of the service, so the client receiving the error may not have caused it. The `RATE_LIMITED` code tells it to slow down and retry later
- No `Retry-After` header: the provider limits per minute, hour and day, and its 429 response does not say which limit was hit
- `WeatherProviderInvalidRequestError` returns 500, not 502: the service builds the request, so a rejection means a bug or a misconfigured URL on our side, and retrying will not help
- Timeouts return 503, not 504: the domain exception does not tell a timeout from a 5xx response, and the client reacts the same way to both

### Consequences

**Positive:**

- A single place to read and test how every error reaches the client
- Clients can tell input errors, missing locations, rate limiting, provider failures and internal errors apart

**Negative:**

- The presentation layer depends on every domain exception, so a new exception needs a new mapping (the test catches a missing one)
- Unknown routes and disallowed methods keep FastAPI's own `{"detail": ...}` shape, because they are not domain errors

### When to Revisit

When the service limits each client separately (then 429 with `RATE_LIMITED`), when the rate limiter of ADR-021 knows how long to wait (then `Retry-After`), or if the taxonomy outgrows the threshold of ADR-004.

---

## ADR-029: Daily Forecast: Local Days, Two-Part Model and Day Range

### Status

Accepted. Amended by [ADR-030](#adr-030-forecast-days-without-data-left-out) (days the provider has no data for).

### Context

The forecast (`GET /weather/forecast`, `weather forecast`) returns one entry per day. Checks against the real Open-Meteo forecast API on 2026-12-06 ([documentation](https://open-meteo.com/en/docs), read the same day):

- `forecast_days` accepts 0 to 16 (7 by default); 17 returns 400 "Allowed range 0 to 16"
- Daily variables require `timezone`; with `timezone=auto`, days follow the location's local time
- `daily.time` lists dates as `YYYY-MM-DD`, starting today in that timezone, with one parallel list per variable

Three choices were open: where a day starts and ends, how the domain models a multi-day forecast, and which day counts the service accepts.

### Decision

- **Days:** the first day is today and every date is a calendar day in the location's local time (`timezone=auto`), not in UTC or in the server's timezone
- **Model:** `ForecastData(location, resolved_location, daily_forecasts)` holds the location once, and `DailyForecast(date, min_temperature, max_temperature, avg_temperature)` holds each day. The adapter pairs Open-Meteo's parallel lists into one `DailyForecast` per day and rejects lists of different lengths
- **Range:** 1 to 16 days, 5 by default. The port requires `days`; the default and the range belong to the presentation layer, shared by the API and the CLI. A non-integer and an out-of-range value get the same `INVALID_INPUT` message
- **Response:** the API echoes the domain names, as in the current weather response:

  ```json
  {
    "location": "London",
    "resolved_location": {"name": "London", "region": "England", "country_code": "GB"},
    "daily_forecasts": [
      {"date": "2026-12-06", "min_temperature": 3.2, "max_temperature": 12.6, "avg_temperature": 7.7}
    ]
  }
  ```

### Rationale

- A day in the location's time is what a user means by "tomorrow in London"; a UTC day would mix two local days far from Greenwich
- Storing the location once makes it impossible for two days of one forecast to belong to different places
- Open-Meteo's own limit is the honest upper bound; 0 is excluded because an empty forecast answers nothing
- One validation rule for every interface keeps the API and the CLI consistent, as with `location` and `country_code`
- Reusing the domain names and `resolved_location` keeps one vocabulary from the domain to the response

### Consequences

**Positive:**

- Dates mean the same for every location and do not depend on where the server runs
- The response shape matches `/weather/current`

**Negative:**

- "Today" depends on the location: near midnight, two locations may start on different dates
- A provider with a lower day limit would need the range moved or checked per provider
- The forecast cache ([ADR-014](#adr-014-cache-application-decorator-pattern)) must key on `days` as well as location and country code

### When to Revisit

If a second provider with a different day range is added, or if users need hourly forecasts or a start date other than today.

---

## ADR-030: Forecast Days Without Data Left Out

### Status

Accepted. Amends [ADR-029](#adr-029-daily-forecast-local-days-two-part-model-and-day-range). Since 2026-12-06 the cut is no longer silent in the CLI, which notes it on stderr, nor in the logs; the API response still does not say it.

### Context

ADR-029 lets the adapter reject any `null` in Open-Meteo's daily lists. Calls to the real API on 2026-12-06 with `forecast_days=16` and `timezone=auto` showed that the last local day comes with its date and every value `null` for Honolulu, Anchorage, Pago Pago, Los Angeles and Kiritimati, but not for Pamplona, Tokyo or New York: that day reaches past the forecast model's horizon. Rejecting it made every 16-day forecast for those places fail with `EXTERNAL_API_ERROR`.

### Decision

The adapter leaves out the last days whose minimum, maximum and mean are all `null`, so a forecast may hold fewer days than requested. Any other `null`, a partial day or an empty day before a day with data, is still a malformed response, and so is a forecast left with no day at all.

### Rationale

- A day the provider cannot forecast yet is missing data, not a broken response; failing the other fifteen days helps nobody
- Only trailing, fully empty days match the cause (the model's horizon), so the check stays strict for everything else
- Returning fewer days keeps every value a real number: no `null` reaches the domain, the API or the CLI table

### Consequences

**Positive:**

- 16-day forecasts work for every location
- The response shape and the domain model do not change

**Negative:**

- A caller cannot assume that `daily_forecasts` has exactly `days` entries
- The cut is silent: the response does not say why a day is missing

### When to Revisit

If users need to know that a day was dropped, or if a provider marks missing values differently.

---

## ADR-031: History: Entries, Search by Place Found and Retention per Place

### Status

Accepted. Amends [ADR-028](#adr-028-error-mapping-in-the-presentation-layer) (one more domain exception to map). Amended by [ADR-033](#adr-033-history-saving-each-query-in-its-use-case) (only a storage error leaves the query standing, and how the user is told). Builds on [ADR-011](#adr-011-database-access-repository-pattern): the repository interface returns domain entities.

### Context

The scope asks for the last 10 queries of a location, with at most 10 kept per location. But one place is asked for in different ways ("lond", "London", "Londres"), and two places can share a name (London in England and London in Ontario). A history keyed by the text typed would split one place into several histories. Looking the place up in the geocoding service first would add a network call to read a local table.

### Decision

- **Entry:** `HistoryEntry` holds when the query was made (`queried_at`, in UTC) and what it returned (`result`, a `WeatherData` or a `ForecastData`). The location as requested and the place found are already in the result, so the entry does not repeat them and cannot contradict them. The kind of query is the kind of result, and forecasts are kept as well as current weather
- **Search:** `get_last(location, country_code=None)` matches the text, ignoring case as `str.casefold()` does ("ZÜRICH" equals "Zürich" and "ß" equals "ss"), with the location as requested or with the name of the place found. Every repository folds the texts with `casefold()` in Python, not with the case rules of its database, so all of them match the same texts. It then returns every entry of the places that matched, most recent first; of two entries with the same `queried_at`, the one saved last comes first. So "lond" also brings what was asked as "london" if "lond" once found London, and a place "lond" never found is left out. A `country_code` keeps only the places of that country. When nothing matches the result is empty, not an error. The geocoding service is not called
- **Retention:** at most 10 entries per place found (name, region and country code), not per text typed. Saving one more drops the oldest by `queried_at`, even if it is the entry just saved, and of two entries with the same `queried_at` the one saved first is the older
- **Errors:** `HistoryStorageError` is a domain error, not a provider error, and the infrastructure raises it when the history cannot be saved or read
  - **Reading** (`get_last`): it maps to `INTERNAL_ERROR` (500 in the API, exit code 1 in the CLI) with the generic message, and the details go only to the logs
  - **Saving after a successful query:** the query still succeeds. The service logs the failure and returns the weather with a notice that it was not saved, so the user knows why it will be missing from the history. The history never takes down the main query

### Rationale

- The history of a place is everything asked about it, however it was typed: the user expects "London" to show what "lond" found
- Comparing text with names already stored needs no network call, and the domain keeps treating the location as opaque text
- Matching also the text as requested covers names the provider spells differently ("Londres", "Atlantis, Maryland"), which would never equal the resolved name
- Widening by place, not by name, keeps the two Londons apart unless the text led to both
- Counting the limit per place keeps one busy place from pushing out the entries of another
- Dropping by `queried_at` matches the order the entries are returned in: what is dropped is what would be listed last
- Breaking ties by the order saved fixes that order in the contract, so it never depends on how a database sorts equal values
- Repeating the location inside the entry would allow an entry whose location and result disagree
- A failure in a secondary feature should not hide a result the user already has

### Consequences

**Positive:**

- One history per place, however it was asked for, with no network call to read it
- The same contract fits any repository: the in-memory fake and the SQLite one run the same tests
- A storage failure never reaches the user with its details

**Negative:**

- A text only finds a place if it was used to ask for it, or if it equals the name the provider gave: "Londres" shows nothing if London was only asked for as "London"
- A query can return more than 10 entries when the text leads to several places
- Reading the location of an entry goes through its result (`entry.result.location`)

### When to Revisit

If users look for places by names that were never asked for (then aliases or a places table), or if the history grows beyond what a scan per query can serve.

---

## ADR-032: History Storage: One SQLite Table Through SQLAlchemy

### Status

Accepted. Builds on [ADR-010](#adr-010-local-persistence-sqlite-vs-postgresql) (SQLite), [ADR-012](#adr-012-domain-vs-orm-separate-models) (storage records apart from the domain models) and [ADR-031](#adr-031-history-entries-search-by-place-found-and-retention-per-place) (what the history keeps and how it is searched).

### Context

ADR-031 says what an entry holds and how the history is searched, not how SQLite keeps it. A result comes in two shapes: the current weather, and a forecast with one row of temperatures per day. The history is a secondary feature, which must never take down the main query. The project already lists SQLAlchemy async and aiosqlite in its stack.

### Decision

- **Access:** SQLAlchemy 2.0+ async, with aiosqlite as its driver (`sqlite+aiosqlite`). `HistoryRecord`, in the infrastructure, describes the table; the repository turns records into `HistoryEntry` and back, and never hands a record out
- **Table:** one table, `history_entries`, with a column only for what a query searches, groups or sorts by: `id` (grows with every entry saved and breaks ties), `queried_at`, `location_folded` and `resolved_name_folded` (folded with `casefold()` in Python), and `resolved_name`, `resolved_region` and `resolved_country_code`. The result is kept whole as JSON, with `result_type` (`current` or `forecast`) saying which model to read it back as. Datetimes are stored in UTC and come back aware. Places are compared with `IS`, not `=`, because a place may lack its region or its country
- **Location:** `HISTORY_DATABASE_PATH`, `data/history.db` by default, relative to the working directory like the `.env` file. In Docker it points into the data volume
- **Creation:** the engine is built in `bootstrap()` and opens no connection; `Container.aclose()` disposes of it. The repository creates the folder, the file and the table the first time it is used, and logs at INFO when it creates the file
- **Retention:** the entries beyond the limit are dropped in the same transaction as the save
- **Migrations:** none yet

### Rationale

- SQLAlchemy is already the project's ORM (ADR-002, ADR-012) and builds parameterized queries; aiosqlite keeps every call async
- Columns only for what SQL uses keep one table and simple queries: the rest of a result is only ever read whole
- The folded copies serve the search, which ignores case (ADR-031); the exact columns serve the grouping, so two places that fold alike ("Gießen" and "Giessen") stay apart, as in the fake
- A path relative to the working directory follows the same rule as the `.env` file: one rule for where the application keeps its files
- Creating the database on first use means a path that cannot be written only breaks the history, never the start up (ADR-031)
- Dropping in the same transaction never leaves more entries than the limit for a reader to see

### Consequences

**Positive:**

- The SQLite repository passes the same contract tests as the in-memory fake
- The application starts whatever the state of the history file
- One table, easy to inspect with any SQLite tool

**Negative:**

- Temperatures and forecast days cannot be queried with SQL
- Like the `.env` file, the history depends on the folder the application starts from
- Until there are migrations, a schema change needs its own handling of existing files
- The first call of a run does extra work (logged when it creates the file)

### When to Revisit

When the schema changes and there is real data to keep (then migrations, with Alembic); if analytics need to query the results (then columns or a table for them); or if the history moves to a server database.

---

## ADR-033: History: Saving Each Query in Its Use Case

### Status

Accepted. Amends [ADR-031](#adr-031-history-entries-search-by-place-found-and-retention-per-place) (only a storage error leaves the query standing, and how the user is told). Builds on [ADR-022](#adr-022-dependency-injection-strategy-composition-root-manual-di) (the clock is built in the composition root, like every dependency).

### Context

ADR-031 says that a query that succeeds is saved to the history, and that a failure to save never takes down the query: the user gets the weather with a notice. It does not say where the query is saved, how the notice reaches the API and the CLI, which time is recorded, or which failures count as a failure to save.

### Decision

- **Where:** `GetCurrentWeatherService` and `GetForecastWeatherService` save a `HistoryEntry` after the provider returns. A query the provider fails is not saved. The presentation never sees the repository
- **Outcome:** `execute` returns a `QueryOutcome[T]`, a frozen generic dataclass in the application layer with `result` (the `WeatherData` or `ForecastData`) and `saved` (whether the entry was saved). The domain models do not change
- **API:** `/weather/current` and `/weather/forecast` always include `saved_to_history` (`true` or `false`), with status 200 either way
- **CLI:** the command prints the weather and exits with code 0. When the query was not saved, it adds `Note: this query could not be saved to the history.` on stderr (in the forecast, after the note on missing days)
- **Time:** `queried_at` comes from an injected clock (`Callable[[], datetime]`, aware and in UTC), read just before the provider call. `bootstrap()` builds one clock for both services; tests pass their own
- **Failures:** the service catches only `HistoryStorageError`. It logs it at WARNING on one line with the type and message of its root cause (followed through `__cause__`), without the traceback. Any other exception from the repository propagates, and the query ends in `INTERNAL_ERROR`
- **Reading:** `GetQueryHistoryService` returns the entries as one tuple, most recent first, current weather and forecasts mixed. Each interface groups them by place as it needs

### Rationale

- Saving is part of asking for the weather: done in the use case, the API, the CLI and the future dashboard all save the same way
- Whether a query was saved describes this call, not the weather, so it travels next to the result instead of inside it; one generic type serves both queries
- A field that is always there gives clients one shape to read: a missing field could mean "not saved" or "older version"
- The note goes to stderr so stdout keeps only the weather, for anyone who pipes it
- Reading the clock before the call records when the user asked, not when the provider answered; an injected clock makes that time testable without patching the system clock
- ADR-031 protects the query from the history failing as storage: a full disk or a file that cannot be written, which the user can do nothing about. Any other exception is a bug in the code, not a failure of the history: caught, it would turn into a warning behind a 200 and leave the history broken without anyone noticing. So letting it through does not contradict ADR-031
- In the CLI the logs share the terminal with a command that worked: a traceback (about 30 lines) would bury the result. The root cause (for example `OperationalError: unable to open database file`) already says what to fix; the rest of the traceback goes through SQLAlchemy and adds nothing a user can act on (corrected on 2026-12-19: this reason said the SQL statement and its values do not belong in the logs, but the logs are for whoever runs the service, and they already hold the location asked for)
- The history service returns data, not a layout: grouping by place is a presentation choice

### Consequences

**Positive:**

- Every interface saves and reports in the same way
- A storage failure reaches the user as a notice and the logs as one readable line, never as an error
- Tests fix the time with a plain function, without freezing the clock

**Negative:**

- The save step is repeated in the two services (it is extracted when a third use case saves queries)
- Every caller of `execute` reads the weather through `outcome.result`
- The warning has no traceback: to see the whole chain, the failure has to be reproduced
- A client that ignores `saved_to_history` will not know why a query is missing from the history

### When to Revisit

When a third use case saves queries (then extract the save step); if saving slows the response down enough to notice (then save after answering); or if a client needs to know why a query was not saved.

---

## ADR-034: Resilience: One Shared HTTP Client for Retries and Rate Limit

### Status

Accepted. Amends [ADR-009](#adr-009-retry-tenacity-with-exponential-backoff) (what the retry setting counts, its default, and HTTP 429) and [ADR-021](#adr-021-rate-limiting-strategy-global-quota-protection) (where the limiter lives, which error it raises, and which windows it counts).

### Context

ADR-009 puts the retries in the HTTP client and ADR-021 puts the rate limiter there too, but until v0.5.0 each of the two services that call Open-Meteo, the weather adapter and the geocoding service, sent its own requests and translated failures into domain errors on its own, with the same code twice. Neither ADR says how both reach one client, what `RETRY_MAX_ATTEMPTS` counts, whether a 429 is retried, or how the limiter relates to the error the provider's own 429 already raises. ADR-021 names a `ProviderQuotaExceededError` that was never created: the 429 became `WeatherProviderRateLimitError` (`RATE_LIMITED`) in ADR-028. Open-Meteo also limits per hour, day and month, not only per minute.

### Decision

- **One client:** `HttpClient`, in `infrastructure/http/`, sends every outbound GET and returns the decoded JSON body. `bootstrap()` builds one instance over the shared `httpx` client and gives it to both services, which keep only their URL, parameters and parsing. The error translation moves there from the services, with the same messages, each starting with the API name ("Weather API", "Geocoding API")
- **Retries:** with tenacity, only for transient failures, the ones that become `ProviderUnavailableError`: transport errors (including timeouts) and 5xx. Not for any other 4xx, HTTP 429, a redirect or a body that is not JSON. `RETRY_MAX_ATTEMPTS` counts the retries after the first attempt (0 disables them), defaults to 2 and allows at most 5; the wait starts at `RETRY_INITIAL_WAIT_SECONDS` (at most 10 s) and doubles, never above 10 s. Values above either maximum fail at startup. When they run out, the last domain error is raised. Each retry logs one warning line with the wait, the attempt and the reason
- **Rate limit:** a fixed one-minute window counting `RATE_LIMIT_RPM` requests, shared by both APIs. Every attempt asks it first, retries included. A full window raises `ProviderRateLimitError` with no request ("… not called: local rate limit of N requests per minute reached"), which is not retried. It counts only the minute
- **Names:** the provider errors are renamed from `WeatherProvider*` to `Provider*` (`ProviderError`, `ProviderUnavailableError`, `ProviderRateLimitError`, `ProviderInvalidRequestError`, `ProviderInvalidResponseError`); `WeatherProviderPort` keeps its name

### Rationale

- One client writes the translation, the retries and the limit once, and makes every call through it, the geocoding included, which ADR-009 already asked for ("all outbound calls"). It also leaves `httpx` out of the services, which makes a later move to another HTTP library smaller
- A 4xx or an invalid response would fail the same way again. A 429 from Open-Meteo carries no `Retry-After` and does not say which limit was hit: retrying after a second or two would fail again if it is the hourly or daily one, and spend more quota
- Two retries, three attempts in all: a provider that answers fast with an error costs about 3 s, one that hangs at least 33 s (the 10 s timeout applies to each phase of an attempt, connecting and reading among them, so one attempt can take longer), against 7 s and 47 s with three. Most transient failures clear on the first retry, and a user at the terminal or behind the API gives up long before 47 s
- The maxima stop a setting from making the user wait without end: past 5 retries a user only waits longer, and a doubling wait with no cap grows past an hour by the twelfth retry. An initial wait above the cap would be cut down without notice, so it fails at startup instead
- Each attempt is a real call, so it counts against the limit; a limit hit in the middle of the retries ends the call there instead of waiting
- For the user, our limit and the provider's 429 mean the same thing, "too many requests, wait": one error and one code (`RATE_LIMITED`) serve both, and the message tells the logs which one it was. No new exception means no new row in the error tables of the API and the CLI
- Not every provider limits per hour, day or month, while a limit per minute fits almost all of them. With fewer than 100 queries a day expected, only a bug could reach the hourly or daily limit, and then Open-Meteo's 429 gives the user the same answer our limiter would
- For the domain, the geocoding is a step inside the provider, so its failures are provider failures; `WeatherProvider*` named only one of the two APIs that raise them

### Consequences

**Positive:**

- The services lost their duplicated request code; a new API gets retries and the limit by using the client
- Transient failures no longer reach the user at the first attempt
- A burst of queries cannot spend Open-Meteo's quota faster than the configured minute rate

**Negative:**

- A query against a provider that hangs can take half a minute or more before it fails
- The limiter is per process: several workers would each have their own (ADR-021 already says so)
- Reaching Open-Meteo's hourly or daily limit is only seen through its 429, after the call
- tenacity waits before each retry and the limiter is asked inside the attempt, so a retry the limit stops still waits first (1 or 2 s with the defaults); at 250 requests per minute this is rare enough to leave

### When to Revisit

If a provider sends `Retry-After` or its 429 names the limit (then wait and retry it); if the hourly or daily limits start to be reached in normal use (then count them too); or with several workers (then a shared limiter).

---

## ADR-035: Weather Cache: Exact Key and No Expired Data When the Provider Fails

### Status

Accepted. Clarifies [ADR-013](#adr-013-cache-type-in-memory-cache-vs-external-cache) (what the weather cache does when the provider fails) and amends [ADR-015](#adr-015-cache-eviction-strategy-fifo--ttl) (each cache has its own maximum size).

### Context

ADR-013 and ADR-014 fix the weather cache as a decorator over `WeatherProviderPort` with a 5-minute TTL, and ADR-015 bounds it with FIFO eviction. Three things were left open. The project scope asks to "return cached data if available" when the provider is down, which contradicts the TTL: an entry that has expired is no longer valid, and ADR-009 raises an exception once the retries run out. The key says it depends only on the arguments, but not whether the location is normalized the way the geocoding cache does. And both caches shared one `CACHE_MAX_SIZE`, although one holds coordinates and the other whole answers.

### Decision

- **Class and key:** `CachedWeatherProvider`, in `infrastructure/weather_providers/`, implements `WeatherProviderPort` over any other implementation. The key is the kind of query (current weather or forecast) plus the arguments of the call: location, country code and, for a forecast, the number of days. The location is used exactly as typed
- **Expiry and size:** an entry is valid for `CACHE_TTL_WEATHER_SECONDS` (5 minutes by default; 0 turns the cache off). When the cache is full, the oldest entry goes (FIFO). Refreshing an expired entry puts it at the end
- **One size per cache:** `CACHE_MAX_SIZE_WEATHER` and `CACHE_MAX_SIZE_GEOCODING`, 100 each, at least 1. `CACHE_MAX_SIZE` no longer exists, with no alias: until now it only sized the geocoding cache. A `.env` that still sets it stops the startup with an error that names it ([ADR-036](#adr-036-configuration-unknown-variables-in-the-env-file-stop-the-startup)); set as a system environment variable, it is ignored. The changelog announces it as a breaking configuration change
- **Failures:** an error from the provider reaches the caller unchanged and is never cached
- **No fallback to expired data:** if the provider fails, the cache does not answer with an entry past its TTL. The only cached data served is data still within its TTL

### Rationale

- The answer carries the location back exactly as it was asked ("Lond", " London"). If the key ignored case or spaces, a request for " London" could receive an answer saying "london". The geocoding cache can normalize because its value, the coordinates, does not carry the text. Two spellings cost one more weather request and no more geocoding requests
- Serving expired data needs entries kept past their TTL, a way to tell the caller that the data is old (a new field in the answers of the API and the CLI, as `saved_to_history` was) and a change to ADR-013 and ADR-009. Transient failures are already covered by the retries of ADR-034. The weather of 5 minutes ago is the only data that could be served, so an outage of more than a few minutes would not be covered either
- A cache that holds a failure would repeat, for the whole TTL, an error that may last a second
- Coordinates (a pair of numbers, seven days) and whole answers (five minutes) do not need the same number of entries

### Consequences

**Positive:**

- The cache cannot return data of another spelling or another kind of query
- The behavior has a single rule: valid data is served, anything else goes to the provider
- Each cache can be sized on its own

**Negative:**

- While Open-Meteo is down, even a query answered one second before its TTL ended fails
- The same place typed two ways occupies two entries
- A `.env` with `CACHE_MAX_SIZE` stops the startup until the old name is removed. Set as a system environment variable, it is silently ignored and the geocoding cache goes back to 100 entries
- The cache is per process and lost on restart (ADR-013)
- Two simultaneous requests for the same missing key both reach the provider
- For up to the TTL after local midnight, a cached forecast still starts on the day before: the cache does not know the location's time zone

### When to Revisit

If outages of the provider become frequent and showing old data is better than an error (then keep expired entries and flag them in the answer); if requests for the same key start to arrive together (then share the request in flight); or with several workers (then an external cache, as ADR-013 says).

---

## ADR-036: Configuration: Unknown Variables in the .env File Stop the Startup

### Status

Accepted. Amends [ADR-016](#adr-016-configuration-management-pydantic-settings) (what happens to a variable the settings do not know).

### Context

`Settings` read the `.env` file and the system environment with `extra="ignore"`: a name it did not know was dropped without a word. When ADR-035 replaced `CACHE_MAX_SIZE` with one size per cache, a `.env` that still set the old name kept starting, with the geocoding cache back to its default size and nothing to say why. A misspelled name (`LOG_LEVL=DEBUG`) had the same fate.

### Decision

- **The .env file:** a name that is not a setting stops the startup with a configuration error that names it (`extra="forbid"`)
- **The system environment:** an unknown variable is ignored. pydantic-settings reads from it only the names it knows, whatever `extra` says
- **The .env file is the application's own:** it holds only its settings. A tool that needs its own variables, such as Docker Compose, gets its own file

### Rationale

- Failing fast at startup is cheaper than a setting that silently does nothing: the error names the variable to remove or rename
- The system environment holds every other program's variables (`PATH`, `HOME`...), so rejecting unknown names there is not possible. Finding a renamed variable in it would need a list of old names read from `os.environ` by hand, outside the settings
- A renamed setting needs no alias: the error already says what to change

### Consequences

**Positive:**

- A renamed or misspelled variable in the `.env` file cannot be ignored
- No list of old names to maintain

**Negative:**

- An old or misspelled name set as a system environment variable is still ignored
- The `.env` file cannot be shared with another tool's variables
- A `.env` written for an older version can stop the startup after an upgrade until the old names are removed

### When to Revisit

If the application has to read a `.env` file shared with other tools, or if a renamed setting set in the system environment causes a real problem (then check a list of old names at startup).

---

## ADR-037: Entry Points Hand the Composition Root to the Interfaces

### Status

Accepted. Amends [ADR-022](#adr-022-dependency-injection-strategy-composition-root-manual-di) (where the composition root lives and who calls it) and [ADR-023](#adr-023-module-organization--naming-convention) (the dependencies of the presentation layer).

### Context

ADR-022 places the composition root in `main.py` and a CLI bootstrap module, and ADR-023 forbids presentation to depend on infrastructure. In the code, `bootstrap.py` built the container, but the FastAPI app factory and the CLI imported it and called it themselves. `bootstrap.py` imports every infrastructure module, and its `Container` exposes the HTTP client and the database engine, so presentation reached the infrastructure through it. Presentation also imports `config` (settings, limits and constants), which ADR-023's dependency table does not mention.

### Decision

- **Composition root:** `bootstrap.py` builds the container. Two entry points, outside the layers, start the program and are the only modules that import it: `main.py` creates the API with `create_app(bootstrap)`, and `__main__.py` runs the `weather` command with `cli(obj=bootstrap)`
- **What presentation receives:** a function that builds the use cases. The API calls it at startup; the CLI calls it for each command, after its arguments are validated, so a rejected command never opens the HTTP client
- **What presentation knows:** a `UseCases` protocol of its own, with the three use cases and `aclose()`. The `Container` satisfies it without naming it
- **Guard:** a test fails if any presentation module imports `bootstrap` or the infrastructure
- **`config` is cross-cutting:** every layer except the domain may import it

### Rationale

- The module that builds everything (the "Main" component of Clean Architecture) is the only one that may know every layer. Placing it in the entry points keeps the rule of ADR-023 without an exception
- Tests already handed the CLI a double through Click's `obj`. Making the function the only way in removes the second path, a fallback to `bootstrap()` inside the command
- Settings and constants carry no behavior and no I/O, so depending on them does not tie a layer to infrastructure. Keeping them out of the domain keeps it free of configuration

### Consequences

**Positive:**

- Presentation depends only on application, domain and `config`, and a test keeps it so, also for the web dashboard
- Tests build the app or the CLI with a double or with `bootstrap` and other settings, through the same parameter

**Negative:**

- `create_app` and every CLI command need the function: there is no default
- The `weather` script points to `__main__.py`, not to the CLI module

### When to Revisit

If a third kind of entry point needs a different graph (then give it its own builder), or if `config` starts to hold behavior.

---

## ADR-038: Module Layout as Built

### Status

Accepted. Amends [ADR-023](#adr-023-module-organization--naming-convention) (the directory tree) and [ADR-003](#adr-003-data-validation-pydantic-v2) (where input rules live).

### Context

ADR-023 drew the tree before the code existed: `infrastructure/cache/`, `infrastructure/persistence/` and `presentation/cli/commands/`. The code grew differently, and the README sends readers to ADR-023 for the layout. ADR-035 already placed the weather cache next to the provider it wraps. ADR-003 chose Pydantic for all validation, but the CLI has no Pydantic models to validate with.

### Decision

- **`infrastructure/history/`**, not `persistence/`: infrastructure folders are named after what they hold (`geocoding/`, `http/`, `weather_providers/`, `history/`), not after the technique
- **Caches next to what they cache:** the weather cache in `weather_providers/` (ADR-035) and the geocoding cache inside the geocoding service. No `cache/` folder
- **The CLI in one module**, `presentation/cli/main.py`, while it fits: its three commands share validation, error handling and closing
- **Input rules as plain functions** in `presentation/validation.py`, shared by the API, the CLI and the web dashboard. Pydantic stays at the boundaries that have models: API schemas, settings and payloads

### Rationale

- A folder named after its content says where a new file goes; `persistence/` would have held one repository
- Splitting three small commands into a package adds imports and no clarity (YAGNI)
- One set of rules for every interface keeps the same input from being accepted by one and rejected by another

### Consequences

**Positive:**

- The tree in the README matches the code, and the rule for new folders is written down

**Negative:**

- `cli/main.py` will have to be split if the CLI grows well beyond its three commands

### When to Revisit

If the CLI gets more commands or subgroups (then `cli/commands/`), or if a second kind of storage appears (then group the storage adapters).

---

## ADR-039: Testing: SQLite on a File, and the Smoke Tests

### Status

Accepted. Amends [ADR-020](#adr-020-testing-strategy-layered-testing-approach) (the test database and what the smoke tests check).

### Context

ADR-020 runs the persistence tests on an in-memory SQLite database and has the smoke tests check that the app can be created with its complete dependency graph. In phase 11.2 the repository started to create its folder, file and table on first use, which an in-memory database cannot show. Building the graph opens the HTTP client and the database engine, which the smoke tests should not do.

### Decision

- **SQLite tests use a file in `tmp_path`**, never `:memory:`, so they check that the file is created on first use and that data survives a new engine
- **Smoke tests stay minimal:** the CLI script starts and the app is created, without running its lifespan. The full graph is built by the lifespan and bootstrap tests
- **Smoke tests run once**, as the first and fastest phase of `make ci` and CI, and are left out of the integration phase

### Rationale

- An in-memory database disappears with its connection: the behaviors that matter for a file on disk cannot be tested on it
- `tmp_path` keeps every test isolated and leaves nothing behind
- A smoke test that built the graph would fail for reasons the bootstrap tests already report better

### Consequences

**Positive:**

- The tests cover what users meet: a missing folder, a new file, data kept between runs

**Negative:**

- File-based tests are slightly slower than in-memory ones

### When to Revisit

If the history moves to another database (then test against that engine).

---

# QUICK REFERENCE

## Technology Stack

| Layer               | Technology              | Decision Reference |
| ------------------- | ----------------------- | ------------------ |
| **Language**        | Python 3.12+            | Non-decision       |
| **Package Manager** | `uv`                    | Non-decision       |
| **Linting**         | `ruff`                  | Non-decision       |
| **Type Checking**   | mypy                    | Non-decision       |
| **Web Framework**   | FastAPI                 | [ADR-002](#adr-002-async-strategy-async-throughout-vs-mixed-syncasync) |
| **Validation**      | Pydantic v2             | [ADR-003](#adr-003-data-validation-pydantic-v2) |
| **Error Handling**  | Layered exceptions      | [ADR-004](#adr-004-error-handling-strategy-layered-with-mapping) |
| **Configuration**   | Pydantic Settings       | [ADR-016](#adr-016-configuration-management-pydantic-settings), [ADR-036](#adr-036-configuration-unknown-variables-in-the-env-file-stop-the-startup) |
| **HTTP Client**     | HTTPX                   | [ADR-008](#adr-008-http-client-httpx-async-vs-requests) |
| **Retry Logic**     | tenacity                | [ADR-009](#adr-009-retry-tenacity-with-exponential-backoff), [ADR-034](#adr-034-resilience-one-shared-http-client-for-retries-and-rate-limit) |
| **Database**        | SQLite + aiosqlite      | [ADR-010](#adr-010-local-persistence-sqlite-vs-postgresql), [ADR-032](#adr-032-history-storage-one-sqlite-table-through-sqlalchemy) |
| **ORM**             | SQLAlchemy 2.0+ (async) | [ADR-002](#adr-002-async-strategy-async-throughout-vs-mixed-syncasync) |
| **Cache Strategy**  | In-memory dict + TTL    | [ADR-013](#adr-013-cache-type-in-memory-cache-vs-external-cache), [ADR-015](#adr-015-cache-eviction-strategy-fifo--ttl), [ADR-035](#adr-035-weather-cache-exact-key-and-no-expired-data-when-the-provider-fails) |
| **Rate Limiting**   | In-memory fixed window  | [ADR-021](#adr-021-rate-limiting-strategy-global-quota-protection), [ADR-034](#adr-034-resilience-one-shared-http-client-for-retries-and-rate-limit) |
| **Logging**         | Python `logging` module | [ADR-017](#adr-017-logging-standard-library-logging-vs-structlog) |
| **CLI Framework**   | Click                   | [ADR-018](#adr-018-cli-framework-click-vs-typer) |
| **Web Dashboard**   | Jinja2 + HTMX, Chart.js | [ADR-025](#adr-025-web-dashboard-server-rendered-templates-jinja2--htmx) |
| **Testing**         | pytest ecosystem        | [ADR-020](#adr-020-testing-strategy-layered-testing-approach) |
| **Container**       | Docker + Docker Compose | [ADR-026](#adr-026-containerization-docker-with-docker-compose) |

---

## Metrics That Trigger Revisits

| Metric                 | Threshold            | ADRs Affected |
| ---------------------- | -------------------- | ------------- |
| Daily Active Users     | >1000                | [ADR-010](#adr-010-local-persistence-sqlite-vs-postgresql) (PostgreSQL) |
| Cache Miss Rate        | >10% due to eviction | [ADR-015](#adr-015-cache-eviction-strategy-fifo--ttl) (eviction strategy) |
| Write Contention       | >50 writes/second    | [ADR-010](#adr-010-local-persistence-sqlite-vs-postgresql) (PostgreSQL) |
| Memory Usage           | >100MB for cache     | [ADR-013](#adr-013-cache-type-in-memory-cache-vs-external-cache) (Redis) |
| Concurrent Instances   | >1                   | [ADR-013](#adr-013-cache-type-in-memory-cache-vs-external-cache) (Redis), [ADR-026](#adr-026-containerization-docker-with-docker-compose) (orchestration) |
| CPU-bound Work         | >50% CPU time        | [ADR-002](#adr-002-async-strategy-async-throughout-vs-mixed-syncasync) (reconsider async) |
| Persistent API Failure | >3 failures/minute   | [ADR-009](#adr-009-retry-tenacity-with-exponential-backoff) (circuit breaker pattern) |
| Test Suite Duration    | >25 seconds          | [ADR-020](#adr-020-testing-strategy-layered-testing-approach) (optimize tests) |
| Dependency Graph Size  | >25 services         | [ADR-022](#adr-022-dependency-injection-strategy-composition-root-manual-di) (consider DI container) |
| Module Size            | >20 files/module     | [ADR-023](#adr-023-module-organization--naming-convention) (restructure by feature) |

---

# CHANGELOG

| Date       | ADR     | Decision                                          | Change     |     |
| ---------- | ------- | ------------------------------------------------- | ---------- | :-: |
| 2026-04-09 | ADR-001 | Ports in domain layer                             | Accepted   | [🔗](#adr-001-ports-interfaces-location-domain-vs-application-layer) |
| 2026-04-09 | ADR-002 | Async everywhere                                  | Accepted   | [🔗](#adr-002-async-strategy-async-throughout-vs-mixed-syncasync) |
| 2026-04-09 | ADR-003 | Pydantic v2 for data validation                   | Accepted   | [🔗](#adr-003-data-validation-pydantic-v2) |
| 2026-04-09 | ADR-004 | Layered error strategy, no internal codes exposed | Accepted   | [🔗](#adr-004-error-handling-strategy-layered-with-mapping) |
| 2026-04-09 | ADR-005 | Single provider port                              | Accepted   | [🔗](#adr-005-weather-provider-port-single-port-interface) |
| 2026-04-09 | ADR-006 | Geocoding as shared infrastructure service        | Accepted   | [🔗](#adr-006-geocoding-shared-infrastructure-service) |
| 2026-04-09 | ADR-007 | Adapter pattern                                   | Accepted   | [🔗](#adr-007-weather-provider-adapter-pattern) |
| 2026-04-09 | ADR-008 | HTTPX                                             | Accepted   | [🔗](#adr-008-http-client-httpx-async-vs-requests) |
| 2026-04-09 | ADR-009 | Retry with exponential backoff (tenacity)         | Accepted   | [🔗](#adr-009-retry-tenacity-with-exponential-backoff) |
| 2026-04-09 | ADR-010 | SQLite                                            | Accepted   | [🔗](#adr-010-local-persistence-sqlite-vs-postgresql) |
| 2026-04-09 | ADR-011 | Repository pattern                                | Accepted   | [🔗](#adr-011-database-access-repository-pattern) |
| 2026-04-09 | ADR-012 | Separate domain and ORM models                    | Accepted   | [🔗](#adr-012-domain-vs-orm-separate-models) |
| 2026-04-09 | ADR-013 | In-memory cache                                   | Accepted   | [🔗](#adr-013-cache-type-in-memory-cache-vs-external-cache) |
| 2026-04-09 | ADR-014 | Decorator pattern                                 | Accepted   | [🔗](#adr-014-cache-application-decorator-pattern) |
| 2026-04-09 | ADR-015 | FIFO eviction + TTL                               | Accepted   | [🔗](#adr-015-cache-eviction-strategy-fifo--ttl) |
| 2026-04-09 | ADR-016 | Pydantic settings                                 | Accepted   | [🔗](#adr-016-configuration-management-pydantic-settings) |
| 2026-04-09 | ADR-017 | Standard logging                                  | Accepted   | [🔗](#adr-017-logging-standard-library-logging-vs-structlog) |
| 2026-04-09 | ADR-018 | Click CLI                                         | Accepted   | [🔗](#adr-018-cli-framework-click-vs-typer) |
| 2026-04-09 | ADR-019 | No Docker Initially                               | Accepted   | [🔗](#adr-019-containerization-no-docker-initially) |
| 2026-04-12 | ADR-020 | Layered testing approach                          | Accepted   | [🔗](#adr-020-testing-strategy-layered-testing-approach) |
| 2026-04-12 | ADR-021 | Global quota protection                           | Accepted   | [🔗](#adr-021-rate-limiting-strategy-global-quota-protection) |
| 2026-04-12 | ADR-022 | Composition root (manual DI)                      | Accepted   | [🔗](#adr-022-dependency-injection-strategy-composition-root-manual-di) |
| 2026-04-12 | ADR-023 | Layer-first module organization                   | Accepted   | [🔗](#adr-023-module-organization--naming-convention) |
| 2026-04-19 | ADR-024 | Open-Meteo (no API key) as MVP weather provider   | Accepted   | [🔗](#adr-024-mvp-weather-provider-selection) |
| 2026-04-19 | ADR-021 | Global quota protection                           | Amended    | [🔗](#adr-021-rate-limiting-strategy-global-quota-protection) |
| 2026-11-09 | ADR-025 | Jinja2 + HTMX web dashboard                       | Accepted   | [🔗](#adr-025-web-dashboard-server-rendered-templates-jinja2--htmx) |
| 2026-11-09 | ADR-026 | Docker + Docker Compose                           | Accepted   | [🔗](#adr-026-containerization-docker-with-docker-compose) |
| 2026-11-09 | ADR-019 | No Docker Initially                               | Superseded | [🔗](#adr-019-containerization-no-docker-initially) |
| 2026-11-09 | ADR-023 | Layer-first module organization                   | Extended   | [🔗](#adr-023-module-organization--naming-convention) |
| 2026-11-28 | ADR-027 | Country code filter + resolved location           | Accepted   | [🔗](#adr-027-location-disambiguation-country-filter-and-resolved-location) |
| 2026-11-28 | ADR-005 | Single provider port                              | Amended    | [🔗](#adr-005-weather-provider-port-single-port-interface) |
| 2026-11-28 | ADR-004 | Layered error strategy, no internal codes exposed | Amended    | [🔗](#adr-004-error-handling-strategy-layered-with-mapping) |
| 2026-11-29 | ADR-028 | Error mapping in the presentation layer           | Accepted   | [🔗](#adr-028-error-mapping-in-the-presentation-layer) |
| 2026-11-29 | ADR-004 | Layered error strategy, no internal codes exposed | Amended    | [🔗](#adr-004-error-handling-strategy-layered-with-mapping) |
| 2026-12-06 | ADR-029 | Local days, two-part model, 1-16 days             | Accepted   | [🔗](#adr-029-daily-forecast-local-days-two-part-model-and-day-range) |
| 2026-12-06 | ADR-030 | Forecast days without data left out               | Accepted   | [🔗](#adr-030-forecast-days-without-data-left-out) |
| 2026-12-06 | ADR-029 | Local days, two-part model, 1-16 days             | Amended    | [🔗](#adr-029-daily-forecast-local-days-two-part-model-and-day-range) |
| 2026-12-18 | ADR-031 | History search by place found, 10 per place       | Accepted   | [🔗](#adr-031-history-entries-search-by-place-found-and-retention-per-place) |
| 2026-12-18 | ADR-028 | Error mapping in the presentation layer           | Amended    | [🔗](#adr-028-error-mapping-in-the-presentation-layer) |
| 2026-12-19 | ADR-032 | One SQLite table for the history, result as JSON  | Accepted   | [🔗](#adr-032-history-storage-one-sqlite-table-through-sqlalchemy) |
| 2026-12-19 | ADR-012 | Separate domain and ORM models                    | Amended    | [🔗](#adr-012-domain-vs-orm-separate-models) |
| 2026-12-19 | ADR-033 | Each use case saves its query, with a saved flag  | Accepted   | [🔗](#adr-033-history-saving-each-query-in-its-use-case) |
| 2026-12-19 | ADR-031 | History search by place found, 10 per place       | Amended    | [🔗](#adr-031-history-entries-search-by-place-found-and-retention-per-place) |
| 2026-12-19 | ADR-033 | Each use case saves its query, with a saved flag  | Corrected  | [🔗](#adr-033-history-saving-each-query-in-its-use-case) |
| 2026-12-19 | ADR-034 | One shared HttpClient: retries and rate limit     | Accepted   | [🔗](#adr-034-resilience-one-shared-http-client-for-retries-and-rate-limit) |
| 2026-12-19 | ADR-009 | Retry with exponential backoff (tenacity)         | Amended    | [🔗](#adr-009-retry-tenacity-with-exponential-backoff) |
| 2026-12-19 | ADR-021 | Global quota protection                           | Amended    | [🔗](#adr-021-rate-limiting-strategy-global-quota-protection) |
| 2026-12-20 | ADR-035 | Weather cache: exact key, no expired data        | Accepted   | [🔗](#adr-035-weather-cache-exact-key-and-no-expired-data-when-the-provider-fails) |
| 2026-12-20 | ADR-015 | FIFO eviction + TTL                               | Amended    | [🔗](#adr-015-cache-eviction-strategy-fifo--ttl) |
| 2026-12-20 | ADR-036 | Unknown variables in the .env file stop startup   | Accepted   | [🔗](#adr-036-configuration-unknown-variables-in-the-env-file-stop-the-startup) |
| 2026-12-20 | ADR-016 | Pydantic settings                                 | Amended    | [🔗](#adr-016-configuration-management-pydantic-settings) |
| 2026-12-20 | ADR-037 | Entry points hand the composition root in        | Accepted   | [🔗](#adr-037-entry-points-hand-the-composition-root-to-the-interfaces) |
| 2026-12-20 | ADR-022 | Composition root (manual DI)                      | Amended    | [🔗](#adr-022-dependency-injection-strategy-composition-root-manual-di) |
| 2026-12-20 | ADR-023 | Layer-first module organization                   | Amended    | [🔗](#adr-023-module-organization--naming-convention) |
| 2026-12-20 | ADR-038 | Module layout as built                           | Accepted   | [🔗](#adr-038-module-layout-as-built) |
| 2026-12-20 | ADR-039 | SQLite tests on a file, smoke tests run once      | Accepted   | [🔗](#adr-039-testing-sqlite-on-a-file-and-the-smoke-tests) |
| 2026-12-20 | ADR-003 | Pydantic v2 for data validation                   | Amended    | [🔗](#adr-003-data-validation-pydantic-v2) |
| 2026-12-20 | ADR-013 | In-memory cache                                   | Clarified  | [🔗](#adr-013-cache-type-in-memory-cache-vs-external-cache) |
| 2026-12-20 | ADR-020 | Layered testing approach                          | Amended    | [🔗](#adr-020-testing-strategy-layered-testing-approach) |
| 2026-12-20 | ADR-023 | Layer-first module organization                   | Amended    | [🔗](#adr-023-module-organization--naming-convention) |
| 2026-12-20 | ADR-028 | Error mapping in the presentation layer           | Amended    | [🔗](#adr-028-error-mapping-in-the-presentation-layer) |
