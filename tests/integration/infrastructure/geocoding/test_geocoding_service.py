"""Integration tests for GeocodingService against the HTTPX client contract.

Response shapes mirror the real Open-Meteo geocoding API, checked on 2026-11-06: an
unknown location returns HTTP 200 without a "results" key, not a 404. HTTP 400 is the
only error its documentation describes, so the other status codes tested here are
defensive. The name, region ("admin1") and country code of each result were checked
on 2026-11-28; the API omits fields that are empty.
"""

from datetime import timedelta
from typing import Any

import httpx
import pytest
from freezegun import freeze_time

from weather_analytics_dashboard.domain import (
    LocationNotFoundError,
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    ResolvedLocation,
)
from weather_analytics_dashboard.infrastructure.geocoding import (
    Coordinates,
    GeocodingService,
)
from weather_analytics_dashboard.infrastructure.http import HttpClient, RateLimiter

# High enough that no test reaches the local rate limit.
UNREACHABLE_RATE_LIMIT = 1_000_000
BASE_URL = "https://geocoding.test/v1"
CACHE_TTL_SECONDS = 10
MADRID_COORDINATES = Coordinates(latitude=40.4165, longitude=-3.70256)
MADRID_RESPONSE = {
    "results": [
        {
            "name": "Madrid",
            "latitude": 40.4165,
            "longitude": -3.70256,
            "admin1": "Madrid",
            "country_code": "ES",
        }
    ],
    "generationtime_ms": 0.26,
}
NO_RESULTS_RESPONSE = {"generationtime_ms": 0.06}


def search_url(location: str, country_code: str | None = None) -> httpx.URL:
    """Build the only URL the service may request for a location."""
    params: dict[str, str | int] = {"name": location, "count": 1}
    if country_code is not None:
        params["countryCode"] = country_code
    return httpx.URL(f"{BASE_URL}/search", params=params)


def add_location(
    httpx_mock, location: str, *, country_code: str | None = None, **response: Any
) -> None:
    """Register one response for a location, defaulting to a successful lookup."""
    response = response or {"json": MADRID_RESPONSE}
    httpx_mock.add_response(url=search_url(location, country_code), **response)


@pytest.fixture
async def httpx_client():
    """Create the HTTP client that GeocodingService receives by injection."""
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
def make_service(http_client):
    """Build a GeocodingService, letting each test override the cache settings."""

    def _make(
        cache_ttl_seconds: int = CACHE_TTL_SECONDS, cache_max_size: int = 10
    ) -> GeocodingService:
        return GeocodingService(
            http_client=http_client,
            base_url=BASE_URL,
            cache_ttl_seconds=cache_ttl_seconds,
            cache_max_size=cache_max_size,
        )

    return _make


@pytest.fixture
def service(make_service):
    """Provide a GeocodingService with the default test cache settings."""
    return make_service()


@pytest.fixture
def frozen_time():
    """Freeze the clock so cache expiry can be tested without waiting."""
    with freeze_time("2026-11-06 12:00:00", real_asyncio=True) as frozen:
        yield frozen


class TestResolve:
    """Successful location resolution."""

    async def test_returns_coordinates_of_first_result(self, service, httpx_mock):
        """Service should use the first result, as it requests only one."""
        add_location(
            httpx_mock,
            "Madrid",
            json={
                "results": [
                    {"name": "Madrid", "latitude": 40.4165, "longitude": -3.70256},
                    {"name": "Madrid", "latitude": 41.8895, "longitude": -93.8235},
                ]
            },
        )

        assert (await service.resolve("Madrid")).coordinates == MADRID_COORDINATES

    async def test_encodes_non_ascii_location_names(self, service, httpx_mock):
        """Service should send names with spaces and accents correctly encoded."""
        add_location(httpx_mock, "A Coruña")

        await service.resolve("A Coruña")

        assert httpx_mock.get_request().url.params["name"] == "A Coruña"

    async def test_strips_surrounding_whitespace_before_searching(
        self, service, httpx_mock
    ):
        """Service should not send surrounding whitespace to the API."""
        add_location(httpx_mock, "Madrid")

        assert (await service.resolve("  Madrid ")).coordinates == MADRID_COORDINATES

    async def test_accepts_coordinates_on_the_limits(self, service, httpx_mock):
        """Service should accept the extreme valid latitude and longitude."""
        add_location(
            httpx_mock,
            "Edge",
            json={"results": [{"name": "Edge", "latitude": 90, "longitude": -180}]},
        )

        assert (await service.resolve("Edge")).coordinates == Coordinates(
            latitude=90.0, longitude=-180.0
        )

    async def test_sends_country_code_when_given(self, service, httpx_mock):
        """Service should restrict the search to the requested country."""
        httpx_mock.add_response(json=MADRID_RESPONSE)

        await service.resolve("Madrid", country_code="ES")

        assert dict(httpx_mock.get_request().url.params) == {
            "name": "Madrid",
            "count": "1",
            "countryCode": "ES",
        }


