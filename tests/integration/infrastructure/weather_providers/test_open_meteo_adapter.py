"""Integration tests for OpenMeteoAdapter against the HTTPX client contract.

Response shapes mirror the real Open-Meteo forecast API, checked on 2026-11-22: the
weather lives in a "current" object and its "time" has no timezone (UTC by default).
The daily forecast, checked on 2026-12-06, comes as parallel lists in a "daily"
object, with dates as YYYY-MM-DD in the location's timezone, starting today. Its
last local day may reach past the model's horizon and come with every value null
(seen with forecast_days=16 for Honolulu, Los Angeles and Kiritimati).
Geocoding is replaced by a fake: GeocodingService has its own tests.
"""

import json
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest

from weather_analytics_dashboard.domain import (
    DailyForecast,
    LocationNotFoundError,
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    ResolvedLocation,
)
from weather_analytics_dashboard.infrastructure.geocoding import (
    Coordinates,
    GeocodingResult,
)
from weather_analytics_dashboard.infrastructure.http import HttpClient, RateLimiter
from weather_analytics_dashboard.infrastructure.weather_providers import (
    OpenMeteoAdapter,
)

# High enough that no test reaches the local rate limit.
UNREACHABLE_RATE_LIMIT = 1_000_000
BASE_URL = "https://weather.test/v1"
MADRID_COORDINATES = Coordinates(latitude=40.4165, longitude=-3.70256)
MADRID_RESULT = GeocodingResult(
    coordinates=MADRID_COORDINATES,
    resolved_location=ResolvedLocation(
        name="Madrid", region="Madrid", country_code="ES"
    ),
)
CURRENT_BLOCK = {"time": "2026-11-22T14:45", "interval": 900, "temperature_2m": 13.8}
FORECAST_RESPONSE = {
    "latitude": 40.39599,
    "longitude": -3.6793447,
    "current": CURRENT_BLOCK,
}
DAILY_BLOCK = {
    "time": ["2026-12-06", "2026-12-07"],
    "temperature_2m_min": [3.2, 1.1],
    "temperature_2m_max": [12.6, 12.2],
    "temperature_2m_mean": [7.7, 5.6],
}
DAILY_FORECAST_RESPONSE = {
    "latitude": 40.4,
    "longitude": -3.7,
    "timezone": "Europe/Madrid",
    "daily": DAILY_BLOCK,
}
# Every error GeocodingService can raise: an except clause aimed at one concrete
# type would slip past a test that only used their common base class.
GEOCODING_ERRORS = [
    pytest.param(LocationNotFoundError("Atlantis"), id="location_not_found"),
    pytest.param(ProviderUnavailableError(), id="geocoding_unavailable"),
    pytest.param(ProviderRateLimitError(), id="geocoding_rate_limited"),
    pytest.param(ProviderInvalidRequestError(), id="geocoding_invalid_request"),
    pytest.param(ProviderInvalidResponseError(), id="geocoding_invalid_response"),
]


def forecast_response_with_temperature(temperature: object) -> dict[str, object]:
    """Return FORECAST_RESPONSE with temperature_2m replaced."""
    return {
        **FORECAST_RESPONSE,
        "current": {**CURRENT_BLOCK, "temperature_2m": temperature},
    }


# A third day past the model's horizon: Open-Meteo lists its date with no values.
DAILY_BLOCK_WITH_DAY_WITHOUT_DATA = {
    "time": ["2026-12-06", "2026-12-07", "2026-12-08"],
    "temperature_2m_min": [3.2, 1.1, None],
    "temperature_2m_max": [12.6, 12.2, None],
    "temperature_2m_mean": [7.7, 5.6, None],
}


def daily_response_with(variable: str, values: object) -> dict[str, object]:
    """Return DAILY_FORECAST_RESPONSE with one daily variable replaced."""
    return {
        **DAILY_FORECAST_RESPONSE,
        "daily": {**DAILY_BLOCK, variable: values},
    }


class FakeGeocodingService:
    """Stand in for GeocodingService: resolve every location to Madrid.

    When built with an exception, resolve raises it instead, so tests can
    simulate a location that is not found or an unavailable geocoding API. It
    records the country code of each call, so tests can check it was passed on.
    """

    def __init__(self, error: Exception | None = None) -> None:
        self._error = error
        self.country_codes: list[str | None] = []

    async def resolve(
        self, location: str, country_code: str | None = None
    ) -> GeocodingResult:
        self.country_codes.append(country_code)
        if self._error is not None:
            raise self._error
        return MADRID_RESULT


