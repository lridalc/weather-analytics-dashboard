"""Fixed-window request counter that protects the quota of the external APIs."""

import time
from collections.abc import Callable

WINDOW_SECONDS = 60


class RateLimiter:
    """Allow at most a number of requests per fixed one-minute window.

    The window starts at the first request after the previous window ended, so an
    idle limiter does not spend its quota. It never waits: a full window rejects
    the request at once, because the callers prefer a fast error to a queue.
    """

    def __init__(
        self,
        requests_per_minute: int,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Create a limiter with an empty window.

        Args:
            requests_per_minute: Requests allowed in each window.
            clock: Returns the current time in seconds; injected so tests control it.
        """
        self._requests_per_minute = requests_per_minute
        self._clock = clock
        self._window_end = 0.0
        self._count = 0

    @property
    def requests_per_minute(self) -> int:
        """Requests allowed in each window."""
        return self._requests_per_minute

    def try_acquire(self) -> bool:
        """Record a request if the current window has room for it.

        Returns:
            True if the request is allowed and was counted, False if the window
            is full. The caller decides which error a rejection becomes.
        """
        now = self._clock()
        if self._count == 0 or now >= self._window_end:
            self._window_end = now + WINDOW_SECONDS
            self._count = 0
        if self._count >= self._requests_per_minute:
            return False
        self._count += 1
        return True
