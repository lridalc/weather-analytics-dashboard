"""HTTP client shared by every outbound call: translation, retries, rate limit."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Mapping

import httpx
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from weather_analytics_dashboard.domain import (
    ProviderInvalidRequestError,
    ProviderInvalidResponseError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)

from .rate_limiter import RateLimiter

logger = logging.getLogger(__name__)

# The first request is not a retry: total attempts = retries + this one.
FIRST_ATTEMPT = 1

type RequestParams = Mapping[str, str | int | float]


class HttpClient:
    """Send GET requests to external APIs and return their decoded JSON body.

    It is the one place every outbound call goes through, so that the translation
    of failures into domain exceptions, the retries and the rate limit are written
    once and not once per service. It does not own the ``httpx`` client: whoever
    created it closes it.

    Every attempt, retries included, first asks the shared ``RateLimiter``, because
    each one is a real call that spends quota. If the limit is reached no request
    is made and the call fails with ``ProviderRateLimitError``, which is not
    retried.

    Only transient failures are retried, those that become
    ``ProviderUnavailableError`` (transport errors and 5xx). A 4xx or an invalid
    response would fail the same way again, and retrying a 429 would spend more of
    the quota that caused it.
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        max_retries: int,
        initial_wait_seconds: float,
        max_wait_seconds: float,
        rate_limiter: RateLimiter,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        """Store the collaborators and the retry policy.

        Args:
            client: The ``httpx`` client to send requests with; not closed here.
            max_retries: Retries after the first attempt; 0 makes a single attempt.
            initial_wait_seconds: Wait before the first retry; it doubles each
                time. 0 means no waiting.
            max_wait_seconds: Longest wait between attempts, so that doubling
                stops growing however many retries there are.
            rate_limiter: Global limit shared by every call made through this client.
            sleep: Coroutine function that waits; injected so tests do not sleep.
        """
        self._client = client
        self._max_retries = max_retries
        self._initial_wait_seconds = initial_wait_seconds
        self._max_wait_seconds = max_wait_seconds
        self._rate_limiter = rate_limiter
        self._sleep = sleep

    async def get_json(
        self, url: str, params: RequestParams, *, api_name: str
    ) -> object:
        """GET a URL and return its decoded JSON body, whose shape is unchecked.

        Args:
            url: The URL to request, without its query string.
            params: The query string parameters.
            api_name: Name of the external API, used to start every message and
                log line (for example "Weather API").

        Returns:
            The decoded JSON body.

        Raises:
            ProviderUnavailableError: A transport error (including timeouts) or a
                5xx response, after the retries are exhausted.
            ProviderRateLimitError: The API answered HTTP 429, or the local rate
                limit was reached and no request was made.
            ProviderInvalidRequestError: The API answered any other 4xx.
            ProviderInvalidResponseError: The response was a 1xx or 3xx, had an
                undecodable body or a body that is not JSON.
        """
        retrying = AsyncRetrying(
            stop=stop_after_attempt(self._max_retries + FIRST_ATTEMPT),
            wait=wait_exponential(
                multiplier=self._initial_wait_seconds, max=self._max_wait_seconds
            ),
            retry=retry_if_exception_type(ProviderUnavailableError),
            before_sleep=self._log_retry,
            sleep=self._sleep,
            reraise=True,
        )
        return await retrying(self._attempt, url, params, api_name)

    async def _attempt(self, url: str, params: RequestParams, api_name: str) -> object:
        """Make one request, if the rate limit allows it, and translate its outcome."""
        if not self._rate_limiter.try_acquire():
            raise ProviderRateLimitError(
                f"{api_name} not called: local rate limit of "
                f"{self._rate_limiter.requests_per_minute} requests per minute reached"
            )
        try:
            response = await self._client.get(url, params=params)
        except httpx.DecodingError as error:
            raise ProviderInvalidResponseError(
                f"{api_name} returned an undecodable body: {type(error).__name__}"
            ) from error
        except httpx.TransportError as error:
            raise ProviderUnavailableError(
                f"{api_name} unreachable: {type(error).__name__}"
            ) from error
        _raise_for_error_status(response, api_name)
        return _decode_json(response, api_name)

    def _log_retry(self, state: RetryCallState) -> None:
        """Log why an attempt failed and how long it waits before the next.

        The reason is the domain error message, which already names the API.
        """
        outcome = state.outcome
        reason = outcome.exception() if outcome is not None else None
        logger.warning(
            "Retrying in %s s after attempt %s/%s failed: %s",
            state.upcoming_sleep,
            state.attempt_number,
            self._max_retries + FIRST_ATTEMPT,
            reason,
        )


def _raise_for_error_status(response: httpx.Response, api_name: str) -> None:
    """Translate any non-2xx response into the matching domain exception."""
    if response.status_code == httpx.codes.TOO_MANY_REQUESTS:
        raise ProviderRateLimitError(f"{api_name} answered HTTP 429")
    if response.is_client_error:
        raise ProviderInvalidRequestError(
            f"{api_name} rejected the request: HTTP {response.status_code}"
        )
    if response.is_server_error:
        raise ProviderUnavailableError(
            f"{api_name} failed: HTTP {response.status_code}"
        )
    if not response.is_success:  # 1xx or 3xx: redirects are not followed
        raise ProviderInvalidResponseError(
            f"{api_name} returned an unexpected HTTP {response.status_code}"
        )


def _decode_json(response: httpx.Response, api_name: str) -> object:
    """Parse the response body, whose shape is still unchecked."""
    try:
        return response.json()
    # ValueError: JSONDecodeError or UnicodeDecodeError. RecursionError: nesting
    # deeper than the parser can follow, which only a broken provider sends.
    except (ValueError, RecursionError) as error:
        raise ProviderInvalidResponseError(
            f"{api_name} returned a non-JSON body: {type(error).__name__}"
        ) from error
