# Development Plan - Weather Analytics Dashboard

This document outlines the complete development roadmap including branches, commits and version milestones.

## Version Milestones (Make it work, make it right, make it fast)

| Version | Feature                                              |
| :-----: | ---------------------------------------------------- |
| 0.1.0   | `/health` endpoint working                           |
| 0.2.0   | `/current` endpoint working                          |
| 0.3.0   | `/forecast` endpoint working                         |
| 0.4.0   | `/history` endpoint working (all endpoints complete) |
| 0.5.0   | Retry working                                        |
| 0.6.0   | Caching working                                      |
| 0.7.0   | Web dashboard working                                |
| 0.8.0   | Docker working                                       |
| 1.0.0   | Project finalized                                    |

---

## Quick Reference

| Branch Prefix | Commit Type | Purpose                                                    |
| ------------- | ----------- | ---------------------------------------------------------- |
| `docs/*`      | `docs:`     | Documentation (ADRs, README, architecture, planning)       |
| `build/*`     | `build:`    | Build tooling (Makefile, Docker)                           |
| `ci/*`        | `ci:`       | CI configuration files and scripts (GitHub Actions)        |
| `chore/*`     | `chore:`    | Settings, maintenance, configuration, dependencies         |
| `test/*`      | `test:`     | Tests (fixtures, smoke tests, unit, integration)           |
| `feat/*`      | `feat:`     | Features (endpoints, CLI commands, caching, retry)         |
| `fix/*`       | `fix:`      | Bugs fixes                                                 |
| `perf/*`      | `perf:`     | Code that improves performance                             |
| `refactor/*`  | `refactor:` | Code changes that neither fix bugs nor add features        |
| `style/*`     | `style:`    | Changes that do not affect the meaning of the code         |

### Commit Message Convention (Conventional Commits)

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Merge Message Convention

```bash
git merge --no-ff <branch> -m "<type>: merge <description> into <branch>"
```

### Branch Cleanup

After merging each branch, delete it both locally and remotely:

```bash
git branch -d <branch-name>
git push origin --delete <branch-name>
```

---

## Phase 0: Project Initiation

**Branch:** `main`

```bash
git init
git add README.md LICENSE
git commit -m "first commit"
git push -u origin main
git switch -c develop
```

---

## Phase 1: Project Planning & Documentation

**Branch:** `docs/project-foundation`

| Commit | Message                                          |
| :----: | ------------------------------------------------ |
| 1      | `docs: add project scope and requirements`       |
| 2      | `docs: define architecture and layer boundaries` |
| 3      | `docs: record architecture decisions (ADRs)`     |
| 4      | `docs: create README with project vision`        |

**Merge to develop:**
```bash
git merge --no-ff docs/project-foundation -m "docs: merge project foundation documentation into develop"
```

---

## Phase 2: Initial Project Setup

**Branch:** `chore/1-initial-setup`

| Commit | Message                                                                  |
| :----: | ------------------------------------------------------------------------ |
| 1      | `chore: add .gitignore, configure uv, dependencies and project skeleton` |

**Merge to develop:**
```bash
git merge --no-ff chore/1-initial-setup -m "chore: merge project initial setup into develop"
```

---

## Phase 3: Entrypoint Verification

**Branch:** `chore/2-entrypoint-verification`

| Commit | Message                                                  |
| :----: | -------------------------------------------------------- |
| 1      | `chore(cli): add minimal Click CLI group entrypoint`     |
| 2      | `chore(api): add minimal FastAPI entrypoint with / root` |

**Merge to develop:**
```bash
git merge --no-ff chore/2-entrypoint-verification -m "chore: merge minimal entrypoint verification into develop"
```

**Branch:** `test/smoke-tests`

| Commit | Message                                                                               |
| :----: | ------------------------------------------------------------------------------------- |
| 1      | `test(smoke): add automated smoke tests for CLI and API entrypoints with CI workflow` |

