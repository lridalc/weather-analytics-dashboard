"""Integration tests for the OpenAPI schema served at /openapi.json and /docs."""

from importlib.metadata import version

import pytest

from weather_analytics_dashboard.presentation.api.app import create_app


@pytest.fixture
def schema():
    """The OpenAPI schema of a fresh app."""
    return create_app().openapi()


class TestCurrentWeatherResponses:
    """/weather/current documents the responses it really returns."""

    def test_documents_the_success_and_every_error_status(self, schema):
        responses = schema["paths"]["/weather/current"]["get"]["responses"]

        assert set(responses) == {"200", "400", "404", "500", "502", "503"}

    @pytest.mark.parametrize("status_code", ["400", "404", "500", "502", "503"])
    def test_documents_errors_with_the_shared_error_body(self, schema, status_code):
        response = schema["paths"]["/weather/current"]["get"]["responses"][status_code]

        content = response["content"]["application/json"]["schema"]
        assert content == {"$ref": "#/components/schemas/ErrorResponse"}

    def test_lists_every_error_code_in_the_error_body(self, schema):
        detail = schema["components"]["schemas"]["ErrorDetail"]
        codes = schema["components"]["schemas"]["ErrorCode"]["enum"]

        assert detail["properties"]["code"]["$ref"] == "#/components/schemas/ErrorCode"
        assert set(codes) == {
            "INVALID_INPUT",
            "LOCATION_NOT_FOUND",
            "RATE_LIMITED",
            "EXTERNAL_API_ERROR",
            "INTERNAL_ERROR",
        }


class TestNoValidationErrorSchema:
    """FastAPI's 422 is never returned (invalid input is a 400), so it is not shown."""

    def test_has_no_422_response_on_any_route(self, schema):
        statuses = {
            status
            for operations in schema["paths"].values()
            for operation in operations.values()
            for status in operation["responses"]
        }

        assert "422" not in statuses

    def test_has_no_validation_error_schemas(self, schema):
        names = set(schema["components"]["schemas"])

        assert {"HTTPValidationError", "ValidationError"}.isdisjoint(names)


class TestInfo:
    """The schema describes the service as it is now."""

    def test_reports_the_installed_package_version(self, schema):
        assert schema["info"]["version"] == version("weather-analytics-dashboard")

    def test_describes_more_than_the_health_check(self, schema):
        assert "health check only" not in schema["info"]["description"]
