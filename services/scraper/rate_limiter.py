"""
Client Rate Limiter for Outbound HTTP Requests

Thread-safe rate limiting for external API clients (ATS boards, etc.).
Copied from main app's client_rate_limiter.py for microservice use.
"""
import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import List, Optional


class ClientRateLimiter(ABC):
    """
    Abstract base class for outbound client rate limiting.
    """

    @abstractmethod
    async def acquire(self) -> None:
        """Acquire permission to make a request. Blocks if rate limited."""
        pass


class InMemoryRateLimiter(ClientRateLimiter):
    """
    In-memory rate limiter for outbound HTTP clients.

    Supports two patterns:
    - Sliding window: max N requests per M seconds
    - Min delay: at least N seconds between requests

    Thread-safe using asyncio.Lock to prevent race conditions
    when multiple coroutines make concurrent requests.

    Usage:
        # Sliding window: 50 requests per minute
        limiter = InMemoryRateLimiter(max_requests_per_window=50, window_seconds=60)

        # Min delay: 1 second between requests
        limiter = InMemoryRateLimiter(min_delay_seconds=1.0)

        # Both patterns
        limiter = InMemoryRateLimiter(
            max_requests_per_window=50,
            window_seconds=60,
            min_delay_seconds=0.5
        )

        # Before making a request
        await limiter.acquire()
    """

    def __init__(
        self,
        max_requests_per_window: Optional[int] = None,
        window_seconds: int = 60,
        min_delay_seconds: Optional[float] = None,
    ):
        """
        Initialize rate limiter.

        Args:
            max_requests_per_window: Maximum requests allowed in the window.
                If None, sliding window limiting is disabled.
            window_seconds: Duration of the sliding window in seconds (default: 60).
            min_delay_seconds: Minimum seconds between requests.
                If None, min delay limiting is disabled.
        """
        self._lock = asyncio.Lock()

        # Sliding window state
        self._max_requests = max_requests_per_window
        self._window_seconds = window_seconds
        self._request_times: List[datetime] = []

        # Min delay state
        self._min_delay = min_delay_seconds
        self._last_request_time: Optional[datetime] = None

    async def acquire(self) -> None:
        """
        Acquire permission to make a request.
        Blocks (sleeps) if rate limited until permission is granted.
        """
        async with self._lock:
            now = datetime.now()

            # Pattern 1: Sliding window
            if self._max_requests is not None:
                cutoff = now - timedelta(seconds=self._window_seconds)
                self._request_times = [t for t in self._request_times if t > cutoff]

                if len(self._request_times) >= self._max_requests:
                    # Wait until oldest request expires from window
                    oldest = self._request_times[0]
                    sleep_until = oldest + timedelta(seconds=self._window_seconds)
                    sleep_seconds = (sleep_until - now).total_seconds()
                    if sleep_seconds > 0:
                        # Release lock while sleeping to allow other coroutines to wait
                        self._lock.release()
                        try:
                            await asyncio.sleep(sleep_seconds)
                        finally:
                            await self._lock.acquire()
                        # Recalculate now after sleeping
                        now = datetime.now()
                        # Clean up again after waking
                        cutoff = now - timedelta(seconds=self._window_seconds)
                        self._request_times = [t for t in self._request_times if t > cutoff]

                self._request_times.append(now)

            # Pattern 2: Min delay
            if self._min_delay is not None:
                if self._last_request_time is not None:
                    # Calculate when we can proceed (last scheduled time + min delay)
                    can_proceed_at = self._last_request_time + timedelta(seconds=self._min_delay)
                    now = datetime.now()
                    if can_proceed_at > now:
                        sleep_seconds = (can_proceed_at - now).total_seconds()
                        # Update last_request_time to scheduled time BEFORE releasing lock
                        # so other waiters see the correct time
                        self._last_request_time = can_proceed_at
                        # Release lock while sleeping
                        self._lock.release()
                        try:
                            await asyncio.sleep(sleep_seconds)
                        finally:
                            await self._lock.acquire()
                    else:
                        # No sleep needed, update to now
                        self._last_request_time = now
                else:
                    # First request, no delay needed
                    self._last_request_time = datetime.now()