**Merge to develop:**
```bash
git merge --no-ff test/smoke-tests -m "test: merge smoke tests for entrypoint verification with CI workflow into develop"
```

---

## Phase 4: Missing ADRs

**Branch:** `docs/add-missing-adrs`

| Commit | Message                                           |
| :----: | ------------------------------------------------- |
| 1      | `docs(adr): add ADR-020 - testing strategy`       |
| 2      | `docs(adr): add ADR-021 - rate limiting strategy` |
| 3      | `docs(adr): add ADR-022 - DI strategy`            |
| 4      | `docs(adr): add ADR-023 - organization & naming`  |

**Merge to develop:**
```bash
git merge --no-ff docs/add-missing-adrs -m "docs(adr): merge ADRs for testing, rate limit, DI and conventions into develop"
```

| Commit | Message                                                             |
| :----: | ------------------------------------------------------------------- |
| 1      | `refactor(test): reorganize smoke tests into integration/bootstrap` |
| 2      | `test: add unit test placeholder`                                   |

---

## Phase 5: Development Process Planning

**Branch:** `docs/development-roadmap`

| Commit | Message                                 |
| :----: | --------------------------------------- |
| 1      | `docs: add development plan`            |
| 2      | `docs(readme): add development roadmap` |

**Merge to develop:**
```bash
git merge --no-ff docs/development-roadmap -m "docs: merge development plan and roadmap into develop"
```

---

## Phase 6: Automation - Makefile & PR Template

**Branch:** `build/makefile`

| Commit | Message                                 |
| :----: | --------------------------------------- |
| 1      | `build: add Makefile with common tasks` |

**Merge to develop:**
```bash
git merge --no-ff build/makefile -m "build: merge Makefile into develop"
```

**Branch:** `docs/pr-template`

| Commit | Message                           |
| :----: | --------------------------------- |
| 1      | `docs: add pull request template` |

**Merge to develop:**
```bash
git merge --no-ff docs/pr-template -m "docs: merge PR template into develop"
```

---

## Phase 7: Configuration Settings

**Branch:** `chore/3-config-settings`

| Commit | Message                                                      |
| :----: | ------------------------------------------------------------ |
| 1      | `test(config): add settings loading tests`                   |
| 2      | `feat(config): add base pydantic settings configuration`     |
| 3      | `feat(config): add settings cache and logging configuration` |
| 4      | `test(config): add config and logging integration tests`     |
| 5      | `chore(api): use settings in FastAPI app initialization`     |

**Merge to develop:**
```bash
git merge --no-ff chore/3-config-settings -m "chore: merge base configuration system with pydantic settings into develop"
```
```bash
git commit -m "ci: add CI workflows (bootstrap, test suite, code quality)"
```

---

## Phase 8: `/health` Endpoint

**Branch:** `feat/1-health-endpoint`

| Commit | Message                                                                    |
| :----: | -------------------------------------------------------------------------- |
| 1      | `test(api): add failing tests for GET /health endpoint with status only`   |
| 2      | `feat(api): implement GET /health endpoint with status only`               |
| 3      | `refactor(api): clean health endpoint response structure`                  |

**Merge to develop:**
```bash
git merge --no-ff feat/1-health-endpoint -m "feat: add health endpoint (vertical slice)"
```

**Prepare release**
```bash
git commit -m "chore(release): prepare v0.1.0"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.1.0"
git tag -a "v0.1.0" -m "feat: release v0.1.0 - health endpoint working"
```

---

## Phase 9: `/current` Endpoint

### Subphase 9.1 - Domain & Application Layer

**Branch:** `feat/2-weather-current-domain-application`

| Commit | Message                                                                 |
| :----: | ----------------------------------------------------------------------- |
| 1      | `test(application): add failing tests for get current weather use case` |
| 2      | `feat(domain): add weather domain models and exceptions`                |
| 3      | `feat(application): implement current weather service`                  |