@pytest.fixture
async def httpx_client():
    """Create the HTTP client that OpenMeteoAdapter receives by injection."""
    async with httpx.AsyncClient() as client:
        yield client


@pytest.fixture
def http_client(httpx_client):
    """Wrap the httpx client as the service receives it: no retries, no limit hit."""
    return HttpClient(
        httpx_client,
        max_retries=0,
        initial_wait_seconds=0,
        max_wait_seconds=0,
        rate_limiter=RateLimiter(UNREACHABLE_RATE_LIMIT),
    )


@pytest.fixture
def geocoding():
    """Provide the fake geocoding service, so tests can inspect its calls."""
    return FakeGeocodingService()


@pytest.fixture
def adapter(http_client, geocoding):
    """Provide an OpenMeteoAdapter wired to the fake geocoding service."""
    return OpenMeteoAdapter(
        http_client=http_client,
        base_url=BASE_URL,
        geocoding_service=geocoding,
    )


@pytest.fixture(params=["current", "forecast"])
def fetch_weather(request):
    """Call one of the adapter's methods; tests that use it run once per method.

    Both send the same kind of request to the weather API, so they must resolve
    the location and translate failures the same way.
    """
    if request.param == "current":
        return lambda adapter, location="Madrid": adapter.get_current_weather(location)
    return lambda adapter, location="Madrid": adapter.get_forecast_weather(
        location, days=3
    )


class TestGetCurrentWeather:
    """Successful weather lookup."""

    async def test_returns_temperature_from_current_block(self, adapter, httpx_mock):
        httpx_mock.add_response(json=FORECAST_RESPONSE)

        weather = await adapter.get_current_weather("Madrid")

        assert weather.temperature == 13.8

    async def test_keeps_location_name_as_received(self, adapter, httpx_mock):
        httpx_mock.add_response(json=FORECAST_RESPONSE)
        location = "  san Sebastián "

        weather = await adapter.get_current_weather(location)

        assert weather.location == location

    async def test_returns_location_resolved_by_geocoding(self, adapter, httpx_mock):
        httpx_mock.add_response(json=FORECAST_RESPONSE)

        weather = await adapter.get_current_weather("Madrid")

        assert weather.resolved_location == MADRID_RESULT.resolved_location

    async def test_passes_country_code_to_geocoding(
        self, adapter, geocoding, httpx_mock
    ):
        httpx_mock.add_response(json=FORECAST_RESPONSE)

        await adapter.get_current_weather("Madrid", country_code="ES")

        assert geocoding.country_codes == ["ES"]

    async def test_searches_everywhere_without_country_code(
        self, adapter, geocoding, httpx_mock
    ):
        httpx_mock.add_response(json=FORECAST_RESPONSE)

        await adapter.get_current_weather("Madrid")

        assert geocoding.country_codes == [None]

    async def test_returns_timestamp_from_current_block_as_utc(
        self, adapter, httpx_mock
    ):
        httpx_mock.add_response(json=FORECAST_RESPONSE)

        weather = await adapter.get_current_weather("Madrid")

        assert weather.timestamp == datetime(2026, 11, 22, 14, 45, tzinfo=UTC)

    async def test_converts_a_timestamp_with_an_offset_to_utc(
        self, adapter, httpx_mock
    ):
        # Open-Meteo sends no offset today; if it ever does, the instant must hold.
        httpx_mock.add_response(
            json={"current": {**CURRENT_BLOCK, "time": "2026-11-22T15:45+01:00"}}
        )

        weather = await adapter.get_current_weather("Madrid")

        assert weather.timestamp == datetime(2026, 11, 22, 14, 45, tzinfo=UTC)
        assert weather.timestamp.utcoffset() == timedelta(0)

    async def test_requests_forecast_for_geocoded_coordinates(
        self, adapter, httpx_mock
    ):
        httpx_mock.add_response(json=FORECAST_RESPONSE)

        await adapter.get_current_weather("Madrid")

        request = httpx_mock.get_request()
        assert request.url.path == "/v1/forecast"
        assert dict(request.url.params) == {
            "latitude": str(MADRID_COORDINATES.latitude),
            "longitude": str(MADRID_COORDINATES.longitude),
            "current": "temperature_2m",
        }

    async def test_returns_negative_temperature(self, adapter, httpx_mock):
        temperature = -4.5
        httpx_mock.add_response(json=forecast_response_with_temperature(temperature))

        weather = await adapter.get_current_weather("Madrid")

        assert weather.temperature == temperature

    async def test_returns_integer_temperature_as_float(self, adapter, httpx_mock):
        temperature = 13
        httpx_mock.add_response(json=forecast_response_with_temperature(temperature))

        weather = await adapter.get_current_weather("Madrid")

        assert isinstance(weather.temperature, float)
        assert weather.temperature == temperature


