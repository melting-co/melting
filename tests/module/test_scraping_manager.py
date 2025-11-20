"""Module tests for ScrapingManager"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime
from melting.core.scraping.scraping_manager import scraping_manager
from melting.core.exceptions import ValidationException


# ============================================================================
# Validation Tests (mock companies_dao only)
# ============================================================================

@pytest.mark.asyncio
async def test_scrape_company_not_found():
    """Test scraping with non-existent company"""
    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        mock_companies.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not found"):
            await scraping_manager.scrape_company_greenhouse_jobs(
                company_id="00000000-0000-0000-0000-000000000000"
            )


@pytest.mark.asyncio
async def test_scrape_company_no_greenhouse_url():
    """Test scraping company without Greenhouse URL"""
    # Mock company without greenhouse URL
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "No URL Company"
    mock_company.job_board_urls = {}  # No greenhouse key

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        mock_companies.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="does not have a Greenhouse URL"):
            await scraping_manager.scrape_company_greenhouse_jobs(company_id=mock_company.id)


# ============================================================================
# Greenhouse Scraping Tests
# ============================================================================

@pytest.mark.asyncio
async def test_scrape_new_jobs():
    """Test scraping new jobs from Greenhouse"""
    # Mock company with Greenhouse URL
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Test Company"
    mock_company.job_board_urls = {"greenhouse": "https://job-boards.greenhouse.io/testcompany"}

    # Mock Greenhouse client response
    mock_greenhouse_response = {
        'total_jobs': 2,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 12345,
                'title': 'Backend Engineer',
                'location': 'San Francisco',
                'department': {'name': 'Engineering', 'path': ['Technology']},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12345',
                'content': 'Build awesome backend systems',
                'published_at': '2025-01-01'
            },
            {
                'id': 12346,
                'title': 'Frontend Engineer',
                'location': 'Remote',
                'department': {'name': 'Engineering', 'path': []},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12346',
                'content': 'Build amazing UIs',
                'published_at': '2025-01-02'
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=None)  # New jobs
                mock_jobs.create = AsyncMock()
                mock_fetch.return_value = mock_greenhouse_response

                # Run scraping
                result = await scraping_manager.scrape_company_greenhouse_jobs(
                    company_id=mock_company.id
                )

                # Verify results
                assert result['company_name'] == 'Test Company'
                assert result['total_jobs_found'] == 2
                assert result['new_jobs'] == 2
                assert result['updated_jobs'] == 0
                assert result['unchanged_jobs'] == 0
                assert len(result['errors']) == 0

                # Verify jobs were created
                assert mock_jobs.create.call_count == 2


@pytest.mark.asyncio
async def test_scrape_unchanged_jobs():
    """Test scraping when jobs already exist and haven't changed"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Test Company"
    mock_company.job_board_urls = {"greenhouse": "https://job-boards.greenhouse.io/testcompany"}

    # Mock existing job
    mock_existing_job = MagicMock()
    mock_existing_job.id = "job-id"
    mock_existing_job.title = "Backend Engineer"
    mock_existing_job.location = "San Francisco"
    mock_existing_job.description = "Build awesome backend systems"
    mock_existing_job.application_url = "https://job-boards.greenhouse.io/testcompany/jobs/12345"

    # Mock Greenhouse response with same job
    mock_greenhouse_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 12345,
                'title': 'Backend Engineer',
                'location': 'San Francisco',
                'department': {'name': 'Engineering', 'path': []},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12345',
                'content': 'Build awesome backend systems',
                'published_at': '2025-01-01'
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=mock_existing_job)
                mock_jobs.update = AsyncMock()
                mock_fetch.return_value = mock_greenhouse_response

                # Run scraping
                result = await scraping_manager.scrape_company_greenhouse_jobs(
                    company_id=mock_company.id
                )

                # Verify results - job is unchanged
                assert result['new_jobs'] == 0
                assert result['updated_jobs'] == 0
                assert result['unchanged_jobs'] == 1

                # Verify update was called (for scraped_at timestamp)
                mock_jobs.update.assert_called_once()


