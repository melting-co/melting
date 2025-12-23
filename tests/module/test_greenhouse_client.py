"""
Module tests for Greenhouse client error handling.

Tests error classification without making real HTTP calls.
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx
from melting.connectors.greenhouse_client import greenhouse_client
from melting.core.exceptions import SystemOperationException


class TestGreenhouseErrorHandling:
    """Test Greenhouse client error classification"""

    @pytest.mark.asyncio
    async def test_404_returns_empty_result(self):
        """Test 404 returns empty result (company doesn't use Greenhouse)"""
        # Reset singleton client to ensure mock is used
        greenhouse_client._client = None

        with patch('httpx.AsyncClient') as mock_client_class:
            # Mock the response
            mock_response = MagicMock()
            mock_response.status_code = 404

            # Create HTTPStatusError
            error = httpx.HTTPStatusError(
                "404 Not Found",
                request=MagicMock(),
                response=mock_response
            )
            mock_response.raise_for_status.side_effect = error

            # Mock the client directly (not async context manager - client uses persistent instance)
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            # Should return empty result (not raise exception)
            result = await greenhouse_client.fetch_jobs(
                "https://job-boards.greenhouse.io/nonexistent",
                page=1
            )

            assert result['total_jobs'] == 0
            assert result['total_pages'] == 0
            assert result['current_page'] == 1
            assert result['jobs'] == []

    @pytest.mark.asyncio
    async def test_500_raises_system_exception(self):
        """Test 500 raises SystemOperationException (system error)"""
        # Reset singleton client to ensure mock is used
        greenhouse_client._client = None

        with patch('httpx.AsyncClient') as mock_client_class:
            # Mock the response
            mock_response = MagicMock()
            mock_response.status_code = 500

            # Create HTTPStatusError
            error = httpx.HTTPStatusError(
                "500 Internal Server Error",
                request=MagicMock(),
                response=mock_response
            )
            mock_response.raise_for_status.side_effect = error

            # Mock the client directly (not async context manager - client uses persistent instance)
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            # Should raise SystemOperationException (server error)
            with pytest.raises(SystemOperationException):
                await greenhouse_client.fetch_jobs(
                    "https://job-boards.greenhouse.io/company",
                    page=1
                )

    @pytest.mark.asyncio
    async def test_503_raises_system_exception(self):
        """Test 503 Service Unavailable raises SystemOperationException"""
        # Reset singleton client to ensure mock is used
        greenhouse_client._client = None

        with patch('httpx.AsyncClient') as mock_client_class:
            # Mock the response
            mock_response = MagicMock()
            mock_response.status_code = 503

            # Create HTTPStatusError
            error = httpx.HTTPStatusError(
                "503 Service Unavailable",
                request=MagicMock(),
                response=mock_response
            )
            mock_response.raise_for_status.side_effect = error

            # Mock the client directly (not async context manager - client uses persistent instance)
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            # Should raise SystemOperationException
            with pytest.raises(SystemOperationException):
                await greenhouse_client.fetch_jobs(
                    "https://job-boards.greenhouse.io/company",
                    page=1
                )