class TestResolvedLocation:
    """Name, region and country code of the place found."""

    async def test_returns_name_region_and_country_code_of_first_result(
        self, service, httpx_mock
    ):
        """Service should describe the place found, not only its position."""
        add_location(httpx_mock, "Madrid")

        result = await service.resolve("Madrid")

        assert result.resolved_location == ResolvedLocation(
            name="Madrid", region="Madrid", country_code="ES"
        )

    async def test_returns_name_as_the_api_spells_it(self, service, httpx_mock):
        """Service should report the place found, not echo a partial request."""
        add_location(
            httpx_mock,
            "Lond",
            json={"results": [{"name": "London", "latitude": 51.5, "longitude": -0.1}]},
        )

        result = await service.resolve("Lond")

        assert result.resolved_location.name == "London"

    async def test_region_and_country_code_are_none_when_omitted(
        self, service, httpx_mock
    ):
        """Service should accept results without them, as the API omits empty fields."""
        add_location(
            httpx_mock,
            "Madrid",
            json={"results": [{"name": "Madrid", "latitude": 40.4, "longitude": -3.7}]},
        )

        result = await service.resolve("Madrid")

        assert result.resolved_location == ResolvedLocation(
            name="Madrid", region=None, country_code=None
        )


class TestLocationNotFound:
    """Locations the API cannot resolve."""

    @pytest.mark.parametrize(
        "payload",
        [NO_RESULTS_RESPONSE, {"results": []}],
        ids=["missing_results_key", "empty_results_list"],
    )
    async def test_raises_when_api_returns_no_results(
        self, service, httpx_mock, payload
    ):
        """Service should raise LocationNotFoundError naming the location."""
        add_location(httpx_mock, "Atlantis", json=payload)

        with pytest.raises(LocationNotFoundError) as exc_info:
            await service.resolve("Atlantis")

        assert exc_info.value.location == "Atlantis"

    @pytest.mark.parametrize("location", ["", "   "], ids=["empty", "whitespace"])
    async def test_raises_for_blank_location(self, service, httpx_mock, location):
        """Service should treat a blank location as not found."""
        add_location(httpx_mock, "", json=NO_RESULTS_RESPONSE)

        with pytest.raises(LocationNotFoundError):
            await service.resolve(location)


class TestErrorTranslation:
    """Translation of HTTP and transport failures to domain exceptions."""

    async def test_rate_limit_response_raises_rate_limit_error(
        self, service, httpx_mock
    ):
        """Service should translate HTTP 429 to ProviderRateLimitError."""
        add_location(httpx_mock, "Madrid", status_code=429)

        with pytest.raises(ProviderRateLimitError):
            await service.resolve("Madrid")

    @pytest.mark.parametrize("status_code", [400, 401, 404])
    async def test_client_error_raises_invalid_request_error(
        self, service, httpx_mock, status_code
    ):
        """Service should translate other 4xx to ProviderInvalidRequestError."""
        add_location(httpx_mock, "Madrid", status_code=status_code)

        with pytest.raises(ProviderInvalidRequestError):
            await service.resolve("Madrid")

    @pytest.mark.parametrize("status_code", [500, 503])
    async def test_server_error_raises_unavailable_error(
        self, service, httpx_mock, status_code
    ):
        """Service should translate 5xx to ProviderUnavailableError."""
        add_location(httpx_mock, "Madrid", status_code=status_code)

        with pytest.raises(ProviderUnavailableError):
            await service.resolve("Madrid")

    @pytest.mark.parametrize("status_code", [301, 302])
    async def test_redirect_raises_invalid_response_error(
        self, service, httpx_mock, status_code
    ):
        """Service should not read a redirect body, even if it looks valid."""
        add_location(
            httpx_mock, "Madrid", status_code=status_code, json=MADRID_RESPONSE
        )

        with pytest.raises(ProviderInvalidResponseError):
            await service.resolve("Madrid")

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
        self, service, httpx_mock, transport_error
    ):
        """Service should let the HttpClient's error through (retries are its own)."""
        httpx_mock.add_exception(transport_error, url=search_url("Madrid"))

        with pytest.raises(ProviderUnavailableError):
            await service.resolve("Madrid")

        assert len(httpx_mock.get_requests()) == 1


