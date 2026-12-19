"""Unit tests for the fixed-window RateLimiter."""

import pytest

from weather_analytics_dashboard.infrastructure.http import RateLimiter

WINDOW_SECONDS = 60
LIMIT = 3

# Cases
# - allows requests up to the limit within a window
# - rejects the request after the limit, and keeps rejecting until the window ends
# - a rejected request does not extend or restart the window
# - the window ends exactly WINDOW_SECONDS after its first request
# - when it ends, requests are allowed again and the count starts from zero
# - the window starts at the first request, not at construction
# - a limit of 1
# - exposes the limit


class FakeClock:
    """A clock that only moves when the test says so."""

    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    """Create the clock the limiter reads."""
    return FakeClock()


@pytest.fixture
def limiter(clock) -> RateLimiter:
    """Build a limiter that allows LIMIT requests per window."""
    return RateLimiter(LIMIT, clock=clock)


class TestWithinAWindow:
    """Requests are counted inside one window."""

    def test_allows_requests_up_to_the_limit(self, limiter):
        results = [limiter.try_acquire() for _ in range(LIMIT)]

        assert results == [True] * LIMIT

    def test_rejects_the_request_after_the_limit(self, limiter):
        for _ in range(LIMIT):
            limiter.try_acquire()

        assert limiter.try_acquire() is False

    def test_keeps_rejecting_until_the_window_ends(self, limiter, clock):
        for _ in range(LIMIT):
            limiter.try_acquire()

        clock.now += WINDOW_SECONDS - 1
        assert limiter.try_acquire() is False
        assert limiter.try_acquire() is False

    def test_a_rejected_request_does_not_restart_the_window(self, limiter, clock):
        for _ in range(LIMIT):
            limiter.try_acquire()
        clock.now += WINDOW_SECONDS - 1
        limiter.try_acquire()

        clock.now += 1

        assert limiter.try_acquire() is True

    def test_a_limit_of_one_allows_a_single_request(self, clock):
        limiter = RateLimiter(1, clock=clock)

        assert [limiter.try_acquire(), limiter.try_acquire()] == [True, False]


class TestNewWindow:
    """The count starts again when the window ends."""

    def test_allows_requests_again_when_the_window_ends(self, limiter, clock):
        for _ in range(LIMIT):
            limiter.try_acquire()

        clock.now += WINDOW_SECONDS

        assert limiter.try_acquire() is True

    def test_the_count_does_not_carry_over(self, limiter, clock):
        for _ in range(LIMIT):
            limiter.try_acquire()
        clock.now += WINDOW_SECONDS

        results = [limiter.try_acquire() for _ in range(LIMIT + 1)]

        assert results == [True] * LIMIT + [False]

    def test_the_new_window_starts_at_its_first_request(self, limiter, clock):
        limiter.try_acquire()
        clock.now += WINDOW_SECONDS * 10
        for _ in range(LIMIT):
            limiter.try_acquire()

        clock.now += WINDOW_SECONDS - 1
        assert limiter.try_acquire() is False

        clock.now += 1
        assert limiter.try_acquire() is True

    def test_the_window_starts_at_the_first_request_not_at_construction(self, clock):
        limiter = RateLimiter(LIMIT, clock=clock)
        clock.now += WINDOW_SECONDS * 5
        for _ in range(LIMIT):
            limiter.try_acquire()

        clock.now += WINDOW_SECONDS - 1

        assert limiter.try_acquire() is False


class TestLimit:
    """The configured limit can be read back."""

    def test_exposes_the_limit(self, limiter):
        assert limiter.requests_per_minute == LIMIT