class TestLocationResolution:
    """Delegation to the geocoding service."""

    @pytest.mark.parametrize("error", GEOCODING_ERRORS)
    async def test_propagates_geocoding_error_unchanged(
        self, http_client, httpx_mock, error, fetch_weather
    ):
        adapter = OpenMeteoAdapter(
            http_client=http_client,
            base_url=BASE_URL,
            geocoding_service=FakeGeocodingService(error=error),
        )

        with pytest.raises(type(error)) as exc_info:
            await fetch_weather(adapter, "Atlantis")

        assert exc_info.value is error

    @pytest.mark.parametrize("error", GEOCODING_ERRORS)
    async def test_does_not_request_forecast_when_geocoding_fails(
        self, http_client, httpx_mock, error, fetch_weather
    ):
        adapter = OpenMeteoAdapter(
            http_client=http_client,
            base_url=BASE_URL,
            geocoding_service=FakeGeocodingService(error=error),
        )

        with pytest.raises(type(error)):
            await fetch_weather(adapter, "Atlantis")

        assert httpx_mock.get_requests() == []


class TestErrorTranslation:
    """Translation of HTTP and transport failures to domain exceptions."""

    async def test_rate_limit_response_raises_rate_limit_error(
        self, adapter, httpx_mock, fetch_weather
    ):
        httpx_mock.add_response(status_code=429)

        with pytest.raises(ProviderRateLimitError):
            await fetch_weather(adapter)

    @pytest.mark.parametrize("status_code", [400, 401, 404])
    async def test_client_error_raises_invalid_request_error(
        self, adapter, httpx_mock, status_code, fetch_weather
    ):
        httpx_mock.add_response(status_code=status_code)

        with pytest.raises(ProviderInvalidRequestError):
            await fetch_weather(adapter)

    @pytest.mark.parametrize("status_code", [500, 503])
    async def test_server_error_raises_unavailable_error(
        self, adapter, httpx_mock, status_code, fetch_weather
    ):
        httpx_mock.add_response(status_code=status_code)

        with pytest.raises(ProviderUnavailableError):
            await fetch_weather(adapter)

    @pytest.mark.parametrize("status_code", [301, 302])
    async def test_redirect_raises_invalid_response_error(
        self, adapter, httpx_mock, status_code, fetch_weather
    ):
        # A valid body proves the adapter does not read a redirect.
        httpx_mock.add_response(status_code=status_code, json=FORECAST_RESPONSE)

        with pytest.raises(ProviderInvalidResponseError):
            await fetch_weather(adapter)

    @pytest.mark.parametrize(
        "transport_error",
        [
            httpx.ConnectTimeout("connect timed out"),
            httpx.ReadTimeout("read timed out"),
            httpx.ConnectError("connection refused"),
        ],
        ids=["connect_timeout", "read_timeout", "connect_error"],
    )
    async def test_transport_failure_raises_unavailable(
        self, adapter, httpx_mock, transport_error, fetch_weather
    ):
        httpx_mock.add_exception(transport_error)

        with pytest.raises(ProviderUnavailableError):
            await fetch_weather(adapter)

        assert len(httpx_mock.get_requests()) == 1


