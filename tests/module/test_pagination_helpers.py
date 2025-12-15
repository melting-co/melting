import pytest
from unittest.mock import AsyncMock, MagicMock
from playwright.async_api import TimeoutError
from melting.scrapers.infrastructure.pagination_helpers import (
    paginate_with_button,
    paginate_with_urls,
    paginate_with_infinite_scroll,
    paginate_with_next_button
)
from melting.core.exceptions import SystemOperationException


class TestPaginationHelpers:
    """Unit tests for pagination helpers"""

    @pytest.mark.asyncio
    async def test_paginate_with_button_success(self):
        """Test paginate_with_button with successful pagination"""
        page = AsyncMock()
        button = AsyncMock()
        button.is_visible = AsyncMock(side_effect=[True, True, False])  # Click twice then disappear
        button.click = AsyncMock()
        page.locator = MagicMock(return_value=button)  # locator() is NOT async
        page.wait_for_load_state = AsyncMock()

        pages = await paginate_with_button(page, 'button:has-text("Load More")', max_pages=5)

        assert pages == 3  # Initial page + 2 clicks
        assert button.click.call_count == 2

    @pytest.mark.asyncio
    async def test_paginate_with_button_timeout(self):
        """Test paginate_with_button with timeout"""
        page = AsyncMock()
        button = AsyncMock()
        button.is_visible = AsyncMock(return_value=True)
        button.click = AsyncMock()
        page.locator = MagicMock(return_value=button)  # locator() is NOT async
        page.wait_for_load_state = AsyncMock(side_effect=[None, TimeoutError("Timeout")])

        pages = await paginate_with_button(page, 'button:has-text("Load More")', max_pages=5)

        assert pages == 2  # Initial page + 1 successful click before timeout
        assert button.click.call_count == 2  # Clicked twice (second one timed out)

    @pytest.mark.asyncio
    async def test_paginate_with_button_exception(self):
        """Test paginate_with_button raises SystemOperationException on error"""
        page = AsyncMock()
        button = AsyncMock()
        button.is_visible = AsyncMock(return_value=True)
        button.click = AsyncMock(side_effect=Exception("Network error"))
        page.locator = MagicMock(return_value=button)  # locator() is NOT async

        with pytest.raises(SystemOperationException, match="Pagination failed at page"):
            await paginate_with_button(page, 'button:has-text("Load More")')

    @pytest.mark.asyncio
    async def test_paginate_with_urls_success(self):
        """Test paginate_with_urls with successful pagination"""
        page = AsyncMock()
        page.goto = AsyncMock(return_value=None)  # Explicitly return None for successful navigation
        page.inner_text = AsyncMock(return_value="Page content with enough text to pass threshold")

        pages = await paginate_with_urls(
            page,
            "https://example.com/page={}",
            start_page=1,
            max_pages=3,
            stop_on_empty=False  # Don't check for empty pages in this test
        )

        assert pages == 3
        assert page.goto.call_count == 3

    @pytest.mark.asyncio
    async def test_paginate_with_urls_empty_page(self):
        """Test paginate_with_urls stops on empty page"""
        page = AsyncMock()
        page.goto = AsyncMock(return_value=None)
        page.inner_text = AsyncMock(side_effect=[
            "Page 1 content with sufficient text to pass the 100 character threshold for empty detection. Adding more text here to ensure we exceed 100 characters total.",
            "Short"  # Empty page (less than 100 chars triggers stop)
        ])

        pages = await paginate_with_urls(
            page,
            "https://example.com/page={}",
            start_page=1,
            max_pages=5,
            stop_on_empty=True
        )

        assert pages == 2
        assert page.goto.call_count == 2

    @pytest.mark.asyncio
    async def test_paginate_with_urls_exception(self):
        """Test paginate_with_urls raises SystemOperationException on error"""
        page = AsyncMock()
        page.goto = AsyncMock(side_effect=Exception("Network error"))

        with pytest.raises(SystemOperationException, match="Failed to load page"):
            await paginate_with_urls(page, "https://example.com/page={}")

    @pytest.mark.asyncio
    async def test_paginate_with_infinite_scroll(self):
        """Test paginate_with_infinite_scroll"""
        page = AsyncMock()
        page.evaluate = AsyncMock(side_effect=[
            1000,  # Initial height
            None,  # Scroll action
            1500,  # New height after scroll 1
            1500,  # Previous height for scroll 2
            None,  # Scroll action
            1500,  # Same height (no more content)
        ])
        page.wait_for_timeout = AsyncMock()

        scrolls = await paginate_with_infinite_scroll(page, max_scrolls=5)

        assert scrolls == 1  # Only 1 successful scroll (second one didn't load new content)

    @pytest.mark.asyncio
    async def test_paginate_with_next_button_success(self):
        """Test paginate_with_next_button with successful pagination"""
        page = AsyncMock()
        next_button = AsyncMock()
        next_button.is_visible = AsyncMock(side_effect=[True, True, False])
        next_button.is_disabled = AsyncMock(return_value=False)
        next_button.click = AsyncMock()
        page.locator = MagicMock(return_value=next_button)  # locator() is NOT async
        page.wait_for_load_state = AsyncMock()

        pages = await paginate_with_next_button(page, 'a:has-text("Next")', max_pages=5)

        assert pages == 3  # Initial page + 2 clicks
        assert next_button.click.call_count == 2

    @pytest.mark.asyncio
    async def test_paginate_with_next_button_disabled(self):
        """Test paginate_with_next_button stops when button is disabled"""
        page = AsyncMock()
        next_button = AsyncMock()
        next_button.is_visible = AsyncMock(return_value=True)
        next_button.is_disabled = AsyncMock(side_effect=[False, True])
        next_button.click = AsyncMock()
        page.locator = MagicMock(return_value=next_button)  # locator() is NOT async
        page.wait_for_load_state = AsyncMock()

        pages = await paginate_with_next_button(page, 'a:has-text("Next")', max_pages=5)

        assert pages == 2  # Initial page + 1 click before disabled
        assert next_button.click.call_count == 1

    @pytest.mark.asyncio
    async def test_paginate_with_next_button_exception(self):
        """Test paginate_with_next_button raises SystemOperationException on error"""
        page = AsyncMock()
        next_button = AsyncMock()
        next_button.is_visible = AsyncMock(return_value=True)
        next_button.is_disabled = AsyncMock(return_value=False)
        next_button.click = AsyncMock(side_effect=Exception("Click failed"))
        page.locator = MagicMock(return_value=next_button)  # locator() is NOT async

        with pytest.raises(SystemOperationException, match="Pagination failed"):
            await paginate_with_next_button(page, 'a:has-text("Next")')
