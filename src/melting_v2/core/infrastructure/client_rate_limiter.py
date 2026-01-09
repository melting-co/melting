"""
Client Rate Limiter for Outbound HTTP Requests

Thread-safe rate limiting for external API clients (Apollo, Gmail, ATS boards, etc.).
Designed for future Redis swap-in if distributed rate limiting is needed.

This is separate from rate_limiter.py which handles INBOUND request limiting.
"""
import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List, Optional


class ClientRateLimiter(ABC):
    """
    Abstract base class for outbound client rate limiting.
    Designed for future Redis swap-in if needed.
    """

    @abstractmethod
    async def acquire(self) -> None:
        """Acquire permission to make a request. Blocks if rate limited."""
        pass

    @abstractmethod
    async def acquire_for_user(self, user_id: str) -> None:
        """Acquire permission for a specific user. Blocks if rate limited."""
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

    async def acquire_for_user(self, user_id: str) -> None:
        """
        Not applicable for platform-wide limiter.
        Calls acquire() for compatibility.

        For per-user limiting, use PerUserRateLimiter instead.
        """
        await self.acquire()


class PerUserRateLimiter(ClientRateLimiter):
    """
    Rate limiter that tracks limits per user_id.

    Creates a separate InMemoryRateLimiter for each user,
    allowing independent rate limiting per user.

    Usage:
        # 20 emails per minute per user
        limiter = PerUserRateLimiter(max_requests_per_window=20, window_seconds=60)

        # Before making a request for a user
        await limiter.acquire_for_user(user_id)
    """

    def __init__(
        self,
        max_requests_per_window: Optional[int] = None,
        window_seconds: int = 60,
        min_delay_seconds: Optional[float] = None,
    ):
        """
        Initialize per-user rate limiter.

        Args:
            max_requests_per_window: Maximum requests per user in the window.
            window_seconds: Duration of the sliding window in seconds.
            min_delay_seconds: Minimum seconds between requests per user.
        """
        self._config = {
            "max_requests": max_requests_per_window,
            "window_seconds": window_seconds,
            "min_delay": min_delay_seconds,
        }
        self._user_limiters: Dict[str, InMemoryRateLimiter] = {}
        self._global_lock = asyncio.Lock()

    async def acquire(self) -> None:
        """
        Not applicable for per-user limiter.
        Raises NotImplementedError.
        """
        raise NotImplementedError("Use acquire_for_user() for PerUserRateLimiter")

    async def acquire_for_user(self, user_id: str) -> None:
        """
        Acquire permission for a specific user.
        Blocks (sleeps) if the user's rate limit is exceeded.

        Args:
            user_id: The user identifier to rate limit.
        """
        # Get or create user's rate limiter
        async with self._global_lock:
            if user_id not in self._user_limiters:
                self._user_limiters[user_id] = InMemoryRateLimiter(
                    max_requests_per_window=self._config["max_requests"],
                    window_seconds=self._config["window_seconds"],
                    min_delay_seconds=self._config["min_delay"],
                )

        # Enforce rate limit for this user (outside global lock)
        await self._user_limiters[user_id].acquire()
