"""Integration tests for the OpenAPI schema served at /openapi.json and /docs."""

from importlib.metadata import version

import pytest

from weather_analytics_dashboard.presentation.api.app import create_app


@pytest.fixture
def schema():
    """The OpenAPI schema of a fresh app."""
    return create_app().openapi()


WEATHER_PATHS = ["/weather/current", "/weather/forecast"]


class TestWeatherResponses:
    """Every weather route documents the responses it really returns."""

    @pytest.mark.parametrize("path", WEATHER_PATHS)
    def test_documents_the_success_and_every_error_status(self, schema, path):
        responses = schema["paths"][path]["get"]["responses"]

        assert set(responses) == {"200", "400", "404", "500", "502", "503"}

    @pytest.mark.parametrize("status_code", ["400", "404", "500", "502", "503"])
    @pytest.mark.parametrize("path", WEATHER_PATHS)
    def test_documents_errors_with_the_shared_error_body(
        self, schema, path, status_code
    ):
        response = schema["paths"][path]["get"]["responses"][status_code]

        content = response["content"]["application/json"]["schema"]
        assert content == {"$ref": "#/components/schemas/ErrorResponse"}

    def test_forecast_invalid_input_mentions_days(self, schema):
        response = schema["paths"]["/weather/forecast"]["get"]["responses"]["400"]

        assert "days" in response["description"]


class TestErrorExamples:
    """Each documented error shows examples with its own code and message."""

    EXPECTED_CODES = {
        "400": {"INVALID_INPUT"},
        "404": {"LOCATION_NOT_FOUND"},
        "500": {"INTERNAL_ERROR"},
        "502": {"EXTERNAL_API_ERROR"},
        "503": {"EXTERNAL_API_ERROR", "RATE_LIMITED"},
    }

    @staticmethod
    def _errors(schema, path, status_code):
        response = schema["paths"][path]["get"]["responses"][status_code]
        examples = response["content"]["application/json"].get("examples", {})
        return [example["value"]["error"] for example in examples.values()]

    @pytest.mark.parametrize("status_code", list(EXPECTED_CODES))
    @pytest.mark.parametrize("path", WEATHER_PATHS)
    def test_examples_show_the_codes_of_their_status(self, schema, path, status_code):
        errors = self._errors(schema, path, status_code)

        assert {error["code"] for error in errors} == self.EXPECTED_CODES[status_code]

    @pytest.mark.parametrize("status_code", list(EXPECTED_CODES))
    @pytest.mark.parametrize("path", WEATHER_PATHS)
    def test_only_the_404_example_says_location_not_found(
        self, schema, path, status_code
    ):
        errors = self._errors(schema, path, status_code)

        says_not_found = [
            error["message"].startswith("Location not found") for error in errors
        ]
        assert says_not_found
        assert all(says_not_found) is (status_code == "404")

    def test_forecast_invalid_input_example_mentions_days(self, schema):
        errors = self._errors(schema, "/weather/forecast", "400")

        assert any("'days'" in error["message"] for error in errors)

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


class TestForecastDays:
    """/weather/forecast documents the day range shared by every interface."""

    def test_documents_range_and_default(self, schema):
        parameters = schema["paths"]["/weather/forecast"]["get"]["parameters"]
        days = next(
            parameter for parameter in parameters if parameter["name"] == "days"
        )

        assert days["required"] is False
        assert days["schema"]["minimum"] == 1
        assert days["schema"]["maximum"] == 16
        assert days["schema"]["default"] == 5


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

    def test_describes_the_forecast(self, schema):
        assert "forecast" in schema["info"]["description"].lower()
