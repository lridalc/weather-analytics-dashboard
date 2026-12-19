"""Unit tests for the health check schema."""

import pytest
from pydantic import ValidationError

from weather_analytics_dashboard.presentation.api.schemas import HealthResponse


class TestHealthyStatus:
    """The only status the health check can report."""

    def test_accepts_healthy(self):
        response = HealthResponse(status="healthy")

        assert response.status == "healthy"


class TestStatusesThatDoNotExist:
    """Nothing in the service can report them, so the schema does not allow them."""

    @pytest.mark.parametrize("status", ["degraded", "unhealthy"])
    def test_rejects_statuses_the_service_never_reports(self, status):
        with pytest.raises(ValidationError):
            HealthResponse(status=status)

    @pytest.mark.parametrize("status", ["asleep", "Healthy", ""])
    def test_rejects_any_other_text(self, status):
        with pytest.raises(ValidationError):
            HealthResponse(status=status)


class TestContract:
    """What a client can rely on."""

    def test_status_is_required(self):
        with pytest.raises(ValidationError):
            HealthResponse()

    def test_docs_schema_declares_the_only_possible_value(self):
        status = HealthResponse.model_json_schema()["properties"]["status"]

        assert status["const"] == "healthy"