class TestMalformedResponse:
    """Validation of the external payload."""

    @pytest.mark.parametrize(
        "body",
        [b"<html>Bad gateway</html>", b"\xff"],
        ids=["html_page", "invalid_utf8"],
    )
    async def test_non_json_body_raises_invalid_response_error(
        self, service, httpx_mock, body
    ):
        """Service should reject a successful response that is not JSON."""
        add_location(httpx_mock, "Madrid", content=body)

        with pytest.raises(ProviderInvalidResponseError):
            await service.resolve("Madrid")

    async def test_undecodable_body_raises_invalid_response_error(
        self, service, httpx_mock
    ):
        """A body that does not match its Content-Encoding is a malformed response."""
        add_location(
            httpx_mock, "Madrid", headers={"Content-Encoding": "gzip"}, content=b"{}"
        )

        with pytest.raises(ProviderInvalidResponseError):
            await service.resolve("Madrid")

    @pytest.mark.parametrize(
        "payload",
        [
            [],
            {"results": "Madrid"},
            {"results": ["Madrid"]},
            {"results": [{}]},
            {"results": [{"name": "Madrid", "latitude": 40.4165}]},
            {"results": [{"name": "Madrid", "latitude": None, "longitude": -3.70256}]},
            {"results": [{"name": "Madrid", "latitude": "north", "longitude": -3.7}]},
            {"results": [{"name": "Madrid", "latitude": True, "longitude": -3.70256}]},
            {"results": [{"name": "Madrid", "latitude": 91, "longitude": -3.70256}]},
            {"results": [{"name": "Madrid", "latitude": 40.4165, "longitude": -181}]},
        ],
        ids=[
            "not_an_object",
            "results_not_a_list",
            "result_not_an_object",
            "empty_result",
            "missing_longitude",
            "null_latitude",
            "non_numeric_latitude",
            "boolean_latitude",
            "latitude_out_of_range",
            "longitude_out_of_range",
        ],
    )
    async def test_unexpected_payload_raises_invalid_response_error(
        self, service, httpx_mock, payload
    ):
        """Service should reject JSON that lacks usable coordinates."""
        add_location(httpx_mock, "Madrid", json=payload)

        with pytest.raises(ProviderInvalidResponseError):
            await service.resolve("Madrid")

    @pytest.mark.parametrize(
        "body",
        [
            b'{"results": [{"name": "Madrid", "latitude": NaN, "longitude": -3.7}]}',
            b'{"results": [{"name": "Rome", "latitude": 41, "longitude": Infinity}]}',
            b'{"results": [{"name": "Rome", "latitude": 41, "longitude": -Infinity}]}',
        ],
        ids=["nan", "infinity", "negative_infinity"],
    )
    async def test_non_finite_coordinate_raises_invalid_response_error(
        self, service, httpx_mock, body
    ):
        """Service should reject NaN and infinities, which Python's JSON accepts."""
        add_location(httpx_mock, "Madrid", content=body)

        with pytest.raises(ProviderInvalidResponseError):
            await service.resolve("Madrid")


class TestMalformedResolvedLocation:
    """Validation of the name, region and country code of the result."""

    @pytest.mark.parametrize(
        "fields",
        [
            {},
            {"name": None},
            {"name": 42},
            {"name": "Madrid", "admin1": None},
            {"name": "Madrid", "admin1": 13},
            {"name": "Madrid", "country_code": None},
            {"name": "Madrid", "country_code": 34},
        ],
        ids=[
            "missing_name",
            "null_name",
            "numeric_name",
            "null_region",
            "numeric_region",
            "null_country_code",
            "numeric_country_code",
        ],
    )
    async def test_unusable_place_fields_raise_invalid_response_error(
        self, service, httpx_mock, fields
    ):
        """Service should reject a required name or optional field that is not text.

        A missing region or country code is valid (the API omits empty fields), but a
        present one that is not text, null included, signals a change of format.
        """
        add_location(
            httpx_mock,
            "Madrid",
            json={"results": [{"latitude": 40.4, "longitude": -3.7, **fields}]},
        )

        with pytest.raises(ProviderInvalidResponseError):
            await service.resolve("Madrid")


