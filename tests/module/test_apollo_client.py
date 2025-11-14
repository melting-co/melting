"""Module tests for Apollo Client"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx

from melting.connectors.apollo_client import apollo_client
from melting.core.exceptions import SystemOperationException


@pytest.mark.asyncio
async def test_search_company_success():
    """Test successful company search"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "organizations": [
            {
                "id": "apollo123",
                "name": "Stripe",
                "primary_domain": "stripe.com",
                "industry": "Financial Services",
                "estimated_num_employees": 5000
            }
        ]
    }

    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        mock_client.return_value = mock_instance

        result = await apollo_client.search_company("Stripe")

        assert result is not None
        assert result["domain"] == "stripe.com"
        assert result["name"] == "Stripe"
        assert result["confidence"] == "high"
        assert result["apollo_id"] == "apollo123"


@pytest.mark.asyncio
async def test_search_company_no_results():
    """Test company search with no results"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "organizations": []
    }

    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        mock_client.return_value = mock_instance

        result = await apollo_client.search_company("NonexistentCompany")

        assert result is None


@pytest.mark.asyncio
async def test_search_company_fallback_to_website_url():
    """Test extracting domain from website_url when primary_domain missing"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "organizations": [
            {
                "id": "apollo456",
                "name": "Example Corp",
                "website_url": "https://www.example.com/about",
                "industry": "Technology",
                "estimated_num_employees": 100
            }
        ]
    }

    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        mock_client.return_value = mock_instance

        result = await apollo_client.search_company("Example Corp")

        assert result is not None
        assert result["domain"] == "example.com"  # Should strip www. and path


@pytest.mark.asyncio
async def test_search_company_rate_limit():
    """Test handling rate limit error"""
    mock_response = MagicMock()
    mock_response.status_code = 429

    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        mock_client.return_value = mock_instance

        with pytest.raises(SystemOperationException) as exc_info:
            await apollo_client.search_company("Test Company")

        assert "rate limit" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_search_company_invalid_api_key():
    """Test handling invalid API key"""
    mock_response = MagicMock()
    mock_response.status_code = 401

    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        mock_client.return_value = mock_instance

        with pytest.raises(SystemOperationException) as exc_info:
            await apollo_client.search_company("Test Company")

        assert "invalid" in str(exc_info.value).lower() or "expired" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_search_company_timeout():
    """Test handling timeout"""
    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(
            side_effect=httpx.TimeoutException("Request timed out")
        )
        mock_client.return_value = mock_instance

        with pytest.raises(SystemOperationException) as exc_info:
            await apollo_client.search_company("Test Company")

        assert "timed out" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_search_company_http_error():
    """Test handling general HTTP errors"""
    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(
            side_effect=httpx.HTTPError("Network error")
        )
        mock_client.return_value = mock_instance

        with pytest.raises(SystemOperationException) as exc_info:
            await apollo_client.search_company("Test Company")

        assert "failed" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_search_company_no_domain():
    """Test handling company with no domain info"""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "organizations": [
            {
                "id": "apollo789",
                "name": "Mystery Company",
                "industry": "Unknown",
                "estimated_num_employees": 10
                # No primary_domain or website_url
            }
        ]
    }

    with patch("httpx.AsyncClient") as mock_client:
        mock_instance = AsyncMock()
        mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
        mock_client.return_value = mock_instance

        result = await apollo_client.search_company("Mystery Company")

        assert result is None  # Should return None if no domain found
