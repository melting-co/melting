"""Unit tests for client rate limiter (outbound HTTP request limiting)."""

import asyncio
import time
import pytest
from datetime import datetime, timedelta

from melting.core.infrastructure.client_rate_limiter import (
    ClientRateLimiter,
    InMemoryRateLimiter,
    PerUserRateLimiter,
)


class TestInMemoryRateLimiterSlidingWindow:
    """Tests for sliding window rate limiting pattern."""

    @pytest.mark.asyncio
    async def test_allows_requests_under_limit(self):
        """Requests under the limit should proceed immediately."""
        limiter = InMemoryRateLimiter(max_requests_per_window=5, window_seconds=60)

        start = time.time()
        for _ in range(5):
            await limiter.acquire()
        elapsed = time.time() - start

        # Should complete almost instantly (no blocking)
        assert elapsed < 0.5, f"5 requests under limit should be fast, took {elapsed}s"

    @pytest.mark.asyncio
    async def test_blocks_when_at_limit(self):
        """Requests at the limit should block until window expires."""
        limiter = InMemoryRateLimiter(max_requests_per_window=3, window_seconds=1)

        # Make 3 requests (at limit)
        for _ in range(3):
            await limiter.acquire()

        # 4th request should block until window expires
        start = time.time()
        await limiter.acquire()
        elapsed = time.time() - start

        # Should have waited approximately 1 second
        assert elapsed >= 0.9, f"Should wait ~1s when at limit, waited {elapsed}s"
        assert elapsed < 2.0, f"Should not wait too long, waited {elapsed}s"

    @pytest.mark.asyncio
    async def test_sliding_window_expiration(self):
        """Old requests should expire from the window."""
        limiter = InMemoryRateLimiter(max_requests_per_window=2, window_seconds=1)

        # Make 2 requests
        await limiter.acquire()
        await limiter.acquire()

        # Wait for window to expire
        await asyncio.sleep(1.1)

        # Should be able to make another request immediately
        start = time.time()
        await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed < 0.2, f"Request after window expired should be fast, took {elapsed}s"


class TestInMemoryRateLimiterMinDelay:
    """Tests for minimum delay rate limiting pattern."""

    @pytest.mark.asyncio
    async def test_first_request_no_delay(self):
        """First request should not be delayed."""
        limiter = InMemoryRateLimiter(min_delay_seconds=1.0)

        start = time.time()
        await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed < 0.1, f"First request should be instant, took {elapsed}s"

    @pytest.mark.asyncio
    async def test_enforces_min_delay(self):
        """Subsequent requests should wait for min delay."""
        limiter = InMemoryRateLimiter(min_delay_seconds=0.5)

        # First request
        await limiter.acquire()

        # Second request should wait
        start = time.time()
        await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed >= 0.45, f"Should wait ~0.5s between requests, waited {elapsed}s"
        assert elapsed < 1.0, f"Should not wait too long, waited {elapsed}s"

    @pytest.mark.asyncio
    async def test_no_delay_if_enough_time_passed(self):
        """No delay if enough time has passed since last request."""
        limiter = InMemoryRateLimiter(min_delay_seconds=0.3)

        await limiter.acquire()
        await asyncio.sleep(0.4)  # Wait longer than min_delay

        start = time.time()
        await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed < 0.1, f"No delay needed after waiting, took {elapsed}s"


class TestInMemoryRateLimiterCombined:
    """Tests for combined sliding window + min delay patterns."""

    @pytest.mark.asyncio
    async def test_both_patterns_enforced(self):
        """Both patterns should be enforced together."""
        limiter = InMemoryRateLimiter(
            max_requests_per_window=10,
            window_seconds=60,
            min_delay_seconds=0.3
        )

        # First request - instant
        start = time.time()
        await limiter.acquire()
        first_elapsed = time.time() - start
        assert first_elapsed < 0.1, f"First request should be instant, took {first_elapsed}s"

        # Second request - should wait for min_delay
        start = time.time()
        await limiter.acquire()
        second_elapsed = time.time() - start
        assert second_elapsed >= 0.25, f"Should wait for min_delay, waited {second_elapsed}s"


