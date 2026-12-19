"""Integration tests for HttpClient: error translation and retries with backoff."""

import logging
import re

import httpx
import pytest

from weather_analytics_dashboard.domain import (
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from weather_analytics_dashboard.infrastructure.http import HttpClient, RateLimiter

URL = "https://provider.test/v1/data"
PARAMS = {"name": "Madrid", "count": 1, "latitude": 40.5}
API_NAME = "Weather API"
BODY = {"value": 42}
INITIAL_WAIT_SECONDS = 1
MAX_WAIT_SECONDS = 10
# High enough that a test which does not care about the rate limit never hits it.
UNREACHABLE_LIMIT = 1_000_000
# Far deeper than Python's recursion limit, so the JSON parser cannot follow it.
TOO_DEEP_NESTING = 100_000
# A wait that no other number in a log line can match by accident.
DISTINCTIVE_WAIT_SECONDS = 2.5

# Cases
#
# Success
# - returns the decoded JSON body, whatever its shape
# - sends the given params to the given URL
#
# Error translation (one request each, with the exact type and message)
# - transport errors (connect error, timeout) -> ProviderUnavailableError
# - undecodable body -> ProviderInvalidResponseError
# - HTTP 429 -> ProviderRateLimitError
# - other 4xx -> ProviderInvalidRequestError
# - 5xx -> ProviderUnavailableError
# - 1xx/3xx (redirects are not followed) -> ProviderInvalidResponseError
# - body that is not JSON -> ProviderInvalidResponseError
# - JSON nested too deep to parse -> ProviderInvalidResponseError
# - the api_name given per call prefixes the message
#
# Retries
# - transport errors and 5xx are retried; the call succeeds on a later attempt
# - 4xx, 429, 3xx, non-JSON and undecodable bodies are never retried
# - exhausted retries raise the last domain error, not tenacity's RetryError
# - total attempts = max_retries + 1; max_retries=0 makes a single attempt
#
# Backoff
# - waits double from initial_wait_seconds: [1, 2]
# - initial_wait_seconds=0 waits [0, 0]
# - no wait is longer than max_wait_seconds, however many retries
# - no sleep when the first attempt succeeds
#
# Logging
# - one WARNING per retry: API, reason, attempt out of total, wait
# - no warning without a retry
#
# Rate limit
# - when the limiter is full no request is made, with the exact error
# - every retry counts as a request: the limit can stop a retry sequence
# - the local rate limit error is not retried
#
# Ownership
# - the httpx client it was given stays open


@pytest.fixture
async def httpx_client():
    """Create the httpx client the HttpClient receives, as bootstrap does."""
    async with httpx.AsyncClient(follow_redirects=False) as client:
        yield client


@pytest.fixture
def waits() -> list[float]:
    """Collect the waits the HttpClient asks for instead of sleeping."""
    return []


@pytest.fixture
def make_client(httpx_client, waits):
    """Build an HttpClient whose sleep records the waits."""

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    def _make(
        max_retries: int = 0,
        initial_wait_seconds: float = INITIAL_WAIT_SECONDS,
        max_wait_seconds: float = MAX_WAIT_SECONDS,
        rate_limiter: RateLimiter | None = None,
    ) -> HttpClient:
        return HttpClient(
            httpx_client,
            max_retries=max_retries,
            initial_wait_seconds=initial_wait_seconds,
            max_wait_seconds=max_wait_seconds,
            rate_limiter=rate_limiter or RateLimiter(UNREACHABLE_LIMIT),
            sleep=fake_sleep,
        )

    return _make


def message_of(error: pytest.ExceptionInfo[Exception]) -> str:
    """Return the text of a raised exception."""
    return str(error.value)


TRANSIENT_FAILURES = [
    pytest.param({"exception": httpx.ConnectError("refused")}, id="connect_error"),
    pytest.param({"exception": httpx.ReadTimeout("slow")}, id="read_timeout"),
    pytest.param({"status_code": 500}, id="http_500"),
    pytest.param({"status_code": 503}, id="http_503"),
]

PERMANENT_FAILURES = [
    pytest.param({"status_code": 400}, ProviderInvalidRequestError, id="http_400"),
    pytest.param({"status_code": 404}, ProviderInvalidRequestError, id="http_404"),
    pytest.param({"status_code": 429}, ProviderRateLimitError, id="http_429"),
    pytest.param({"status_code": 302}, ProviderInvalidResponseError, id="http_302"),
    pytest.param(
        {"content": b"<html>not json</html>"},
        ProviderInvalidResponseError,
        id="non_json",
    ),
    pytest.param(
        {"headers": {"Content-Encoding": "gzip"}, "content": b"{}"},
        ProviderInvalidResponseError,
        id="undecodable",
    ),
]


def register(httpx_mock, failure: dict) -> None:
    """Register one failing attempt, an exception or a response."""
    if "exception" in failure:
        httpx_mock.add_exception(failure["exception"])
    else:
        httpx_mock.add_response(**failure)


class TestSuccess:
    """A successful request returns the decoded body."""

    async def test_returns_the_decoded_json_body(self, make_client, httpx_mock):
        httpx_mock.add_response(json=BODY)

        result = await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert result == BODY

    # Raw content: pytest-httpx reads json=None as "no JSON" and sends an empty body.
    @pytest.mark.parametrize(
        ("content", "body"),
        [(b"[1, 2]", [1, 2]), (b'"sunny"', "sunny"), (b"3", 3), (b"null", None)],
    )
    async def test_returns_a_body_that_is_not_an_object_unchecked(
        self, make_client, httpx_mock, content, body
    ):
        httpx_mock.add_response(content=content)

        result = await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert result == body

    async def test_sends_the_params_to_the_url(self, make_client, httpx_mock):
        httpx_mock.add_response(url=httpx.URL(URL, params=PARAMS), json=BODY)

        await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        request = httpx_mock.get_requests()[0]
        assert request.method == "GET"
        assert dict(request.url.params) == {
            "name": "Madrid",
            "count": "1",
            "latitude": "40.5",
        }
        assert request.url.copy_with(query=None) == httpx.URL(URL)


class TestErrorTranslation:
    """Failures become domain exceptions with the API name in their message."""

    @pytest.mark.parametrize(
        ("error", "reason"),
        [
            (httpx.ConnectError("refused"), "ConnectError"),
            (httpx.ReadTimeout("slow"), "ReadTimeout"),
        ],
        ids=["connect_error", "read_timeout"],
    )
    async def test_transport_error_raises_unavailable(
        self, make_client, httpx_mock, error, reason
    ):
        httpx_mock.add_exception(error)

        with pytest.raises(ProviderUnavailableError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised) == f"{API_NAME} unreachable: {reason}"

    async def test_undecodable_body_raises_invalid_response(
        self, make_client, httpx_mock
    ):
        httpx_mock.add_response(headers={"Content-Encoding": "gzip"}, content=b"{}")

        with pytest.raises(ProviderInvalidResponseError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised).startswith(
            f"{API_NAME} returned an undecodable body: "
        )

    async def test_http_429_raises_rate_limit(self, make_client, httpx_mock):
        httpx_mock.add_response(status_code=429)

        with pytest.raises(ProviderRateLimitError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised) == f"{API_NAME} answered HTTP 429"

    @pytest.mark.parametrize("status", [400, 401, 403, 404, 422])
    async def test_other_4xx_raises_invalid_request(
        self, make_client, httpx_mock, status
    ):
        httpx_mock.add_response(status_code=status)

        with pytest.raises(ProviderInvalidRequestError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised) == f"{API_NAME} rejected the request: HTTP {status}"

    @pytest.mark.parametrize("status", [500, 502, 503, 504])
    async def test_5xx_raises_unavailable(self, make_client, httpx_mock, status):
        httpx_mock.add_response(status_code=status)

        with pytest.raises(ProviderUnavailableError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised) == f"{API_NAME} failed: HTTP {status}"

    async def test_informational_response_raises_invalid_response(
        self, make_client, httpx_mock
    ):
        httpx_mock.add_response(status_code=103)

        with pytest.raises(ProviderInvalidResponseError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised) == f"{API_NAME} returned an unexpected HTTP 103"

    @pytest.mark.parametrize("status", [301, 302, 304, 307])
    async def test_redirect_raises_invalid_response(
        self, make_client, httpx_mock, status
    ):
        httpx_mock.add_response(status_code=status, headers={"Location": URL})

        with pytest.raises(ProviderInvalidResponseError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised) == f"{API_NAME} returned an unexpected HTTP {status}"

    async def test_non_json_body_raises_invalid_response(self, make_client, httpx_mock):
        httpx_mock.add_response(content=b"<html>maintenance</html>")

        with pytest.raises(ProviderInvalidResponseError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert (
            message_of(raised)
            == f"{API_NAME} returned a non-JSON body: JSONDecodeError"
        )

    async def test_json_nested_too_deep_raises_invalid_response(
        self, make_client, httpx_mock
    ):
        httpx_mock.add_response(content=b"[" * TOO_DEEP_NESTING)

        with pytest.raises(ProviderInvalidResponseError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=API_NAME)

        assert (
            message_of(raised) == f"{API_NAME} returned a non-JSON body: RecursionError"
        )

    @pytest.mark.parametrize("api_name", ["Weather API", "Geocoding API"])
    async def test_message_starts_with_the_api_name_of_the_call(
        self, make_client, httpx_mock, api_name
    ):
        httpx_mock.add_response(status_code=404)

        with pytest.raises(ProviderInvalidRequestError) as raised:
            await make_client().get_json(URL, PARAMS, api_name=api_name)

        assert message_of(raised) == f"{api_name} rejected the request: HTTP 404"


class TestRetries:
    """Only transient failures are retried."""

    @pytest.mark.parametrize("failure", TRANSIENT_FAILURES)
    async def test_transient_failure_is_retried_until_it_succeeds(
        self, make_client, httpx_mock, failure
    ):
        register(httpx_mock, failure)
        httpx_mock.add_response(json=BODY)

        result = await make_client(max_retries=1).get_json(
            URL, PARAMS, api_name=API_NAME
        )

        assert result == BODY
        assert len(httpx_mock.get_requests()) == 2

    async def test_several_transient_failures_in_a_row_are_retried(
        self, make_client, httpx_mock
    ):
        httpx_mock.add_exception(httpx.ConnectError("refused"))
        httpx_mock.add_response(status_code=503)
        httpx_mock.add_response(json=BODY)

        result = await make_client(max_retries=2).get_json(
            URL, PARAMS, api_name=API_NAME
        )

        assert result == BODY
        assert len(httpx_mock.get_requests()) == 3

    @pytest.mark.parametrize(("failure", "expected"), PERMANENT_FAILURES)
    async def test_permanent_failure_is_not_retried(
        self, make_client, httpx_mock, failure, expected, waits
    ):
        register(httpx_mock, failure)

        with pytest.raises(expected):
            await make_client(max_retries=3).get_json(URL, PARAMS, api_name=API_NAME)

        assert len(httpx_mock.get_requests()) == 1
        assert waits == []

    async def test_exhausted_retries_raise_the_last_error(
        self, make_client, httpx_mock
    ):
        httpx_mock.add_exception(httpx.ConnectError("refused"))
        httpx_mock.add_response(status_code=502)
        httpx_mock.add_response(status_code=503)

        with pytest.raises(ProviderUnavailableError) as raised:
            await make_client(max_retries=2).get_json(URL, PARAMS, api_name=API_NAME)

        assert message_of(raised) == f"{API_NAME} failed: HTTP 503"
        assert len(httpx_mock.get_requests()) == 3

    async def test_max_retries_zero_makes_a_single_attempt(
        self, make_client, httpx_mock, waits
    ):
        httpx_mock.add_response(status_code=500)

        with pytest.raises(ProviderUnavailableError):
            await make_client(max_retries=0).get_json(URL, PARAMS, api_name=API_NAME)

        assert len(httpx_mock.get_requests()) == 1
        assert waits == []


class TestBackoff:
    """The waits between attempts grow exponentially."""

    async def test_waits_double_from_the_initial_wait(
        self, make_client, httpx_mock, waits
    ):
        httpx_mock.add_response(status_code=500)
        httpx_mock.add_response(status_code=500)
        httpx_mock.add_response(status_code=500)

        with pytest.raises(ProviderUnavailableError):
            await make_client(max_retries=2, initial_wait_seconds=1).get_json(
                URL, PARAMS, api_name=API_NAME
            )

        assert waits == [1, 2]

    async def test_waits_scale_with_the_initial_wait(
        self, make_client, httpx_mock, waits
    ):
        for _ in range(4):
            httpx_mock.add_response(status_code=500)

        with pytest.raises(ProviderUnavailableError):
            await make_client(max_retries=3, initial_wait_seconds=0.5).get_json(
                URL, PARAMS, api_name=API_NAME
            )

        assert waits == [0.5, 1, 2]

    async def test_zero_initial_wait_never_waits(self, make_client, httpx_mock, waits):
        for _ in range(3):
            httpx_mock.add_response(status_code=500)

        with pytest.raises(ProviderUnavailableError):
            await make_client(max_retries=2, initial_wait_seconds=0).get_json(
                URL, PARAMS, api_name=API_NAME
            )

        assert waits == [0, 0]

    async def test_no_wait_is_longer_than_the_cap(self, make_client, httpx_mock, waits):
        for _ in range(6):
            httpx_mock.add_response(status_code=500)

        with pytest.raises(ProviderUnavailableError):
            await make_client(max_retries=5, initial_wait_seconds=1).get_json(
                URL, PARAMS, api_name=API_NAME
            )

        assert waits == [1, 2, 4, 8, MAX_WAIT_SECONDS]

    async def test_an_initial_wait_above_the_cap_is_capped(
        self, make_client, httpx_mock, waits
    ):
        httpx_mock.add_response(status_code=500)
        httpx_mock.add_response(status_code=500)

        with pytest.raises(ProviderUnavailableError):
            await make_client(
                max_retries=1, initial_wait_seconds=MAX_WAIT_SECONDS * 6
            ).get_json(URL, PARAMS, api_name=API_NAME)

        assert waits == [MAX_WAIT_SECONDS]

    async def test_no_sleep_when_the_first_attempt_succeeds(
        self, make_client, httpx_mock, waits
    ):
        httpx_mock.add_response(json=BODY)

        await make_client(max_retries=2).get_json(URL, PARAMS, api_name=API_NAME)

        assert waits == []


class TestLogging:
    """Each retry leaves one warning line."""

    async def test_each_retry_logs_one_warning_with_its_details(
        self, make_client, httpx_mock, caplog
    ):
        httpx_mock.add_response(status_code=503)
        httpx_mock.add_response(status_code=503)
        httpx_mock.add_response(json=BODY)

        with caplog.at_level(logging.WARNING):
            await make_client(
                max_retries=2, initial_wait_seconds=DISTINCTIVE_WAIT_SECONDS
            ).get_json(URL, PARAMS, api_name=API_NAME)

        warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert len(warnings) == 2
        first, second = (record.getMessage() for record in warnings)
        for message in (first, second):
            assert API_NAME in message
            assert f"{API_NAME} failed: HTTP 503" in message
        assert "1/3" in first
        assert "2.5" in first
        assert "2/3" in second
        assert re.search(r"\b5(\.0)?\b", second)

    async def test_no_warning_without_a_retry(self, make_client, httpx_mock, caplog):
        httpx_mock.add_response(json=BODY)

        with caplog.at_level(logging.WARNING):
            await make_client(max_retries=2).get_json(URL, PARAMS, api_name=API_NAME)

        assert caplog.records == []


class TestRateLimit:
    """The local rate limit is consulted before every attempt."""

    async def test_no_request_is_made_when_the_limiter_is_full(
        self, make_client, httpx_mock
    ):
        limiter = RateLimiter(1)
        limiter.try_acquire()

        with pytest.raises(ProviderRateLimitError) as raised:
            await make_client(rate_limiter=limiter).get_json(
                URL, PARAMS, api_name=API_NAME
            )

        assert message_of(raised) == (
            f"{API_NAME} not called: local rate limit of 1 requests per minute reached"
        )
        assert httpx_mock.get_requests() == []

    async def test_the_message_names_the_api_and_the_limit_of_the_call(
        self, make_client, httpx_mock
    ):
        limiter = RateLimiter(5)
        for _ in range(5):
            limiter.try_acquire()

        with pytest.raises(ProviderRateLimitError) as raised:
            await make_client(rate_limiter=limiter).get_json(
                URL, PARAMS, api_name="Geocoding API"
            )

        assert message_of(raised) == (
            "Geocoding API not called: local rate limit of 5 requests per minute "
            "reached"
        )

    async def test_a_request_within_the_limit_is_made(self, make_client, httpx_mock):
        httpx_mock.add_response(json=BODY)

        result = await make_client(rate_limiter=RateLimiter(1)).get_json(
            URL, PARAMS, api_name=API_NAME
        )

        assert result == BODY

    async def test_each_retry_counts_as_a_request(self, make_client, httpx_mock):
        httpx_mock.add_response(status_code=503)
        httpx_mock.add_response(status_code=503)

        with pytest.raises(ProviderRateLimitError) as raised:
            await make_client(max_retries=2, rate_limiter=RateLimiter(2)).get_json(
                URL, PARAMS, api_name=API_NAME
            )

        assert "local rate limit of 2 requests per minute" in message_of(raised)
        assert len(httpx_mock.get_requests()) == 2

    async def test_the_local_limit_error_is_not_retried(
        self, make_client, httpx_mock, waits
    ):
        httpx_mock.add_response(status_code=503)

        with pytest.raises(ProviderRateLimitError):
            await make_client(max_retries=3, rate_limiter=RateLimiter(1)).get_json(
                URL, PARAMS, api_name=API_NAME
            )

        # One wait only: the one after the 503, before the limit stopped the retry.
        assert waits == [INITIAL_WAIT_SECONDS]
        assert len(httpx_mock.get_requests()) == 1


class TestOwnership:
    """The HttpClient does not own the httpx client."""

    async def test_does_not_close_the_httpx_client(
        self, make_client, httpx_client, httpx_mock
    ):
        httpx_mock.add_response(status_code=500)

        with pytest.raises(ProviderUnavailableError):
            await make_client(max_retries=0).get_json(URL, PARAMS, api_name=API_NAME)

        assert not httpx_client.is_closed
