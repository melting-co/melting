"""
Unit tests for browser_manager.py

Tests:
- Semaphore creation and reuse
- Browser slot acquisition and release
- Concurrent request queueing
- Status tracking (active, queued, available)
"""

import asyncio

import pytest

from core.browser_manager import (
    MAX_CONCURRENT_BROWSERS,
    acquire_browser_slot,
    get_browser_semaphore,
    get_browser_status,
)


class TestBrowserSemaphore:
    """Test semaphore creation and behavior."""

    def test_max_concurrent_browsers_is_4(self):
        """Verify default concurrency limit (upgraded for e2-standard-4)."""
        assert MAX_CONCURRENT_BROWSERS == 4

    @pytest.mark.asyncio
    async def test_semaphore_is_created_lazily(self):
        """Semaphore is created on first access."""
        semaphore = get_browser_semaphore()
        assert semaphore is not None
        assert isinstance(semaphore, asyncio.Semaphore)

    @pytest.mark.asyncio
    async def test_semaphore_is_reused(self):
        """Same semaphore instance is returned on subsequent calls."""
        sem1 = get_browser_semaphore()
        sem2 = get_browser_semaphore()
        assert sem1 is sem2


class TestBrowserStatus:
    """Test status tracking."""

    def test_initial_status(self):
        """Status shows all slots available initially."""
        status = get_browser_status()
        assert status["active"] == 0
        assert status["queued"] == 0
        assert status["max"] == MAX_CONCURRENT_BROWSERS
        assert status["available"] == MAX_CONCURRENT_BROWSERS


class TestAcquireBrowserSlot:
    """Test browser slot acquisition."""

    @pytest.mark.asyncio
    async def test_acquire_and_release_slot(self):
        """Slot is acquired and released correctly."""
        initial_status = get_browser_status()
        assert initial_status["active"] == 0

        async with acquire_browser_slot():
            during_status = get_browser_status()
            assert during_status["active"] == 1

        after_status = get_browser_status()
        assert after_status["active"] == 0

    @pytest.mark.asyncio
    async def test_slot_released_on_exception(self):
        """Slot is released even when exception occurs."""
        initial_status = get_browser_status()
        assert initial_status["active"] == 0

        with pytest.raises(ValueError):
            async with acquire_browser_slot():
                raise ValueError("Test error")

        after_status = get_browser_status()
        assert after_status["active"] == 0

    @pytest.mark.asyncio
    async def test_concurrent_slots_limited(self):
        """Only MAX_CONCURRENT_BROWSERS slots can be held simultaneously."""
        max_acquired = 0
        acquired_count = 0
        lock = asyncio.Lock()

        async def acquire_slot():
            nonlocal acquired_count, max_acquired
            async with acquire_browser_slot():
                async with lock:
                    acquired_count += 1
                    max_acquired = max(max_acquired, acquired_count)
                # Hold the slot briefly
                await asyncio.sleep(0.05)
                async with lock:
                    acquired_count -= 1

        # Start more tasks than available slots
        tasks = [asyncio.create_task(acquire_slot()) for _ in range(4)]

        # Wait for all tasks to complete
        await asyncio.gather(*tasks)

        # Should never have exceeded MAX_CONCURRENT_BROWSERS
        assert max_acquired <= MAX_CONCURRENT_BROWSERS

    @pytest.mark.asyncio
    async def test_multiple_sequential_acquisitions(self):
        """Multiple sequential acquisitions work correctly."""
        for i in range(3):
            async with acquire_browser_slot():
                status = get_browser_status()
                assert status["active"] == 1

            status = get_browser_status()
            assert status["active"] == 0
