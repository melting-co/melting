"""
Module tests for startups_gallery scraper helpers.

Tests async profile lookup and domain extraction with mocked Playwright.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from playwright.async_api import TimeoutError as PlaywrightTimeoutError


class TestFindCompanyProfile:
    """Test profile lookup via slug matching"""

    @pytest.mark.asyncio
    async def test_finds_profile_on_first_slug(self):
        """Returns slug when profile found on first attempt"""
        from melting.scrapers.startups_gallery.helpers import find_company_profile

        mock_page = AsyncMock()
        mock_response = MagicMock()
        mock_response.status = 200
        mock_page.goto = AsyncMock(return_value=mock_response)
        mock_page.wait_for_selector = AsyncMock()

        result = await find_company_profile(mock_page, "Stripe")

        assert result == "stripe"

    @pytest.mark.asyncio
    async def test_returns_none_when_404(self):
        """Returns None when all slug variations return 404"""
        from melting.scrapers.startups_gallery.helpers import find_company_profile

        mock_page = AsyncMock()
        mock_response = MagicMock()
        mock_response.status = 404
        mock_page.goto = AsyncMock(return_value=mock_response)

        result = await find_company_profile(mock_page, "NonExistentCompany")

        assert result is None

    @pytest.mark.asyncio
    async def test_tries_next_slug_on_timeout(self):
        """Continues to next slug variation after timeout"""
        from melting.scrapers.startups_gallery.helpers import find_company_profile

        mock_page = AsyncMock()
        mock_response_success = MagicMock()
        mock_response_success.status = 200

        # First call times out, second succeeds
        mock_page.goto = AsyncMock(side_effect=[
            PlaywrightTimeoutError("Timeout"),
            mock_response_success
        ])
        mock_page.wait_for_selector = AsyncMock()

        result = await find_company_profile(mock_page, "Test Company")

        assert result is not None

    @pytest.mark.asyncio
    async def test_verifies_visit_website_link(self):
        """Page must have 'Visit Website' link to be valid profile"""
        from melting.scrapers.startups_gallery.helpers import find_company_profile

        mock_page = AsyncMock()
        mock_response = MagicMock()
        mock_response.status = 200
        mock_page.goto = AsyncMock(return_value=mock_response)
        # Simulate missing 'Visit Website' link
        mock_page.wait_for_selector = AsyncMock(side_effect=PlaywrightTimeoutError("Not found"))

        result = await find_company_profile(mock_page, "FakePage")

        assert result is None


class TestGetCompanyDomainFromProfile:
    """Test domain extraction from company profile page"""

    @pytest.mark.asyncio
    async def test_extracts_domain_from_profile(self):
        """Extracts domain from Visit Website link"""
        from melting.scrapers.startups_gallery.helpers import get_company_domain_from_profile

        mock_page = AsyncMock()
        mock_page.goto = AsyncMock()
        mock_page.evaluate = AsyncMock(return_value="https://www.stripe.com/")

        result = await get_company_domain_from_profile(mock_page, "stripe")

        assert result == "stripe.com"

    @pytest.mark.asyncio
    async def test_returns_none_when_no_website(self):
        """Returns None when no Visit Website link found"""
        from melting.scrapers.startups_gallery.helpers import get_company_domain_from_profile

        mock_page = AsyncMock()
        mock_page.goto = AsyncMock()
        mock_page.evaluate = AsyncMock(return_value=None)

        result = await get_company_domain_from_profile(mock_page, "no-website")

        assert result is None

    @pytest.mark.asyncio
    async def test_handles_network_error(self):
        """Returns None on network error instead of crashing"""
        from melting.scrapers.startups_gallery.helpers import get_company_domain_from_profile

        mock_page = AsyncMock()
        mock_page.goto = AsyncMock(side_effect=Exception("Network error"))

        result = await get_company_domain_from_profile(mock_page, "error-slug")

        assert result is None

    @pytest.mark.asyncio
    async def test_handles_timeout(self):
        """Returns None on timeout instead of crashing"""
        from melting.scrapers.startups_gallery.helpers import get_company_domain_from_profile

        mock_page = AsyncMock()
        mock_page.goto = AsyncMock(side_effect=PlaywrightTimeoutError("Timeout"))

        result = await get_company_domain_from_profile(mock_page, "timeout-slug")

        assert result is None