class TestInMemoryRateLimiterConcurrency:
    """Tests for concurrent access to rate limiter."""

    @pytest.mark.asyncio
    async def test_concurrent_requests_respect_limit(self):
        """Concurrent requests should respect the rate limit."""
        limiter = InMemoryRateLimiter(max_requests_per_window=5, window_seconds=60)
        request_count = 0

        async def make_request():
            nonlocal request_count
            await limiter.acquire()
            request_count += 1

        # Launch 5 concurrent requests (at limit)
        tasks = [make_request() for _ in range(5)]
        await asyncio.gather(*tasks)

        assert request_count == 5, f"All 5 requests should complete, got {request_count}"

    @pytest.mark.asyncio
    async def test_concurrent_requests_over_limit_block(self):
        """Concurrent requests over limit should block some tasks."""
        limiter = InMemoryRateLimiter(max_requests_per_window=3, window_seconds=2)
        timestamps = []

        async def make_request():
            await limiter.acquire()
            timestamps.append(time.time())

        # Launch 5 concurrent requests (limit is 3)
        start = time.time()
        tasks = [make_request() for _ in range(5)]
        await asyncio.gather(*tasks)
        total_elapsed = time.time() - start

        # First 3 should complete quickly, last 2 should wait
        assert len(timestamps) == 5
        # Total time should be at least ~2 seconds (waiting for window)
        assert total_elapsed >= 1.5, f"Should wait for window, took {total_elapsed}s"

    @pytest.mark.asyncio
    async def test_concurrent_min_delay_sequential(self):
        """Concurrent requests with min_delay should execute sequentially."""
        limiter = InMemoryRateLimiter(min_delay_seconds=0.2)
        timestamps = []

        async def make_request():
            await limiter.acquire()
            timestamps.append(time.time())

        # Launch 4 concurrent requests
        start = time.time()
        tasks = [make_request() for _ in range(4)]
        await asyncio.gather(*tasks)
        total_elapsed = time.time() - start

        # Should take at least 3 * 0.2 = 0.6 seconds
        assert total_elapsed >= 0.5, f"Should enforce min_delay, took {total_elapsed}s"


class TestPerUserRateLimiter:
    """Tests for per-user rate limiting."""

    @pytest.mark.asyncio
    async def test_acquire_raises_not_implemented(self):
        """acquire() without user_id should raise NotImplementedError."""
        limiter = PerUserRateLimiter(max_requests_per_window=5)

        with pytest.raises(NotImplementedError):
            await limiter.acquire()

    @pytest.mark.asyncio
    async def test_separate_limits_per_user(self):
        """Each user should have independent rate limits."""
        limiter = PerUserRateLimiter(max_requests_per_window=2, window_seconds=1)

        # User A makes 2 requests (at limit)
        await limiter.acquire_for_user("user_a")
        await limiter.acquire_for_user("user_a")

        # User B should still be able to make requests
        start = time.time()
        await limiter.acquire_for_user("user_b")
        elapsed = time.time() - start

        assert elapsed < 0.1, f"User B should not be blocked by User A, took {elapsed}s"

    @pytest.mark.asyncio
    async def test_user_limit_blocks_same_user(self):
        """User at limit should be blocked."""
        limiter = PerUserRateLimiter(max_requests_per_window=2, window_seconds=1)

        # User A makes 2 requests (at limit)
        await limiter.acquire_for_user("user_a")
        await limiter.acquire_for_user("user_a")

        # User A's 3rd request should block
        start = time.time()
        await limiter.acquire_for_user("user_a")
        elapsed = time.time() - start

        assert elapsed >= 0.9, f"User A should wait for window, waited {elapsed}s"

    @pytest.mark.asyncio
    async def test_per_user_min_delay(self):
        """Per-user min_delay should work."""
        limiter = PerUserRateLimiter(min_delay_seconds=0.3)

        await limiter.acquire_for_user("user_a")

        start = time.time()
        await limiter.acquire_for_user("user_a")
        user_a_elapsed = time.time() - start

        # User A should wait
        assert user_a_elapsed >= 0.25, f"User A should wait for min_delay, waited {user_a_elapsed}s"

        # User B should not wait
        start = time.time()
        await limiter.acquire_for_user("user_b")
        user_b_elapsed = time.time() - start

        assert user_b_elapsed < 0.1, f"User B should not wait, took {user_b_elapsed}s"

    @pytest.mark.asyncio
    async def test_creates_limiter_for_new_user(self):
        """New users should get their own limiter automatically."""
        limiter = PerUserRateLimiter(max_requests_per_window=5)

        # Make requests for multiple users
        await limiter.acquire_for_user("user_1")
        await limiter.acquire_for_user("user_2")
        await limiter.acquire_for_user("user_3")

        # Each user should have their own limiter
        assert len(limiter._user_limiters) == 3


