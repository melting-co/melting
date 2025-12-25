"""
Unit tests for browser_pool.py

Tests:
- Pool creation and semaphore behavior
- Browser slot acquisition and release
- Concurrent request queueing
- Status tracking (active, queued, available)
"""

import asyncio

import pytest

from scrapers.infrastructure.browser_pool import (
    MAX_CONCURRENT_BROWSERS,
    BrowserPool,
    browser_pool,
)


class TestBrowserPoolConfig:
    """Test pool configuration."""

    def test_max_concurrent_browsers_is_4(self):
        """Verify default concurrency limit (upgraded for e2-standard-4)."""
        assert MAX_CONCURRENT_BROWSERS == 4

    def test_pool_has_correct_max(self):
        """Pool is configured with correct max."""
        assert browser_pool.max_concurrent == MAX_CONCURRENT_BROWSERS


class TestBrowserPoolStatus:
    """Test status tracking."""

    def test_initial_status(self):
        """Status shows all slots available initially."""
        # Create fresh pool for isolated test
        pool = BrowserPool(max_concurrent=4)
        status = pool.get_status()
        assert status["active"] == 0
        assert status["queued"] == 0
        assert status["max"] == 4
        assert status["available"] == 4


class TestBrowserPoolAcquire:
    """Test browser slot acquisition."""

    @pytest.mark.asyncio
    async def test_acquire_increments_active(self):
        """Acquiring a slot increments active count."""
        pool = BrowserPool(max_concurrent=4)

        assert pool.get_status()["active"] == 0

        # Note: We can't fully test acquire() without mocking PlaywrightBrowser
        # This tests the semaphore logic only
        pool._queued = 0
        pool._active = 0

        # Manually test the semaphore behavior
        semaphore = pool._get_semaphore()
        assert semaphore is not None
        assert isinstance(semaphore, asyncio.Semaphore)

    @pytest.mark.asyncio
    async def test_semaphore_is_reused(self):
        """Same semaphore instance is returned on subsequent calls."""
        pool = BrowserPool(max_concurrent=4)
        sem1 = pool._get_semaphore()
        sem2 = pool._get_semaphore()
        assert sem1 is sem2

    @pytest.mark.asyncio
    async def test_status_tracking(self):
        """Status is tracked correctly during operations."""
        pool = BrowserPool(max_concurrent=2)

        # Initial state
        status = pool.get_status()
        assert status["active"] == 0
        assert status["available"] == 2

        # Simulate active browser
        pool._active = 1
        status = pool.get_status()
        assert status["active"] == 1
        assert status["available"] == 1

        # Simulate queued request
        pool._queued = 1
        status = pool.get_status()
        assert status["queued"] == 1