class TestCache:
    """In-memory cache: TTL, FIFO eviction and what must not be stored."""

    async def test_repeated_lookup_is_served_from_cache(self, service, httpx_mock):
        """Service should call the API once for the same location."""
        add_location(httpx_mock, "Madrid")

        first = await service.resolve("Madrid")
        second = await service.resolve("Madrid")

        assert first.coordinates == second.coordinates == MADRID_COORDINATES
        assert len(httpx_mock.get_requests()) == 1

    async def test_cached_lookup_returns_the_whole_result(self, service, httpx_mock):
        """Service should cache the resolved location, not only the position."""
        add_location(httpx_mock, "Madrid")

        first = await service.resolve("Madrid")
        second = await service.resolve("Madrid")

        assert second == first
        assert second.resolved_location.name == "Madrid"
        assert len(httpx_mock.get_requests()) == 1

    async def test_same_name_in_different_countries_is_cached_separately(
        self, service, httpx_mock
    ):
        """Service should not serve Pamplona, Spain for Pamplona, Colombia."""
        add_location(httpx_mock, "Pamplona", country_code="ES")
        add_location(httpx_mock, "Pamplona", country_code="CO")

        await service.resolve("Pamplona", country_code="ES")
        await service.resolve("Pamplona", country_code="CO")

        assert len(httpx_mock.get_requests()) == 2

    async def test_same_name_with_and_without_country_is_cached_separately(
        self, service, httpx_mock
    ):
        """Service should not reuse an unfiltered match for a filtered lookup."""
        add_location(httpx_mock, "Pamplona")
        add_location(httpx_mock, "Pamplona", country_code="ES")

        await service.resolve("Pamplona")
        await service.resolve("Pamplona", country_code="ES")

        assert len(httpx_mock.get_requests()) == 2

    async def test_same_name_and_country_is_served_from_cache(
        self, service, httpx_mock
    ):
        """Service should call the API once for the same location and country."""
        add_location(httpx_mock, "Pamplona", country_code="ES")

        await service.resolve("Pamplona", country_code="ES")
        await service.resolve("Pamplona", country_code="ES")

        assert len(httpx_mock.get_requests()) == 1

    async def test_cache_ignores_case_and_surrounding_whitespace(
        self, service, httpx_mock
    ):
        """Service should treat spelling variants of a name as the same location."""
        add_location(httpx_mock, "Madrid")

        await service.resolve("Madrid")
        await service.resolve("  mADRID ")

        assert len(httpx_mock.get_requests()) == 1

    async def test_cache_ignores_country_code_case(self, service, httpx_mock):
        """Service should treat "es" and "ES" as the same country."""
        add_location(httpx_mock, "Pamplona", country_code="es")

        await service.resolve("Pamplona", country_code="es")
        await service.resolve("Pamplona", country_code="ES")

        assert len(httpx_mock.get_requests()) == 1

    async def test_entry_is_valid_just_before_ttl(
        self, service, httpx_mock, frozen_time
    ):
        """Service should keep using an entry until its TTL is reached."""
        add_location(httpx_mock, "Madrid")

        await service.resolve("Madrid")
        frozen_time.tick(timedelta(seconds=CACHE_TTL_SECONDS - 1))
        await service.resolve("Madrid")

        assert len(httpx_mock.get_requests()) == 1

    async def test_entry_expires_at_exact_ttl(self, service, httpx_mock, frozen_time):
        """Service should call the API again once the TTL is reached."""
        add_location(httpx_mock, "Madrid")
        add_location(httpx_mock, "Madrid")

        await service.resolve("Madrid")
        frozen_time.tick(timedelta(seconds=CACHE_TTL_SECONDS))
        await service.resolve("Madrid")

        assert len(httpx_mock.get_requests()) == 2

    async def test_zero_ttl_disables_cache(self, make_service, httpx_mock):
        """Service should not cache when the TTL is 0, as the setting documents."""
        add_location(httpx_mock, "Madrid")
        add_location(httpx_mock, "Madrid")
        service = make_service(cache_ttl_seconds=0)

        await service.resolve("Madrid")
        await service.resolve("Madrid")

        assert len(httpx_mock.get_requests()) == 2

    async def test_full_cache_evicts_oldest_entry(self, make_service, httpx_mock):
        """Service should evict the oldest entry and keep the newer ones."""
        add_location(httpx_mock, "Madrid")
        add_location(httpx_mock, "Paris")
        add_location(httpx_mock, "Rome")
        add_location(httpx_mock, "Madrid")
        service = make_service(cache_max_size=2)

        await service.resolve("Madrid")
        await service.resolve("Paris")
        await service.resolve("Rome")
        await service.resolve("Rome")
        await service.resolve("Madrid")

        assert len(httpx_mock.get_requests()) == 4

    async def test_eviction_order_ignores_reads(self, make_service, httpx_mock):
        """Service should evict by insertion order (FIFO), not by last use (LRU)."""
        add_location(httpx_mock, "Madrid")
        add_location(httpx_mock, "Paris")
        add_location(httpx_mock, "Rome")
        add_location(httpx_mock, "Madrid")
        service = make_service(cache_max_size=2)

        await service.resolve("Madrid")
        await service.resolve("Paris")
        await service.resolve("Madrid")  # A read must not protect the entry
        await service.resolve("Rome")
        await service.resolve("Madrid")

        assert len(httpx_mock.get_requests()) == 4

    async def test_refreshing_expired_entry_keeps_valid_entries(
        self, make_service, httpx_mock, frozen_time
    ):
        """Service should not evict a valid entry to replace an expired one."""
        add_location(httpx_mock, "Madrid")
        add_location(httpx_mock, "Paris")
        add_location(httpx_mock, "Madrid")
        service = make_service(cache_max_size=2)

        await service.resolve("Madrid")
        frozen_time.tick(timedelta(seconds=CACHE_TTL_SECONDS - 1))
        await service.resolve("Paris")
        frozen_time.tick(timedelta(seconds=1))
        await service.resolve("Madrid")  # Expired: refreshed from the API
        await service.resolve("Paris")  # Still valid: must not reach the API

        assert len(httpx_mock.get_requests()) == 3

    async def test_refreshed_entry_counts_as_newest_for_eviction(
        self, make_service, httpx_mock, frozen_time
    ):
        """Service should not leave a refreshed entry in its old eviction position."""
        add_location(httpx_mock, "Madrid")
        add_location(httpx_mock, "Paris")
        add_location(httpx_mock, "Madrid")
        add_location(httpx_mock, "Rome")
        add_location(httpx_mock, "Oslo")
        service = make_service(cache_max_size=3)

        await service.resolve("Madrid")
        frozen_time.tick(timedelta(seconds=CACHE_TTL_SECONDS - 1))
        await service.resolve("Paris")
        frozen_time.tick(timedelta(seconds=1))
        await service.resolve("Madrid")  # Expired: refreshed, now newer than Paris
        await service.resolve("Rome")
        await service.resolve("Oslo")  # Cache full: must evict Paris, not Madrid
        await service.resolve("Madrid")

        assert len(httpx_mock.get_requests()) == 5

    async def test_not_found_is_not_cached(self, service, httpx_mock):
        """Service should look up an unknown location again on the next call."""
        add_location(httpx_mock, "Atlantis", json=NO_RESULTS_RESPONSE)
        add_location(httpx_mock, "Atlantis", json=NO_RESULTS_RESPONSE)

        for _ in range(2):
            with pytest.raises(LocationNotFoundError):
                await service.resolve("Atlantis")

        assert len(httpx_mock.get_requests()) == 2

    async def test_failure_is_not_cached(self, service, httpx_mock):
        """Service should recover on the next call after a provider failure."""
        add_location(httpx_mock, "Madrid", status_code=503)
        add_location(httpx_mock, "Madrid")

        with pytest.raises(ProviderUnavailableError):
            await service.resolve("Madrid")

        assert (await service.resolve("Madrid")).coordinates == MADRID_COORDINATES
