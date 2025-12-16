"""Module tests for Domain Finder Utility"""
import pytest
from unittest.mock import AsyncMock, patch

from melting.core.discovery.domain_finder import find_domain
from melting.core.exceptions import ValidationException
from melting.core.dao import companies_dao


@pytest.mark.asyncio
async def test_find_domain_from_cache(clean_database):
    """Test finding domain from database cache"""
    # Pre-populate cache
    await companies_dao.upsert_domain("Stripe", "stripe.com", "manual")

    result = await find_domain("Stripe")

    assert result["domain"] == "stripe.com"
    assert result["source"] == "cache"
    assert result["confidence"] == "high"
    assert result["api_calls_made"]["apollo"] is False
    assert result["api_calls_made"]["openai"] is False


@pytest.mark.asyncio
async def test_find_domain_cache_case_insensitive(clean_database):
    """Test cache lookup is case-insensitive"""
    await companies_dao.upsert_domain("OpenAI", "openai.com", "manual")

    result = await find_domain("openai")  # lowercase query

    assert result["domain"] == "openai.com"
    assert result["source"] == "cache"


@pytest.mark.asyncio
async def test_find_domain_from_apollo(clean_database):
    """Test finding domain via Apollo API"""
    mock_apollo_result = {
        "name": "Anthropic",
        "domain": "anthropic.com",
        "industry": "AI",
        "size": 100,
        "apollo_id": "abc123",
        "confidence": "high"
    }

    with patch("melting.core.discovery.domain_finder.apollo_client.search_company", new=AsyncMock(return_value=mock_apollo_result)):
        result = await find_domain("Anthropic")

        assert result["domain"] == "anthropic.com"
        assert result["source"] == "apollo"
        assert result["confidence"] == "high"
        assert result["api_calls_made"]["apollo"] is True
        assert result["api_calls_made"]["openai"] is False

    # Verify domain was cached
    cached = await companies_dao.get_by_name("Anthropic")
    assert cached is not None
    assert cached.domain == "anthropic.com"


@pytest.mark.asyncio
async def test_find_domain_from_openai_fallback(clean_database):
    """Test falling back to OpenAI when Apollo fails"""
    with patch("melting.core.discovery.domain_finder.apollo_client.search_company", new=AsyncMock(return_value=None)):
        with patch("melting.core.discovery.domain_finder.openai_client.infer_domain", new=AsyncMock(return_value="example.com")):
            result = await find_domain("Example Corp")

            assert result["domain"] == "example.com"
            assert result["source"] == "openai"
            assert result["confidence"] == "medium"  # OpenAI is less reliable
            assert result["api_calls_made"]["apollo"] is True
            assert result["api_calls_made"]["openai"] is True

    # Verify domain was cached
    cached = await companies_dao.get_by_name("Example Corp")
    assert cached is not None
    assert cached.domain == "example.com"


@pytest.mark.asyncio
async def test_find_domain_apollo_exception_falls_back_to_openai(clean_database):
    """Test OpenAI fallback when Apollo raises exception"""
    with patch("melting.core.discovery.domain_finder.apollo_client.search_company", new=AsyncMock(side_effect=Exception("Apollo error"))):
        with patch("melting.core.discovery.domain_finder.openai_client.infer_domain", new=AsyncMock(return_value="fallback.com")):
            result = await find_domain("Fallback Company")

            assert result["domain"] == "fallback.com"
            assert result["source"] == "openai"


@pytest.mark.asyncio
async def test_find_domain_all_methods_fail(clean_database):
    """Test failure when all methods fail"""
    with patch("melting.core.discovery.domain_finder.apollo_client.search_company", new=AsyncMock(return_value=None)):
        with patch("melting.core.discovery.domain_finder.openai_client.infer_domain", new=AsyncMock(return_value=None)):
            with pytest.raises(ValidationException) as exc_info:
                await find_domain("Unknown Company")

            assert "Could not find domain" in str(exc_info.value)
            assert "Unknown Company" in str(exc_info.value)


@pytest.mark.asyncio
async def test_find_domain_force_refresh_skips_cache(clean_database):
    """Test force_refresh bypasses cache"""
    # Pre-populate cache
    await companies_dao.create({
        "name": "RefreshTest",
        "domain": "old-domain.com",
        "website": "https://old-domain.com"
    })

    mock_apollo_result = {
        "name": "RefreshTest",
        "domain": "new-domain.com",
        "industry": "Tech",
        "size": 50,
        "apollo_id": "xyz789",
        "confidence": "high"
    }

    with patch("melting.core.discovery.domain_finder.apollo_client.search_company", new=AsyncMock(return_value=mock_apollo_result)):
        result = await find_domain("RefreshTest", force_refresh=True)

        assert result["domain"] == "new-domain.com"
        assert result["source"] == "apollo"
        assert result["api_calls_made"]["apollo"] is True  # API was called despite cache


@pytest.mark.asyncio
async def test_find_domain_both_apis_fail_with_exceptions(clean_database):
    """Test when both APIs raise exceptions"""
    with patch("melting.core.discovery.domain_finder.apollo_client.search_company", new=AsyncMock(side_effect=Exception("Apollo down"))):
        with patch("melting.core.discovery.domain_finder.openai_client.infer_domain", new=AsyncMock(side_effect=Exception("OpenAI down"))):
            with pytest.raises(ValidationException) as exc_info:
                await find_domain("Test Company")

            assert "Could not find domain" in str(exc_info.value)


@pytest.mark.asyncio
async def test_find_domain_openai_returns_invalid_domain(clean_database):
    """Test when OpenAI returns invalid domain (filtered out)"""
    with patch("melting.core.discovery.domain_finder.apollo_client.search_company", new=AsyncMock(return_value=None)):
        with patch("melting.core.discovery.domain_finder.openai_client.infer_domain", new=AsyncMock(return_value=None)):  # Invalid domain filtered
            with pytest.raises(ValidationException):
                await find_domain("Invalid Company")
