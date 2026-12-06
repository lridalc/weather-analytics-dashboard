"""Fast API application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Any

from fastapi import FastAPI

from weather_analytics_dashboard.bootstrap import Container, bootstrap
from weather_analytics_dashboard.config import Settings
from weather_analytics_dashboard.presentation.api.error_handlers import (
    register_error_handlers,
)
from weather_analytics_dashboard.presentation.api.routes import health, weather

logger = logging.getLogger(__name__)


class _WeatherApp(FastAPI):
    """FastAPI without the 422 "Validation Error" it documents on its own.

    Invalid input is answered with 400 INVALID_INPUT (see error_handlers.py), so a
    422 is never returned, and FastAPI offers no setting to leave it out.
    """

    def openapi(self) -> dict[str, Any]:
        schema = super().openapi()
        for operations in schema.get("paths", {}).values():
            for operation in operations.values():
                operation.get("responses", {}).pop("422", None)
        components = schema.get("components", {}).get("schemas", {})
        components.pop("HTTPValidationError", None)
        components.pop("ValidationError", None)
        return schema


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create FastAPI application with lifespan-based initialization.

    Args:
        settings: Optional settings override (useful for testing).

    Returns:
        Configured FastAPI application.
    """

    @asynccontextmanager
    async def lifespan(app_: FastAPI) -> AsyncIterator[None]:
        """Application lifecycle management.

        Initializes the dependency container at startup and cleans up at shutdown.
        """
        logger.info("🚀 Starting Weather Analytics Dashboard...")

        # 1. Build dependency container
        container: Container = bootstrap(settings)

        # 2. Attach to app state
        app_.state.container = container

        logger.info("✅ Application startup complete")

        yield

        # 3. Cleanup phase
        logger.info("🛑 Shutting down Weather Analytics Dashboard...")
        await container.aclose()

        logger.info("✅ Application shutdown complete")

    app = _WeatherApp(
        title="Weather Analytics Dashboard",
        description=(
            "Current weather and daily forecast by location, with the place "
            "actually found, from Open-Meteo data."
        ),
        # Read from the installed package, so it always matches pyproject.toml.
        version=version("weather-analytics-dashboard"),
        lifespan=lifespan,
    )

    register_error_handlers(app)

    # Register routes
    app.include_router(health.router)
    app.include_router(weather.router)

    @app.get("/")
    async def root() -> dict:
        """Root endpoint."""
        return {"service": "Weather Analytics Dashboard API"}

    return app