class TestMalformedResponse:
    """Validation of the external payload."""

    @pytest.mark.parametrize(
        "body",
        [b"<html>Bad gateway</html>", b"\xff"],
        ids=["html_page", "invalid_utf8"],
    )
    async def test_non_json_body_raises_invalid_response_error(
        self, adapter, httpx_mock, body, fetch_weather
    ):
        httpx_mock.add_response(content=body)

        with pytest.raises(ProviderInvalidResponseError):
            await fetch_weather(adapter)

    async def test_undecodable_body_raises_invalid_response_error(
        self, adapter, httpx_mock, fetch_weather
    ):
        """A body that does not match its Content-Encoding is a malformed response."""
        httpx_mock.add_response(headers={"Content-Encoding": "gzip"}, content=b"{}")

        with pytest.raises(ProviderInvalidResponseError):
            await fetch_weather(adapter)

    @pytest.mark.parametrize("payload", [[], "sunny"], ids=["json_list", "json_string"])
    async def test_payload_not_an_object_raises_invalid_response_error(
        self, adapter, httpx_mock, payload, fetch_weather
    ):
        httpx_mock.add_response(json=payload)

        with pytest.raises(ProviderInvalidResponseError):
            await fetch_weather(adapter)

    @pytest.mark.parametrize(
        "payload",
        [
            {"latitude": 40.39599, "longitude": -3.6793447},
            {**FORECAST_RESPONSE, "current": None},
            {**FORECAST_RESPONSE, "current": [CURRENT_BLOCK]},
        ],
        ids=["missing", "null", "list"],
    )
    async def test_invalid_current_block_raises_invalid_response_error(
        self, adapter, httpx_mock, payload
    ):
        httpx_mock.add_response(json=payload)

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_current_weather("Madrid")

    @pytest.mark.parametrize(
        "payload",
        [
            {**FORECAST_RESPONSE, "current": {"time": "2026-11-22T14:45"}},
            forecast_response_with_temperature(None),
            forecast_response_with_temperature("13.8"),
            forecast_response_with_temperature(True),
        ],
        ids=["missing", "null", "numeric_text", "boolean"],
    )
    async def test_non_numeric_temperature_raises_invalid_response_error(
        self, adapter, httpx_mock, payload
    ):
        httpx_mock.add_response(json=payload)

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_current_weather("Madrid")

    @pytest.mark.parametrize(
        "temperature", [float("nan"), float("inf")], ids=["nan", "infinity"]
    )
    async def test_non_finite_temperature_raises_invalid_response_error(
        self, adapter, httpx_mock, temperature
    ):
        # pytest-httpx refuses NaN in json=, but Python's json writes and reads it
        # (and Infinity) although the JSON standard forbids them.
        body = json.dumps(forecast_response_with_temperature(temperature))
        httpx_mock.add_response(content=body.encode())

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_current_weather("Madrid")

    async def test_integer_temperature_beyond_float_range_raises_invalid_response_error(
        self, adapter, httpx_mock
    ):
        """JSON integers have no size limit; one too large for a float is malformed."""
        httpx_mock.add_response(json=forecast_response_with_temperature(10**400))

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_current_weather("Madrid")

    @pytest.mark.parametrize(
        "time",
        [None, "yesterday", 1763822700],
        ids=["null", "unparseable_text", "unix_timestamp"],
    )
    async def test_invalid_time_raises_invalid_response_error(
        self, adapter, httpx_mock, time
    ):
        current = {**CURRENT_BLOCK, "time": time}
        httpx_mock.add_response(json={**FORECAST_RESPONSE, "current": current})

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_current_weather("Madrid")

    async def test_missing_time_raises_invalid_response_error(
        self, adapter, httpx_mock
    ):
        current = {"interval": 900, "temperature_2m": 13.8}
        httpx_mock.add_response(json={**FORECAST_RESPONSE, "current": current})

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_current_weather("Madrid")


class TestGetForecastWeather:
    """Successful daily forecast lookup."""

    async def test_returns_one_daily_forecast_per_day(self, adapter, httpx_mock):
        httpx_mock.add_response(json=DAILY_FORECAST_RESPONSE)

        forecast = await adapter.get_forecast_weather("Madrid", days=2)

        assert forecast.daily_forecasts == (
            DailyForecast(
                date=date(2026, 12, 6),
                min_temperature=3.2,
                max_temperature=12.6,
                avg_temperature=7.7,
            ),
            DailyForecast(
                date=date(2026, 12, 7),
                min_temperature=1.1,
                max_temperature=12.2,
                avg_temperature=5.6,
            ),
        )

    async def test_drops_trailing_day_without_data(self, adapter, httpx_mock):
        httpx_mock.add_response(
            json={
                **DAILY_FORECAST_RESPONSE,
                "daily": DAILY_BLOCK_WITH_DAY_WITHOUT_DATA,
            }
        )

        forecast = await adapter.get_forecast_weather("Madrid", days=3)

        assert [day.date for day in forecast.daily_forecasts] == [
            date(2026, 12, 6),
            date(2026, 12, 7),
        ]

    async def test_keeps_location_name_and_returns_resolved_location(
        self, adapter, httpx_mock
    ):
        httpx_mock.add_response(json=DAILY_FORECAST_RESPONSE)
        location = "  san Sebastián "

        forecast = await adapter.get_forecast_weather(location, days=2)

        assert forecast.location == location
        assert forecast.resolved_location == MADRID_RESULT.resolved_location

    async def test_requests_daily_forecast_for_geocoded_coordinates(
        self, adapter, httpx_mock
    ):
        httpx_mock.add_response(json=DAILY_FORECAST_RESPONSE)

        await adapter.get_forecast_weather("Madrid", days=2)

        request = httpx_mock.get_request()
        assert request.url.path == "/v1/forecast"
        assert dict(request.url.params) == {
            "latitude": str(MADRID_COORDINATES.latitude),
            "longitude": str(MADRID_COORDINATES.longitude),
            "daily": "temperature_2m_min,temperature_2m_max,temperature_2m_mean",
            # Daily boundaries follow the location's timezone, not UTC.
            "timezone": "auto",
            "forecast_days": "2",
        }

    async def test_passes_country_code_to_geocoding(
        self, adapter, geocoding, httpx_mock
    ):
        httpx_mock.add_response(json=DAILY_FORECAST_RESPONSE)

        await adapter.get_forecast_weather("Madrid", days=2, country_code="ES")

        assert geocoding.country_codes == ["ES"]


