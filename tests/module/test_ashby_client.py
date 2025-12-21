"""
Module tests for Ashby client error handling.

Tests error classification without making real HTTP calls.
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx
from melting.connectors.ashby_client import ashby_client
from melting.core.exceptions import ValidationException, SystemOperationException


class TestAshbyErrorHandling:
    """Test Ashby client error classification"""

    @pytest.mark.asyncio
    async def test_404_raises_validation_exception(self):
        """Test 404 raises ValidationException (user error, not system error)"""
        # Reset singleton client to ensure mock is used
        ashby_client._client = None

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

            # Should raise ValidationException (not SystemOperationException)
            with pytest.raises(ValidationException) as exc_info:
                await ashby_client.fetch_jobs(
                    "https://jobs.ashbyhq.com/nonexistent",
                    page=1
                )

            assert "not found" in str(exc_info.value).lower()
            assert "ashby" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_500_raises_system_exception(self):
        """Test 500 raises SystemOperationException (system error)"""
        # Reset singleton client to ensure mock is used
        ashby_client._client = None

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
                await ashby_client.fetch_jobs(
                    "https://jobs.ashbyhq.com/company",
                    page=1
                )

    @pytest.mark.asyncio
    async def test_503_raises_system_exception(self):
        """Test 503 Service Unavailable raises SystemOperationException"""
        # Reset singleton client to ensure mock is used
        ashby_client._client = None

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
                await ashby_client.fetch_jobs(
                    "https://jobs.ashbyhq.com/company",
                    page=1
                )

    @pytest.mark.asyncio
    async def test_successful_fetch(self):
        """Test successful job fetch with valid Ashby response"""
        # Reset singleton client to ensure mock is used
        ashby_client._client = None

        mock_html = '''
        <html>
        <script>
        window.__appData = {
            "organization": {
                "name": "Test Company",
                "publicWebsite": "https://test.com",
                "hostedJobsPageSlug": "test-company"
            },
            "jobBoard": {
                "teams": [],
                "jobPostings": [
                    {
                        "id": "abc-123",
                        "title": "Software Engineer",
                        "locationName": "San Francisco",
                        "departmentName": "Engineering",
                        "teamName": "Backend",
                        "isListed": true,
                        "employmentType": "FullTime",
                        "workplaceType": "OnSite",
                        "compensationTierSummary": "$180K – $230K",
                        "publishedDate": "2025-01-01"
                    }
                ]
            }
        };
        </script>
        </html>
        '''

        with patch('httpx.AsyncClient') as mock_client_class:
            # Mock the response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = mock_html
            mock_response.raise_for_status = MagicMock()

            # Mock the client directly (not async context manager - client uses persistent instance)
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            # Fetch jobs
            result = await ashby_client.fetch_jobs(
                "https://jobs.ashbyhq.com/test-company",
                page=1
            )

            # Verify result structure
            assert result['total_jobs'] == 1
            assert result['total_pages'] == 1
            assert result['current_page'] == 1
            assert result['company_slug'] == 'test-company'
            assert len(result['jobs']) == 1

            # Verify job data
            job = result['jobs'][0]
            assert job['id'] == 'abc-123'
            assert job['title'] == 'Software Engineer'
            assert job['locationName'] == 'San Francisco'
            assert job['employmentType'] == 'FullTime'
            assert job['workplaceType'] == 'OnSite'

    @pytest.mark.asyncio
    async def test_filters_unlisted_jobs(self):
        """Test that unlisted jobs are filtered out"""
        # Reset singleton client to ensure mock is used
        ashby_client._client = None

        mock_html = '''
        <html>
        <script>
        window.__appData = {
            "organization": {
                "name": "Test Company",
                "hostedJobsPageSlug": "test-company"
            },
            "jobBoard": {
                "teams": [],
                "jobPostings": [
                    {
                        "id": "listed-job",
                        "title": "Listed Job",
                        "isListed": true
                    },
                    {
                        "id": "unlisted-job",
                        "title": "Unlisted Job",
                        "isListed": false
                    }
                ]
            }
        };
        </script>
        </html>
        '''

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = mock_html
            mock_response.raise_for_status = MagicMock()

            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            result = await ashby_client.fetch_jobs(
                "https://jobs.ashbyhq.com/test-company"
            )

            # Should only return listed job
            assert result['total_jobs'] == 1
            assert result['jobs'][0]['id'] == 'listed-job'

    @pytest.mark.asyncio
    async def test_missing_app_data_raises_system_exception(self):
        """Test that missing window.__appData raises SystemOperationException"""
        # Reset singleton client to ensure mock is used
        ashby_client._client = None

        mock_html = '''
        <html>
        <body>No job data here</body>
        </html>
        '''

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = mock_html
            mock_response.raise_for_status = MagicMock()

            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            with pytest.raises(SystemOperationException) as exc_info:
                await ashby_client.fetch_jobs(
                    "https://jobs.ashbyhq.com/test-company"
                )

            assert "could not extract" in str(exc_info.value).lower()
