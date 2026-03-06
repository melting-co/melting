"""
Client Rate Limiter for Outbound HTTP Requests

Thread-safe rate limiting for external API clients (ATS boards, etc.).
"""
import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import List, Optional


class ClientRateLimiter(ABC):
    """Abstract base class for outbound client rate limiting."""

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
    """

    def __init__(
        self,
        max_requests_per_window: Optional[int] = None,
        window_seconds: int = 60,
        min_delay_seconds: Optional[float] = None,
    ):
        self._lock = asyncio.Lock()

        # Sliding window state
        self._max_requests = max_requests_per_window
        self._window_seconds = window_seconds
        self._request_times: List[datetime] = []

        # Min delay state
        self._min_delay = min_delay_seconds
        self._last_request_time: Optional[datetime] = None

    async def acquire(self) -> None:
        """Acquire permission to make a request. Blocks if rate limited."""
        async with self._lock:
            now = datetime.now()

            # Pattern 1: Sliding window
            if self._max_requests is not None:
                cutoff = now - timedelta(seconds=self._window_seconds)
                self._request_times = [t for t in self._request_times if t > cutoff]

                if len(self._request_times) >= self._max_requests:
                    oldest = self._request_times[0]
                    sleep_until = oldest + timedelta(seconds=self._window_seconds)
                    sleep_seconds = (sleep_until - now).total_seconds()
                    if sleep_seconds > 0:
                        self._lock.release()
                        try:
                            await asyncio.sleep(sleep_seconds)
                        finally:
                            await self._lock.acquire()
                        now = datetime.now()
                        cutoff = now - timedelta(seconds=self._window_seconds)
                        self._request_times = [t for t in self._request_times if t > cutoff]

                self._request_times.append(now)

            # Pattern 2: Min delay
            if self._min_delay is not None:
                if self._last_request_time is not None:
                    can_proceed_at = self._last_request_time + timedelta(seconds=self._min_delay)
                    now = datetime.now()
                    if can_proceed_at > now:
                        sleep_seconds = (can_proceed_at - now).total_seconds()
                        self._last_request_time = can_proceed_at
                        self._lock.release()
                        try:
                            await asyncio.sleep(sleep_seconds)
                        finally:
                            await self._lock.acquire()
                    else:
                        self._last_request_time = now
                else:
                    self._last_request_time = datetime.now()