**Merge to develop:**
```bash
git merge --no-ff feat/2-weather-current-domain-application -m "feat: merge current weather domain and application layer into develop"
```

### Subphase 9.2 - Infrastructure Layer

**Branch:** `feat/2-weather-current-infra`

| Commit | Message                                                              |
| :----: | -------------------------------------------------------------------- |
| 1      | `test(infra): add failing test for GeocodingService`                 |
| 2      | `feat(infra): implement GeocodingService with in-memory cache`       |
| 3      | `test(infra): add failing test for OpenMeteoAdapter with httpx mock` |
| 4      | `feat(infra): implement OpenMeteoAdapter using GeocodingService`     |
| 5      | `chore(bootstrap): wire OpenMeteoAdapter into container`             |

**Merge to develop:**
```bash
git merge --no-ff feat/2-weather-current-infra -m "feat: merge Open-Meteo adapter for current weather into develop"
```

### Subphase 9.3 - API Endpoint

**Branch:** `feat/2-weather-current-api`

| Commit | Message                                                         |
| :----: | --------------------------------------------------------------- |
| 1      | `test(api): add failing test for GET /weather/current endpoint` |
| 2      | `feat(api): implement GET /weather/current endpoint`            |
| 3      | `feat(api): add error mapping (domain → HTTP status codes)`     |
| 4      | `chore(api): wire dependencies via container`                   |

**Merge to develop:**
```bash
git merge --no-ff feat/2-weather-current-api -m "feat: merge current weather API endpoint into develop"
```

### Subphase 9.4 - CLI Command

**Branch:** `feat/2-weather-current-cli`

| Commit | Message                                                             |
| :----: | ------------------------------------------------------------------- |
| 1      | `test(cli): add failing test for 'weather now' command`             |
| 2      | `feat(cli): implement 'weather now' command`                        |
| 3      | `refactor: improve boundaries and naming for weather current slice` |

**Merge to develop:**
```bash
git merge --no-ff feat/2-weather-current-cli -m "feat: merge CLI command for current weather into develop"
```

**Prepare release** (on its own branch: no direct commits to `develop`)

**Branch:** `chore/release-v0.2.0`
```bash
git commit -m "chore(release): prepare v0.2.0"
git switch develop
git merge --no-ff chore/release-v0.2.0 -m "chore(release): merge v0.2.0 preparation into develop"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.2.0"
git tag -a "v0.2.0" -m "feat: release v0.2.0 - current weather endpoint working"
```

---

## Phase 10: `/forecast` Endpoint

### Subphase 10.1 - Domain & Application Layer

**Branch:** `feat/3-weather-forecast-domain-application`

| Commit | Message                                                               |
| :----: | --------------------------------------------------------------------- |
| 1      | `feat(domain): add ForecastData model and extend WeatherProviderPort` |
| 2      | `test(application): add GetForecastWeatherService tests`              |
| 3      | `feat(application): implement GetForecastWeatherService`              |

**Merge to develop:**
```bash
git merge --no-ff feat/3-weather-forecast-domain-application -m "feat: merge forecast domain and application layer into develop"
```

### Subphase 10.2 - Infrastructure Layer

**Branch:** `feat/3-weather-forecast-infra`

| Commit | Message                                                       |
| :----: | ------------------------------------------------------------- |
| 1      | `test(infra): add OpenMeteoAdapter forecast tests`            |
| 2      | `feat(infra): extend OpenMeteoAdapter with forecast support`  |
| 3      | `chore(bootstrap): wire forecast dependencies into container` |

**Merge to develop:**
```bash
git merge --no-ff feat/3-weather-forecast-infra -m "feat: merge Open-Meteo forecast support into develop"
```

### Subphase 10.3 - API Endpoint

**Branch:** `feat/3-weather-forecast-api`