@pytest.mark.asyncio
async def test_scrape_updated_jobs():
    """Test scraping when existing job has changed"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Test Company"
    mock_company.job_board_urls = {"greenhouse": "https://job-boards.greenhouse.io/testcompany"}

    # Mock existing job with old description
    mock_existing_job = MagicMock()
    mock_existing_job.id = "job-id"
    mock_existing_job.title = "Backend Engineer"
    mock_existing_job.location = "San Francisco"
    mock_existing_job.description = "Old description"
    mock_existing_job.application_url = "https://job-boards.greenhouse.io/testcompany/jobs/12345"

    # Mock Greenhouse response with updated job
    mock_greenhouse_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 12345,
                'title': 'Backend Engineer',
                'location': 'San Francisco',
                'department': {'name': 'Engineering', 'path': []},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12345',
                'content': 'Updated description with new requirements',
                'published_at': '2025-01-01'
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=mock_existing_job)
                mock_jobs.update = AsyncMock()
                mock_fetch.return_value = mock_greenhouse_response

                # Run scraping
                result = await scraping_manager.scrape_company_greenhouse_jobs(
                    company_id=mock_company.id
                )

                # Verify results - job was updated
                assert result['new_jobs'] == 0
                assert result['updated_jobs'] == 1
                assert result['unchanged_jobs'] == 0

                # Verify update was called
                mock_jobs.update.assert_called_once()


@pytest.mark.asyncio
async def test_scrape_multiple_pages():
    """Test scraping with pagination"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Test Company"
    mock_company.job_board_urls = {"greenhouse": "https://job-boards.greenhouse.io/testcompany"}

    # Mock first page
    page1_response = {
        'total_jobs': 3,
        'total_pages': 2,
        'current_page': 1,
        'jobs': [
            {
                'id': 1,
                'title': 'Job 1',
                'location': 'Remote',
                'department': {'name': 'Eng', 'path': []},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/1',
                'content': 'Description 1',
                'published_at': '2025-01-01'
            }
        ]
    }

    # Mock second page
    page2_response = {
        'total_jobs': 3,
        'total_pages': 2,
        'current_page': 2,
        'jobs': [
            {
                'id': 2,
                'title': 'Job 2',
                'location': 'Remote',
                'department': {'name': 'Eng', 'path': []},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/2',
                'content': 'Description 2',
                'published_at': '2025-01-02'
            },
            {
                'id': 3,
                'title': 'Job 3',
                'location': 'Remote',
                'department': {'name': 'Eng', 'path': []},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/3',
                'content': 'Description 3',
                'published_at': '2025-01-03'
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=None)  # All new
                mock_jobs.create = AsyncMock()
                # Return different responses based on page number
                mock_fetch.side_effect = [page1_response, page2_response]

                # Run scraping
                result = await scraping_manager.scrape_company_greenhouse_jobs(
                    company_id=mock_company.id
                )

                # Verify results
                assert result['total_jobs_found'] == 3
                assert result['new_jobs'] == 3

                # Verify all jobs were created
                assert mock_jobs.create.call_count == 3

                # Verify fetch_jobs was called twice (once per page)
                assert mock_fetch.call_count == 2


@pytest.mark.asyncio
async def test_scrape_with_force_rescrape():
    """Test force_rescrape flag updates all jobs"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Test Company"
    mock_company.job_board_urls = {"greenhouse": "https://job-boards.greenhouse.io/testcompany"}

    # Mock existing job
    mock_existing_job = MagicMock()
    mock_existing_job.id = "job-id"
    mock_existing_job.title = "Backend Engineer"
    mock_existing_job.location = "San Francisco"
    mock_existing_job.description = "Same description"
    mock_existing_job.application_url = "https://job-boards.greenhouse.io/testcompany/jobs/12345"

    # Mock Greenhouse response with same job
    mock_greenhouse_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 12345,
                'title': 'Backend Engineer',
                'location': 'San Francisco',
                'department': {'name': 'Engineering', 'path': []},
                'absolute_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12345',
                'content': 'Same description',
                'published_at': '2025-01-01'
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=mock_existing_job)
                mock_jobs.update = AsyncMock()
                mock_fetch.return_value = mock_greenhouse_response

                # Run scraping with force_rescrape=True
                result = await scraping_manager.scrape_company_greenhouse_jobs(
                    company_id=mock_company.id,
                    force_rescrape=True
                )

                # Verify results - job was updated due to force flag
                assert result['new_jobs'] == 0
                assert result['updated_jobs'] == 1
                assert result['unchanged_jobs'] == 0

                # Verify update was called
                mock_jobs.update.assert_called_once()


# ============================================================================
# Unit Tests for _upsert_job helper (already properly mocked)
# ============================================================================

@pytest.mark.asyncio
async def test_timezone_aware_datetime_converted_to_utc_naive():
    """Test timezone-aware dates converted to UTC naive for PostgreSQL"""

    job_data = {
        "id": "12345",
        "title": "Engineer",
        "location": "SF",
        "absolute_url": "https://example.com",
        "published_at": "2025-11-14T10:00:00+05:00",  # UTC+5
        "content": "Description"
    }

    with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_dao:
        mock_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_dao.create = AsyncMock()

        await scraping_manager._upsert_job(
            company_id="company-123",
            job_data=job_data,
            source="greenhouse"
        )

        call_args = mock_dao.create.call_args[0][0]
        posted_date = call_args["posted_date"]

        # Should be timezone-naive (tzinfo=None) for PostgreSQL compatibility
        assert posted_date.tzinfo is None


@pytest.mark.asyncio
async def test_invalid_date_string_handled_gracefully():
    """Test invalid date string doesn't crash scraping"""

    job_data = {
        "id": "12345",
        "title": "Engineer",
        "location": "SF",
        "absolute_url": "https://example.com",
        "published_at": "invalid-date-string",
        "content": "Description"
    }

    with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_dao:
        mock_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_dao.create = AsyncMock()

        # Should not raise exception
        await scraping_manager._upsert_job(
            company_id="company-123",
            job_data=job_data,
            source="greenhouse"
        )

        call_args = mock_dao.create.call_args[0][0]
        # Should be None if parsing fails
        assert call_args["posted_date"] is None


@pytest.mark.asyncio
async def test_external_id_converted_to_string():
    """Test external_id is always converted to string"""

    job_data = {
        "id": 12345,  # Integer from Greenhouse
        "title": "Engineer",
        "location": "SF",
        "absolute_url": "https://example.com",
        "content": "Description"
    }

    with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_dao:
        mock_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_dao.create = AsyncMock()

        await scraping_manager._upsert_job(
            company_id="company-123",
            job_data=job_data,
            source="greenhouse"
        )

        call_args = mock_dao.create.call_args[0][0]
        # Should be string "12345"
        assert call_args["external_id"] == "12345"
        assert isinstance(call_args["external_id"], str)


# ============================================================================
# Ashby Scraping Tests
# ============================================================================

@pytest.mark.asyncio
async def test_scrape_ashby_company_not_found():
    """Test Ashby scraping with non-existent company"""
    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        mock_companies.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not found"):
            await scraping_manager.scrape_company_ashby_jobs(
                company_id="00000000-0000-0000-0000-000000000000"
            )


@pytest.mark.asyncio
async def test_scrape_ashby_company_no_url():
    """Test scraping company without Ashby URL"""
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "No URL Company"
    mock_company.job_board_urls = {}  # No ashby key

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        mock_companies.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="does not have an Ashby URL"):
            await scraping_manager.scrape_company_ashby_jobs(company_id=mock_company.id)


@pytest.mark.asyncio
async def test_scrape_ashby_new_jobs():
    """Test scraping new jobs from Ashby"""
    # Mock company with Ashby URL
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Ashby Test Company"
    mock_company.job_board_urls = {"ashby": "https://jobs.ashbyhq.com/ashby-test"}

    # Mock Ashby client response
    mock_ashby_response = {
        'total_jobs': 2,
        'total_pages': 1,
        'current_page': 1,
        'company_slug': 'ashby-test',
        'jobs': [
            {
                'id': 'job-uuid-1',
                'title': 'Backend Engineer',
                'locationName': 'San Francisco',
                'departmentName': 'Engineering',
                'teamName': 'Backend',
                'employmentType': 'FullTime',
                'workplaceType': 'OnSite',
                'compensationTierSummary': '$180K – $230K • Offers Equity',
                'publishedDate': '2025-01-01',
                'updatedAt': '2025-01-01T10:00:00Z',
                'isListed': True,
                'secondaryLocations': []
            },
            {
                'id': 'job-uuid-2',
                'title': 'Frontend Engineer',
                'locationName': 'Remote',
                'departmentName': 'Engineering',
                'teamName': 'Frontend',
                'employmentType': 'FullTime',
                'workplaceType': 'Remote',
                'compensationTierSummary': '$160K – $210K',
                'publishedDate': '2025-01-02',
                'updatedAt': '2025-01-02T10:00:00Z',
                'isListed': True,
                'secondaryLocations': []
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.ashby_client.ashby_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=None)  # New jobs
                mock_jobs.create = AsyncMock()
                mock_fetch.return_value = mock_ashby_response

                # Run scraping
                result = await scraping_manager.scrape_company_ashby_jobs(
                    company_id=mock_company.id
                )

                # Verify results
                assert result['company_name'] == 'Ashby Test Company'
                assert result['total_jobs_found'] == 2
                assert result['new_jobs'] == 2
                assert result['updated_jobs'] == 0
                assert result['unchanged_jobs'] == 0
                assert len(result['errors']) == 0

                # Verify jobs were created
                assert mock_jobs.create.call_count == 2


@pytest.mark.asyncio
async def test_scrape_ashby_unchanged_jobs():
    """Test Ashby scraping when jobs already exist and haven't changed"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Ashby Test Company"
    mock_company.job_board_urls = {"ashby": "https://jobs.ashbyhq.com/ashby-test"}

    # Mock existing job
    mock_existing_job = MagicMock()
    mock_existing_job.id = "job-id"
    mock_existing_job.title = "Backend Engineer"
    mock_existing_job.location = "San Francisco"
    mock_existing_job.description = None
    mock_existing_job.application_url = "https://jobs.ashbyhq.com/ashby-test/job-uuid-1"

    # Mock Ashby response with same job
    mock_ashby_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'company_slug': 'ashby-test',
        'jobs': [
            {
                'id': 'job-uuid-1',
                'title': 'Backend Engineer',
                'locationName': 'San Francisco',
                'departmentName': 'Engineering',
                'teamName': 'Backend',
                'employmentType': 'FullTime',
                'workplaceType': 'OnSite',
                'compensationTierSummary': '$180K – $230K',
                'publishedDate': '2025-01-01',
                'isListed': True
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.ashby_client.ashby_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=mock_existing_job)
                mock_jobs.update = AsyncMock()
                mock_fetch.return_value = mock_ashby_response

                # Run scraping
                result = await scraping_manager.scrape_company_ashby_jobs(
                    company_id=mock_company.id
                )

                # Verify results - job is unchanged
                assert result['new_jobs'] == 0
                assert result['updated_jobs'] == 0
                assert result['unchanged_jobs'] == 1


@pytest.mark.asyncio
async def test_scrape_ashby_updated_jobs():
    """Test Ashby scraping when existing job has changed"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Ashby Test Company"
    mock_company.job_board_urls = {"ashby": "https://jobs.ashbyhq.com/ashby-test"}

    # Mock existing job with old location
    mock_existing_job = MagicMock()
    mock_existing_job.id = "job-id"
    mock_existing_job.title = "Backend Engineer"
    mock_existing_job.location = "San Francisco"
    mock_existing_job.description = None
    mock_existing_job.application_url = "https://jobs.ashbyhq.com/ashby-test/job-uuid-1"

    # Mock Ashby response with updated job (changed location)
    mock_ashby_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'company_slug': 'ashby-test',
        'jobs': [
            {
                'id': 'job-uuid-1',
                'title': 'Backend Engineer',
                'locationName': 'New York',  # Changed location
                'departmentName': 'Engineering',
                'employmentType': 'FullTime',
                'publishedDate': '2025-01-01',
                'isListed': True
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.ashby_client.ashby_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=mock_existing_job)
                mock_jobs.update = AsyncMock()
                mock_fetch.return_value = mock_ashby_response

                # Run scraping
                result = await scraping_manager.scrape_company_ashby_jobs(
                    company_id=mock_company.id
                )

                # Verify results - job was updated
                assert result['new_jobs'] == 0
                assert result['updated_jobs'] == 1
                assert result['unchanged_jobs'] == 0

                # Verify update was called
                mock_jobs.update.assert_called_once()


@pytest.mark.asyncio
async def test_ashby_field_mapping():
    """Test Ashby-specific field mapping in _upsert_job"""

    job_data = {
        "id": "ashby-uuid-123",
        "title": "Software Engineer",
        "locationName": "San Francisco",
        "departmentName": "Engineering",
        "teamName": "Backend",
        "employmentType": "FullTime",
        "workplaceType": "Hybrid",
        "compensationTierSummary": "$200K – $250K • Equity",
        "publishedDate": "2025-01-15",
        "updatedAt": "2025-01-15T12:00:00Z",
        "secondaryLocations": [],
        "company_slug": "test-company"
    }

    with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_dao:
        mock_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_dao.create = AsyncMock()

        await scraping_manager._upsert_job(
            company_id="company-123",
            job_data=job_data,
            source="ashby"
        )

        call_args = mock_dao.create.call_args[0][0]

        # Verify Ashby field mapping
        assert call_args["external_id"] == "ashby-uuid-123"
        assert call_args["title"] == "Software Engineer"
        assert call_args["location"] == "San Francisco"
        assert call_args["employment_type"] == "FullTime"
        assert call_args["scraper_source"] == "ashby"
        assert call_args["description"] is None  # List-only scraping
        assert call_args["application_url"] == "https://jobs.ashbyhq.com/test-company/ashby-uuid-123"

        # Verify scraper_metadata contains Ashby-specific fields
        metadata = call_args["scraper_metadata"]
        assert metadata is not None
        assert metadata["workplace_type"] == "Hybrid"
        assert metadata["compensation_summary"] == "$200K – $250K • Equity"
        assert metadata["team_name"] == "Backend"
        assert metadata["department_name"] == "Engineering"


@pytest.mark.asyncio
async def test_unsupported_source_raises_validation_exception():
    """Test that unsupported job board source raises ValidationException"""

    job_data = {
        "id": "123",
        "title": "Engineer",
    }

    with pytest.raises(ValidationException, match="Unsupported job board source: unknown_source"):
        await scraping_manager._upsert_job(
            company_id="company-123",
            job_data=job_data,
            source="unknown_source"
        )


# ============================================================================
# Lever Scraping Tests
# ============================================================================

@pytest.mark.asyncio
async def test_scrape_lever_company_not_found():
    """Test Lever scraping with non-existent company"""
    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        mock_companies.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not found"):
            await scraping_manager.scrape_company_lever_jobs(
                company_id="00000000-0000-0000-0000-000000000000"
            )


@pytest.mark.asyncio
async def test_scrape_lever_company_no_url():
    """Test scraping company without Lever URL"""
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "No URL Company"
    mock_company.job_board_urls = {}  # No lever key

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        mock_companies.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="does not have a Lever URL"):
            await scraping_manager.scrape_company_lever_jobs(company_id=mock_company.id)


@pytest.mark.asyncio
async def test_scrape_lever_new_jobs():
    """Test scraping new jobs from Lever"""
    # Mock company with Lever URL
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Lever Test Company"
    mock_company.job_board_urls = {"lever": "https://jobs.lever.co/levertest"}

    # Mock Lever client response
    mock_lever_response = {
        'total_jobs': 2,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 'lever-job-1',
                'title': 'Software Engineer',
                'location': 'Remote',
                'department': 'Engineering',
                'absolute_url': 'https://jobs.lever.co/levertest/lever-job-1',
                'employment_type': 'Full-time',
                'workplace_type': 'Remote',
                'content': None,
                'published_at': None
            },
            {
                'id': 'lever-job-2',
                'title': 'Product Manager',
                'location': 'San Francisco, CA',
                'department': None,
                'absolute_url': 'https://jobs.lever.co/levertest/lever-job-2',
                'employment_type': 'Full-time',
                'workplace_type': 'Hybrid',
                'content': None,
                'published_at': None
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.lever_client.lever_client.fetch_jobs',
                       new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=None)  # New jobs
                mock_jobs.create = AsyncMock()
                mock_fetch.return_value = mock_lever_response

                result = await scraping_manager.scrape_company_lever_jobs(
                    company_id=mock_company.id
                )

                # Verify results
                assert result['company_name'] == 'Lever Test Company'
                assert result['total_jobs_found'] == 2
                assert result['new_jobs'] == 2
                assert result['updated_jobs'] == 0
                assert result['unchanged_jobs'] == 0
                assert result['errors'] == []

                # Verify jobs were created
                assert mock_jobs.create.call_count == 2


@pytest.mark.asyncio
async def test_scrape_lever_unchanged_jobs():
    """Test re-scraping existing Lever jobs (no changes)"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Lever Test Company"
    mock_company.job_board_urls = {"lever": "https://jobs.lever.co/levertest"}

    # Mock existing job
    mock_existing_job = MagicMock()
    mock_existing_job.id = "job-id"
    mock_existing_job.title = "Software Engineer"
    mock_existing_job.location = "Remote"
    mock_existing_job.description = None
    mock_existing_job.application_url = "https://jobs.lever.co/levertest/lever-job-1"

    # Mock Lever client response
    mock_lever_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 'lever-job-1',
                'title': 'Software Engineer',
                'location': 'Remote',
                'department': 'Engineering',
                'absolute_url': 'https://jobs.lever.co/levertest/lever-job-1',
                'employment_type': 'Full-time',
                'workplace_type': 'Remote',
                'content': None,
                'published_at': None
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.lever_client.lever_client.fetch_jobs',
                       new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=mock_existing_job)
                mock_jobs.update = AsyncMock()
                mock_fetch.return_value = mock_lever_response

                # First scrape should be unchanged
                result = await scraping_manager.scrape_company_lever_jobs(
                    company_id=mock_company.id
                )
                assert result['new_jobs'] == 0
                assert result['unchanged_jobs'] == 1


@pytest.mark.asyncio
async def test_scrape_lever_updated_jobs():
    """Test re-scraping existing Lever jobs with changes"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Lever Test Company"
    mock_company.job_board_urls = {"lever": "https://jobs.lever.co/levertest"}

    # Mock existing job with old location
    mock_existing_job = MagicMock()
    mock_existing_job.id = "job-id"
    mock_existing_job.title = "Software Engineer"
    mock_existing_job.location = "Remote"
    mock_existing_job.description = None
    mock_existing_job.application_url = "https://jobs.lever.co/levertest/lever-job-1"

    # Mock Lever response with updated location
    mock_lever_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 'lever-job-1',
                'title': 'Software Engineer',
                'location': 'San Francisco, CA',  # Changed
                'department': 'Engineering',
                'absolute_url': 'https://jobs.lever.co/levertest/lever-job-1',
                'employment_type': 'Full-time',
                'workplace_type': 'Hybrid',  # Changed
                'content': None,
                'published_at': None
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.lever_client.lever_client.fetch_jobs',
                       new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=mock_existing_job)
                mock_jobs.update = AsyncMock()
                mock_fetch.return_value = mock_lever_response

                result = await scraping_manager.scrape_company_lever_jobs(
                    company_id=mock_company.id
                )
                assert result['updated_jobs'] == 1

                # Verify update was called
                mock_jobs.update.assert_called_once()


@pytest.mark.asyncio
async def test_scrape_lever_field_mapping():
    """Test Lever-specific field mapping to database schema"""
    # Mock company
    mock_company = MagicMock()
    mock_company.id = "company-id"
    mock_company.name = "Lever Test Company"
    mock_company.job_board_urls = {"lever": "https://jobs.lever.co/levertest"}

    mock_lever_response = {
        'total_jobs': 1,
        'total_pages': 1,
        'current_page': 1,
        'jobs': [
            {
                'id': 'lever-job-1',
                'title': 'Senior Backend Engineer',
                'location': 'New York, NY',
                'department': 'Platform Engineering',
                'absolute_url': 'https://jobs.lever.co/levertest/lever-job-1',
                'employment_type': 'Full-time',
                'workplace_type': 'On-site',
                'content': None,  # Not available on listing page
                'published_at': None  # Not available on listing page
            }
        ]
    }

    with patch('melting.core.scraping.scraping_manager.companies_dao') as mock_companies:
        with patch('melting.core.scraping.scraping_manager.jobs_dao') as mock_jobs:
            with patch('melting.connectors.lever_client.lever_client.fetch_jobs',
                       new_callable=AsyncMock) as mock_fetch:
                mock_companies.get_by_id = AsyncMock(return_value=mock_company)
                mock_jobs.get_by_external_id = AsyncMock(return_value=None)
                mock_jobs.create = AsyncMock()
                mock_fetch.return_value = mock_lever_response

                await scraping_manager.scrape_company_lever_jobs(
                    company_id=mock_company.id
                )

                # Verify field mapping in create call
                mock_jobs.create.assert_called_once()
                call_args = mock_jobs.create.call_args[0][0]

                assert call_args['title'] == 'Senior Backend Engineer'
                assert call_args['location'] == 'New York, NY'
                assert call_args['employment_type'] == 'Full-time'
                assert call_args['application_url'] == 'https://jobs.lever.co/levertest/lever-job-1'
                assert call_args['external_id'] == 'lever-job-1'
                assert call_args['scraper_source'] == 'lever'
                assert call_args['description'] is None
                assert call_args['posted_date'] is None

                # Verify scraper_metadata JSONB
                metadata = call_args['scraper_metadata']
                assert metadata is not None
                assert metadata['workplace_type'] == 'On-site'
                assert metadata['department'] == 'Platform Engineering'