class TestInMemoryRateLimiterAcquireForUser:
    """Tests for acquire_for_user on InMemoryRateLimiter."""

    @pytest.mark.asyncio
    async def test_acquire_for_user_calls_acquire(self):
        """acquire_for_user should delegate to acquire for platform-wide limiter."""
        limiter = InMemoryRateLimiter(max_requests_per_window=2, window_seconds=60)

        # Both should work the same
        await limiter.acquire_for_user("user_1")
        await limiter.acquire()

        # Should be at limit now (2 requests)
        assert len(limiter._request_times) == 2


class TestClientRateLimiterAbstraction:
    """Tests for abstract base class contract."""

    def test_is_abstract_class(self):
        """ClientRateLimiter should be abstract."""
        with pytest.raises(TypeError):
            ClientRateLimiter()  # Can't instantiate abstract class

    def test_inmemory_is_subclass(self):
        """InMemoryRateLimiter should be subclass of ClientRateLimiter."""
        assert issubclass(InMemoryRateLimiter, ClientRateLimiter)

    def test_peruser_is_subclass(self):
        """PerUserRateLimiter should be subclass of ClientRateLimiter."""
        assert issubclass(PerUserRateLimiter, ClientRateLimiter)


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_no_limiting_when_disabled(self):
        """Limiter with no config should not block."""
        limiter = InMemoryRateLimiter()  # No limits configured

        start = time.time()
        for _ in range(100):
            await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed < 1.0, f"Should be instant without limits, took {elapsed}s"

    @pytest.mark.asyncio
    async def test_zero_window_seconds(self):
        """Window of 0 seconds should work (immediate expiration)."""
        limiter = InMemoryRateLimiter(max_requests_per_window=2, window_seconds=0)

        # All requests should work since window expires immediately
        start = time.time()
        for _ in range(10):
            await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed < 1.0, f"Zero window should not block, took {elapsed}s"

    @pytest.mark.asyncio
    async def test_very_short_window(self):
        """Very short window should work correctly."""
        limiter = InMemoryRateLimiter(max_requests_per_window=2, window_seconds=0.5)

        # Make 2 requests
        await limiter.acquire()
        await limiter.acquire()

        # Wait for window to mostly expire
        await asyncio.sleep(0.6)

        # Should be able to make more requests
        start = time.time()
        await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed < 0.2, f"Should be instant after window expired, took {elapsed}s"

    @pytest.mark.asyncio
    async def test_zero_min_delay(self):
        """Min delay of 0 should not block."""
        limiter = InMemoryRateLimiter(min_delay_seconds=0.0)

        start = time.time()
        for _ in range(10):
            await limiter.acquire()
        elapsed = time.time() - start

        assert elapsed < 0.5, f"Zero delay should be fast, took {elapsed}s"