| Commit | Message                                                           |
| :----: | ----------------------------------------------------------------- |
| 1      | `test(api): add failing tests for GET /weather/forecast endpoint` |
| 2      | `feat(api): implement GET /weather/forecast endpoint`             |
| 3      | ~~`feat(api): add forecast-specific error mapping`~~              |
| 4      | ~~`chore(api): wire forecast dependencies via container`~~        |

Commits 3 and 4 were not needed: the error handlers are global ([ADR-028](decisions.md#adr-028-error-mapping-in-the-presentation-layer)), and the container has built the forecast use case since 10.2, so commit 2 adds only the FastAPI dependency that reads it.

**Merge to develop:**
```bash
git merge --no-ff feat/3-weather-forecast-api -m "feat: merge forecast API endpoint into develop"
```

### Subphase 10.4 - CLI Command

**Branch:** `feat/3-weather-forecast-cli`

| Commit | Message                                                                   |
| :----: | ------------------------------------------------------------------------- |
| 1      | `test(cli): add failing test for 'weather forecast' command`              |
| 2      | `feat(cli): implement 'weather forecast' command with --days option`      |
| 3      | `refactor(cli): improve forecast output formatting`                       |

**Merge to develop:**
```bash
git merge --no-ff feat/3-weather-forecast-cli -m "feat: merge forecast CLI command into develop"
```

**Prepare release** (on its own branch: no direct commits to `develop`)

**Branch:** `chore/release-v0.3.0`
```bash
git commit -m "chore(release): prepare v0.3.0"
git switch develop
git merge --no-ff chore/release-v0.3.0 -m "chore(release): merge v0.3.0 preparation into develop"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.3.0"
git tag -a "v0.3.0" -m "feat: release v0.3.0 - forecast endpoint working"
```

---

## Phase 11: `/history` Endpoint

### Subphase 11.1 - Domain Contracts

**Branch:** `feat/4-weather-history-domain-contracts`

| Commit | Message                                                            |
| :----: | ------------------------------------------------------------------ |
| 1      | `test(domain): define HistoryRepositoryPort contract tests`        |
| 2      | `feat(domain): add history domain models and repository interface` |
| 3      | `feat(domain): add domain exceptions for history operations`       |

**Merge to develop:**
```bash
git merge --no-ff feat/4-weather-history-domain-contracts -m "feat: merge history domain contracts into develop"
```

### Subphase 11.2 - Infrastructure Layer

**Branch:** `feat/4-weather-history-infra`

| Commit | Message                                                                |
| :----: | ---------------------------------------------------------------------- |
| 1      | `test(infra): add sqlite history repository tests`                     |
| 2      | `feat(infra): implement sqlite history repository with aiosqlite`      |
| 3      | `feat(infra): add FIFO eviction (max 10 entries per place found)`      |
| 4      | `chore(bootstrap): wire sqlite repository dependencies into container` |

**Merge to develop:**
```bash
git merge --no-ff feat/4-weather-history-infra -m "feat: merge SQLite history repository into develop"
```

### Subphase 11.3 - Application Layer

**Branch:** `feat/4-weather-history-application`

| Commit | Message                                                               |
| :----: | --------------------------------------------------------------------- |
| 1      | `test(application): add history service tests`                        |
| 2      | `feat(application): implement history retrieval service`              |
| 3      | `feat(application): extend GetCurrentWeatherService to save queries`  |
| 4      | `feat(application): extend GetForecastWeatherService to save queries` |
| 5      | `chore(application): wire history service dependencies`               |

Commit 4 was added: the history keeps forecasts as well as current weather ([ADR-031](decisions.md#adr-031-history-entries-search-by-place-found-and-retention-per-place)), so the forecast use case saves its queries too. Commits 3 and 4 also change the API response and the CLI output, which say whether the query was saved ([ADR-033](decisions.md#adr-033-history-saving-each-query-in-its-use-case)).

**Merge to develop:**
```bash
git merge --no-ff feat/4-weather-history-application -m "feat: merge history application service into develop"
```

### Subphase 11.4 - API Endpoint

**Branch:** `feat/4-weather-history-api`

| Commit | Message                                                          |
| :----: | ---------------------------------------------------------------- |
| 1      | `test(api): add failing tests for GET /weather/history endpoint` |
| 2      | `feat(api): implement GET /weather/history endpoint`             |

The error mapping and the wiring need no commits of their own: history storage errors have been mapped since 11.1 and the error handlers are global ([ADR-028](decisions.md#adr-028-error-mapping-in-the-presentation-layer)), and the container has built the history use case since 11.3, so commit 2 adds only the FastAPI dependency that reads it.

**Merge to develop:**
```bash
git merge --no-ff feat/4-weather-history-api -m "feat: merge history API endpoint into develop"
```

### Subphase 11.5 - CLI Command

**Branch:** `feat/4-weather-history-cli`

| Commit | Message                                                      |
| :----: | ------------------------------------------------------------ |
| 1      | `test(cli): add failing tests for 'weather history' command` |
| 2      | `feat(cli): implement 'weather history' command`             |
| 3      | `refactor(cli): share how commands run a use case`           |
| 4      | `refactor(cli): improve history output formatting`           |

**Merge to develop:**
```bash
git merge --no-ff feat/4-weather-history-cli -m "feat: merge history CLI command into develop"
```

**Prepare release** (on its own branch: no direct commits to `develop`)

**Branch:** `chore/release-v0.4.0`
```bash
git commit -m "chore(release): prepare v0.4.0"
git switch develop
git merge --no-ff chore/release-v0.4.0 -m "chore(release): merge v0.4.0 preparation into develop"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.4.0"
git tag -a "v0.4.0" -m "feat: release v0.4.0 - history endpoint working (all endpoints complete)"
```

---

## Phase 12: Retry Logic

**Branch:** `feat/5-retry-http`

| Commit | Message                                                                                          |
| :----: | ------------------------------------------------------------------------------------------------ |
| 1      | `refactor(domain): rename the weather provider errors to Provider*`                              |
| 2      | `test(infra): add retry behavior tests with tenacity`                                            |
| 3      | `feat(infra): implement HttpClient with exponential backoff retry`                               |
| 4      | `feat(infra): add rate limiting to HttpClient (global quota protection)`                         |
| 5      | `refactor(infra): migrate OpenMeteoAdapter and GeocodingService to use retry-enabled HttpClient` |
| 6      | `chore(infra): wire retry http client into provider`                                             |

**Merge to develop:**
```bash
git merge --no-ff feat/5-retry-http -m "feat: merge retry http client into develop"
```

**Prepare release** (on its own branch: no direct commits to `develop`)

**Branch:** `chore/release-v0.5.0`
```bash
git commit -m "chore(release): prepare v0.5.0"
git switch develop
git merge --no-ff chore/release-v0.5.0 -m "chore(release): merge v0.5.0 preparation into develop"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.5.0"
git tag -a "v0.5.0" -m "feat: release v0.5.0 - retry working"
```

---

## Phase 13: Caching

**Branch:** `feat/6-caching`

| Commit | Message                                                       |
| :----: | ------------------------------------------------------------- |
| 1      | `test(infra): add CachedWeatherProvider decorator tests`      |
| 2      | `feat(infra): implement CachedWeatherProvider with TTL`       |
| 3      | `feat(infra): add FIFO eviction for weather cache`            |
| 4      | `test(infra): add cache hit/miss integration tests`           |
| 5      | `chore(bootstrap): wire CachedWeatherProvider into container` |

**Merge to develop:**
```bash
git merge --no-ff feat/6-caching -m "feat: merge caching decorator for weather provider into develop"
```

**Prepare release** (on its own branch: no direct commits to `develop`)

**Branch:** `chore/release-v0.6.0`
```bash
git commit -m "chore(release): prepare v0.6.0"
git switch develop
git merge --no-ff chore/release-v0.6.0 -m "chore(release): merge v0.6.0 preparation into develop"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.6.0"
git tag -a "v0.6.0" -m "feat: release v0.6.0 - caching working"
```

---

## Phase 14: Web Dashboard

### Subphase 14.1 - Dashboard & Current Weather

**Branch:** `feat/7-web-dashboard-current`

| Commit | Message                                                                        |
| :----: | ------------------------------------------------------------------------------ |
| 1      | `chore(web): add Jinja2 dependency and vendor HTMX static file`                |
| 2      | `test(web): add failing tests for dashboard page and update root smoke test`   |
| 3      | `feat(web): serve dashboard page at / replacing JSON root endpoint`            |
| 4      | `feat(web): add current weather search with HTMX partial`                      |
| 5      | `feat(web): render errors as HTML messages using the API error mapping`        |

**Merge to develop:**
```bash
git merge --no-ff feat/7-web-dashboard-current -m "feat: merge web dashboard with current weather into develop"
```

### Subphase 14.2 - Forecast View

**Branch:** `feat/7-web-dashboard-forecast`

| Commit | Message                                                             |
| :----: | ------------------------------------------------------------------- |
| 1      | `chore(web): vendor Chart.js static file`                           |
| 2      | `test(web): add failing tests for forecast view`                    |
| 3      | `feat(web): add forecast view with Chart.js chart and days input`   |

**Merge to develop:**
```bash
git merge --no-ff feat/7-web-dashboard-forecast -m "feat: merge web forecast view into develop"
```

### Subphase 14.3 - History View

**Branch:** `feat/7-web-dashboard-history`

| Commit | Message                                                   |
| :----: | --------------------------------------------------------- |
| 1      | `test(web): add failing tests for history view`           |
| 2      | `feat(web): add history view with last queries table`     |
| 3      | `refactor(web): improve layout and responsive styles`     |

**Merge to develop:**
```bash
git merge --no-ff feat/7-web-dashboard-history -m "feat: merge web history view into develop"
```

**Prepare release** (on its own branch: no direct commits to `develop`)

**Branch:** `chore/release-v0.7.0`
```bash
git commit -m "chore(release): prepare v0.7.0"
git switch develop
git merge --no-ff chore/release-v0.7.0 -m "chore(release): merge v0.7.0 preparation into develop"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.7.0"
git tag -a "v0.7.0" -m "feat: release v0.7.0 - web dashboard working"
```

---

## Phase 15: Docker

**Branch:** `build/docker`

| Commit | Message                                                                   |
| :----: | ------------------------------------------------------------------------- |
| 1      | `build(docker): add .dockerignore and multi-stage Dockerfile with uv`     |
| 2      | `build(docker): add Docker Compose with data volume and healthcheck`      |
| 3      | `build(make): add Docker targets to Makefile`                             |
| 4      | `ci: add Docker image build check`                                        |
| 5      | `docs(readme): add Docker usage instructions`                             |

**Merge to develop:**
```bash
git merge --no-ff build/docker -m "build: merge Docker support into develop"
```

**Prepare release** (on its own branch: no direct commits to `develop`)

**Branch:** `chore/release-v0.8.0`
```bash
git commit -m "chore(release): prepare v0.8.0"
git switch develop
git merge --no-ff chore/release-v0.8.0 -m "chore(release): merge v0.8.0 preparation into develop"
```

**Merge to main:**
```bash
git merge --no-ff develop -m "chore(release): merge develop into main for v0.8.0"
git tag -a "v0.8.0" -m "feat: release v0.8.0 - Docker working"
```

---

## Final Tag

```bash
git switch main
git merge --no-ff develop -m "chore(release): merge develop into main for v1.0.0"
git tag -a "v1.0.0" -m "feat: release v1.0.0 - weather analytics dashboard with REST API, CLI, web dashboard, caching, retry and Docker"
git push origin main
git push origin v1.0.0
```

---

*This document is updated as the project progresses.*
