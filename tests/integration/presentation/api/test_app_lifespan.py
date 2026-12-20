"""Integration tests for the FastAPI application lifespan.

TestClient only runs the lifespan inside a ``with`` block: entering it runs the
startup and leaving it runs the shutdown. Each test builds its own app so that no
container is shared between tests.
"""

from fastapi.testclient import TestClient

from weather_analytics_dashboard.bootstrap import Container, bootstrap
from weather_analytics_dashboard.presentation.api.app import create_app


class TestLifespan:
    """Integration tests for application startup and shutdown."""

    def test_startup_attaches_container_to_app_state(self, settings):
        """Startup should build the container and store it in app.state."""
        app = create_app(lambda: bootstrap(settings))

        with TestClient(app):
            assert isinstance(app.state.container, Container)

    def test_shutdown_closes_http_client(self, settings):
        """Shutdown should close the shared HTTP client."""
        app = create_app(lambda: bootstrap(settings))

        with TestClient(app):
            container = app.state.container

        assert container.http_client.is_closed
