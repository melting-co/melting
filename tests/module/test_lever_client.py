"""
Module tests for Lever client.

Tests error handling and HTML parsing without making real HTTP calls.
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import httpx
from melting.connectors.lever_client import lever_client
from melting.core.exceptions import ValidationException, SystemOperationException


class TestLeverErrorHandling:
    """Test Lever client error classification"""

    @pytest.mark.asyncio
    async def test_404_raises_validation_exception(self):
        """Test 404 raises ValidationException (user error, not system error)"""
        # Reset singleton client to ensure mock is used
        lever_client._client = None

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
                await lever_client.fetch_jobs(
                    "https://jobs.lever.co/nonexistent",
                    page=1
                )

            assert "not found" in str(exc_info.value).lower()
            assert "lever" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_500_raises_system_exception(self):
        """Test 500 raises SystemOperationException (system error)"""
        # Reset singleton client to ensure mock is used
        lever_client._client = None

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
                await lever_client.fetch_jobs(
                    "https://jobs.lever.co/company",
                    page=1
                )

    @pytest.mark.asyncio
    async def test_503_raises_system_exception(self):
        """Test 503 Service Unavailable raises SystemOperationException"""
        # Reset singleton client to ensure mock is used
        lever_client._client = None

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
                await lever_client.fetch_jobs(
                    "https://jobs.lever.co/company",
                    page=1
                )


class TestLeverHtmlParsing:
    """Test Lever HTML parsing functionality"""

    @pytest.mark.asyncio
    async def test_successful_fetch_with_jobs(self):
        """Test successful fetching and parsing of Lever jobs"""
        # Reset singleton client to ensure mock is used
        lever_client._client = None

        # Sample Lever HTML with job postings (simplified from real data)
        mock_html = '''
        <html>
        <body>
            <div class="postings-group">
                <div class="posting" data-qa-posting-id="abc-123">
                    <div class="posting-apply">
                        <a href="https://jobs.lever.co/testcompany/abc-123" class="posting-btn-submit">Apply</a>
                    </div>
                    <a class="posting-title" href="https://jobs.lever.co/testcompany/abc-123">
                        <h5 data-qa="posting-name">Software Engineer</h5>
                        <div class="posting-categories">
                            <span class="workplaceTypes">Remote — </span>
                            <span class="sort-by-commitment posting-category">Full-time</span>
                            <span class="sort-by-location posting-category">San Francisco, CA</span>
                            <span class="sort-by-team posting-category">Engineering</span>
                        </div>
                    </a>
                </div>
            </div>
            <div class="postings-group">
                <div class="posting" data-qa-posting-id="def-456">
                    <div class="posting-apply">
                        <a href="https://jobs.lever.co/testcompany/def-456" class="posting-btn-submit">Apply</a>
                    </div>
                    <a class="posting-title" href="https://jobs.lever.co/testcompany/def-456">
                        <h5 data-qa="posting-name">Product Manager</h5>
                        <div class="posting-categories">
                            <span class="workplaceTypes">Hybrid — </span>
                            <span class="sort-by-commitment posting-category">Full Time</span>
                            <span class="sort-by-location posting-category">New York, NY</span>
                        </div>
                    </a>
                </div>
            </div>
            <div class="postings-group">
        </body>
        </html>
        '''

        with patch('httpx.AsyncClient') as mock_client_class:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = mock_html
            mock_response.raise_for_status = MagicMock()  # Does nothing on success

            # Mock the client directly (not async context manager - client uses persistent instance)
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            # Fetch jobs
            result = await lever_client.fetch_jobs("https://jobs.lever.co/testcompany")

            # Verify response structure
            assert result['total_jobs'] == 2
            assert result['total_pages'] == 1  # Lever doesn't paginate
            assert result['current_page'] == 1
            assert len(result['jobs']) == 2

            # Verify first job
            job1 = result['jobs'][0]
            assert job1['id'] == 'abc-123'
            assert job1['title'] == 'Software Engineer'
            assert job1['location'] == 'San Francisco, CA'
            assert job1['department'] == 'Engineering'
            assert job1['absolute_url'] == 'https://jobs.lever.co/testcompany/abc-123'
            assert job1['employment_type'] == 'Full-time'
            assert job1['workplace_type'] == 'Remote'
            assert job1['content'] is None  # Not available on listing page
            assert job1['published_at'] is None  # Not available on listing page

            # Verify second job
            job2 = result['jobs'][1]
            assert job2['id'] == 'def-456'
            assert job2['title'] == 'Product Manager'
            assert job2['location'] == 'New York, NY'
            assert job2['department'] is None  # No team specified
            assert job2['employment_type'] == 'Full-time'  # Normalized from "Full Time"
            assert job2['workplace_type'] == 'Hybrid'

    @pytest.mark.asyncio
    async def test_employment_type_normalization(self):
        """Test that employment types are normalized correctly"""
        # Reset singleton client to ensure mock is used
        lever_client._client = None

        mock_html = '''
        <div class="postings-group">
            <div class="posting" data-qa-posting-id="test-1">
                <a class="posting-title" href="https://jobs.lever.co/test/test-1">
                    <h5 data-qa="posting-name">Job 1</h5>
                    <div class="posting-categories">
                        <span class="sort-by-commitment">Full Time</span>
                    </div>
                </a>
            </div>
        </div>
        <div class="postings-group">
            <div class="posting" data-qa-posting-id="test-2">
                <a class="posting-title" href="https://jobs.lever.co/test/test-2">
                    <h5 data-qa="posting-name">Job 2</h5>
                    <div class="posting-categories">
                        <span class="sort-by-commitment">Part-time</span>
                    </div>
                </a>
            </div>
        </div>
        <div class="postings-group">
            <div class="posting" data-qa-posting-id="test-3">
                <a class="posting-title" href="https://jobs.lever.co/test/test-3">
                    <h5 data-qa="posting-name">Job 3</h5>
                    <div class="posting-categories">
                        <span class="sort-by-commitment">Contract</span>
                    </div>
                </a>
            </div>
        </div>
        <div class="postings-group">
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

            result = await lever_client.fetch_jobs("https://jobs.lever.co/test")

            # Verify normalization
            assert result['jobs'][0]['employment_type'] == 'Full-time'  # "Full Time" → "Full-time"
            assert result['jobs'][1]['employment_type'] == 'Part-time'  # Already correct
            assert result['jobs'][2]['employment_type'] == 'Contract'   # Already correct

    @pytest.mark.asyncio
    async def test_empty_job_board(self):
        """Test handling of job board with no open positions"""
        # Reset singleton client to ensure mock is used
        lever_client._client = None

        mock_html = '''
        <html>
        <body>
            <div class="postings-wrapper">
                <div class="no-postings">No open positions at this time.</div>
            </div>
        </body>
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

            result = await lever_client.fetch_jobs("https://jobs.lever.co/emptycompany")

            # Should return empty results, not error
            assert result['total_jobs'] == 0
            assert result['jobs'] == []

    @pytest.mark.asyncio
    async def test_page_parameter_ignored(self):
        """Test that page parameter is ignored (Lever doesn't paginate)"""
        # Reset singleton client to ensure mock is used
        lever_client._client = None

        mock_html = '<div class="postings-group"><div class="posting" data-qa-posting-id="test"><a class="posting-title" href="https://jobs.lever.co/test/test"><h5 data-qa="posting-name">Test Job</h5></a></div></div><div class="postings-group">'

        with patch('httpx.AsyncClient') as mock_client_class:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.text = mock_html
            mock_response.raise_for_status = MagicMock()

            mock_client = AsyncMock()
            mock_client.get = AsyncMock(return_value=mock_response)
            mock_client.is_closed = False
            mock_client_class.return_value = mock_client

            # Fetch with page=5 - should still fetch page 1 (page param ignored)
            result = await lever_client.fetch_jobs("https://jobs.lever.co/test", page=5)

            # Verify it didn't try to add page parameter to URL
            called_url = mock_client.get.call_args[0][0]
            assert '?' not in called_url  # No query params added
            assert called_url == "https://jobs.lever.co/test"

            # Always returns page 1
            assert result['current_page'] == 1
            assert result['total_pages'] == 1