class TestMalformedDailyForecast:
    """Validation of the external daily forecast payload."""

    @pytest.mark.parametrize(
        "payload",
        [
            {"latitude": 40.4, "longitude": -3.7},
            {**DAILY_FORECAST_RESPONSE, "daily": None},
            {**DAILY_FORECAST_RESPONSE, "daily": [DAILY_BLOCK]},
        ],
        ids=["missing", "null", "list"],
    )
    async def test_invalid_daily_block_raises_invalid_response_error(
        self, adapter, httpx_mock, payload
    ):
        httpx_mock.add_response(json=payload)

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=2)

    @pytest.mark.parametrize("variable", DAILY_BLOCK)
    async def test_missing_daily_variable_raises_invalid_response_error(
        self, adapter, httpx_mock, variable
    ):
        daily = {
            name: values for name, values in DAILY_BLOCK.items() if name != variable
        }
        httpx_mock.add_response(json={**DAILY_FORECAST_RESPONSE, "daily": daily})

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=2)

    @pytest.mark.parametrize("value", [None, "3.2"], ids=["null", "text"])
    @pytest.mark.parametrize("variable", DAILY_BLOCK)
    async def test_non_list_daily_variable_raises_invalid_response_error(
        self, adapter, httpx_mock, variable, value
    ):
        httpx_mock.add_response(json=daily_response_with(variable, value))

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=2)

    @pytest.mark.parametrize("variable", DAILY_BLOCK)
    async def test_lists_of_different_lengths_raise_invalid_response_error(
        self, adapter, httpx_mock, variable
    ):
        """Without this check, zip() would drop the days beyond the shortest list."""
        shorter = DAILY_BLOCK[variable][:1]
        httpx_mock.add_response(json=daily_response_with(variable, shorter))

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=2)

    @pytest.mark.parametrize(
        "temperature",
        [None, "3.2", True, float("nan"), float("inf"), 10**400],
        ids=["null", "numeric_text", "boolean", "nan", "infinity", "huge_integer"],
    )
    @pytest.mark.parametrize(
        "variable",
        ["temperature_2m_min", "temperature_2m_max", "temperature_2m_mean"],
    )
    async def test_invalid_temperature_raises_invalid_response_error(
        self, adapter, httpx_mock, variable, temperature
    ):
        # json.dumps writes NaN and Infinity, which pytest-httpx refuses in json=.
        payload = daily_response_with(variable, [DAILY_BLOCK[variable][0], temperature])
        httpx_mock.add_response(content=json.dumps(payload).encode())

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=2)

    async def test_day_without_data_before_the_last_raises_invalid_response_error(
        self, adapter, httpx_mock
    ):
        """Only the end of the forecast can be past the model's horizon."""
        daily = {
            name: list(reversed(values))
            for name, values in DAILY_BLOCK_WITH_DAY_WITHOUT_DATA.items()
        }
        httpx_mock.add_response(json={**DAILY_FORECAST_RESPONSE, "daily": daily})

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=3)

    async def test_forecast_without_any_data_raises_invalid_response_error(
        self, adapter, httpx_mock
    ):
        daily = {
            name: values[-1:]
            for name, values in DAILY_BLOCK_WITH_DAY_WITHOUT_DATA.items()
        }
        httpx_mock.add_response(json={**DAILY_FORECAST_RESPONSE, "daily": daily})

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=1)

    @pytest.mark.parametrize(
        "day",
        [None, "06/12/2026", "2026-12-06T00:00", 20261206],
        ids=["null", "day_first_text", "datetime_text", "number"],
    )
    async def test_invalid_date_raises_invalid_response_error(
        self, adapter, httpx_mock, day
    ):
        httpx_mock.add_response(json=daily_response_with("time", ["2026-12-06", day]))

        with pytest.raises(ProviderInvalidResponseError):
            await adapter.get_forecast_weather("Madrid", days=2)
