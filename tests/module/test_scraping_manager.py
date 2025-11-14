"""Module tests for ScrapingManager"""
import pytest
from unittest.mock import AsyncMock, patch
from melting.core.scraping.scraping_manager import scraping_manager
from melting.core.dao import companies_dao, jobs_dao
from melting.core.exceptions import ValidationException


@pytest.fixture
async def test_company_with_greenhouse(clean_database):
    """Create a test company with Greenhouse URL"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })

    # Add Greenhouse URL
    await companies_dao.update_job_board_urls(
        company.id,
        {"greenhouse": "https://job-boards.greenhouse.io/testcompany"}
    )

    # Fetch updated company
    return await companies_dao.get_by_id(company.id)


@pytest.mark.asyncio
async def test_scrape_company_not_found(clean_database):
    """Test scraping with non-existent company"""
    with pytest.raises(ValidationException, match="Company not found"):
        await scraping_manager.scrape_company_greenhouse_jobs(
            company_id="00000000-0000-0000-0000-000000000000"
        )


@pytest.mark.asyncio
async def test_scrape_company_no_greenhouse_url(clean_database):
    """Test scraping company without Greenhouse URL"""
    company = await companies_dao.create({
        "name": "No URL Company",
        "website": "https://nourl.com"
    })

    with pytest.raises(ValidationException, match="does not have a Greenhouse URL"):
        await scraping_manager.scrape_company_greenhouse_jobs(company_id=company.id)


@pytest.mark.asyncio
async def test_scrape_new_jobs(test_company_with_greenhouse):
    """Test scraping new jobs from Greenhouse"""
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

    with patch('melting.connectors.greenhouse.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_greenhouse_response

        # Run scraping
        result = await scraping_manager.scrape_company_greenhouse_jobs(
            company_id=test_company_with_greenhouse.id
        )

        # Verify results
        assert result['company_name'] == 'Test Company'
        assert result['total_jobs_found'] == 2
        assert result['new_jobs'] == 2
        assert result['updated_jobs'] == 0
        assert result['unchanged_jobs'] == 0
        assert len(result['errors']) == 0

        # Verify jobs were created in database
        job1 = await jobs_dao.get_by_external_id('12345', 'greenhouse')
        assert job1 is not None
        assert job1.title == 'Backend Engineer'
        assert job1.location == 'San Francisco'

        job2 = await jobs_dao.get_by_external_id('12346', 'greenhouse')
        assert job2 is not None
        assert job2.title == 'Frontend Engineer'
        assert job2.location == 'Remote'


@pytest.mark.asyncio
async def test_scrape_unchanged_jobs(test_company_with_greenhouse):
    """Test scraping when jobs already exist and haven't changed"""
    # Create existing job
    await jobs_dao.create({
        'company_id': test_company_with_greenhouse.id,
        'title': 'Backend Engineer',
        'location': 'San Francisco',
        'application_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12345',
        'external_id': '12345',
        'scraper_source': 'greenhouse',
        'description': 'Build awesome backend systems'
    })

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

    with patch('melting.connectors.greenhouse.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_greenhouse_response

        # Run scraping
        result = await scraping_manager.scrape_company_greenhouse_jobs(
            company_id=test_company_with_greenhouse.id
        )

        # Verify results - job is unchanged
        assert result['new_jobs'] == 0
        assert result['updated_jobs'] == 0
        assert result['unchanged_jobs'] == 1


@pytest.mark.asyncio
async def test_scrape_updated_jobs(test_company_with_greenhouse):
    """Test scraping when existing job has changed"""
    # Create existing job
    await jobs_dao.create({
        'company_id': test_company_with_greenhouse.id,
        'title': 'Backend Engineer',
        'location': 'San Francisco',
        'application_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12345',
        'external_id': '12345',
        'scraper_source': 'greenhouse',
        'description': 'Old description'
    })

    # Mock Greenhouse response with updated job (new description)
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

    with patch('melting.connectors.greenhouse.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_greenhouse_response

        # Run scraping
        result = await scraping_manager.scrape_company_greenhouse_jobs(
            company_id=test_company_with_greenhouse.id
        )

        # Verify results - job was updated
        assert result['new_jobs'] == 0
        assert result['updated_jobs'] == 1
        assert result['unchanged_jobs'] == 0

        # Verify job was updated in database
        job = await jobs_dao.get_by_external_id('12345', 'greenhouse')
        assert job.description == 'Updated description with new requirements'


@pytest.mark.asyncio
async def test_scrape_multiple_pages(test_company_with_greenhouse):
    """Test scraping with pagination"""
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

    with patch('melting.connectors.greenhouse.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        # Return different responses based on page number
        mock_fetch.side_effect = [page1_response, page2_response]

        # Run scraping
        result = await scraping_manager.scrape_company_greenhouse_jobs(
            company_id=test_company_with_greenhouse.id
        )

        # Verify results
        assert result['total_jobs_found'] == 3
        assert result['new_jobs'] == 3

        # Verify all jobs were created
        job1 = await jobs_dao.get_by_external_id('1', 'greenhouse')
        job2 = await jobs_dao.get_by_external_id('2', 'greenhouse')
        job3 = await jobs_dao.get_by_external_id('3', 'greenhouse')

        assert job1 is not None
        assert job2 is not None
        assert job3 is not None

        # Verify fetch_jobs was called twice (once per page)
        assert mock_fetch.call_count == 2


@pytest.mark.asyncio
async def test_scrape_with_force_rescrape(test_company_with_greenhouse):
    """Test force_rescrape flag updates all jobs"""
    # Create existing job
    await jobs_dao.create({
        'company_id': test_company_with_greenhouse.id,
        'title': 'Backend Engineer',
        'location': 'San Francisco',
        'application_url': 'https://job-boards.greenhouse.io/testcompany/jobs/12345',
        'external_id': '12345',
        'scraper_source': 'greenhouse',
        'description': 'Same description'
    })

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

    with patch('melting.connectors.greenhouse.greenhouse_client.greenhouse_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_greenhouse_response

        # Run scraping with force_rescrape=True
        result = await scraping_manager.scrape_company_greenhouse_jobs(
            company_id=test_company_with_greenhouse.id,
            force_rescrape=True
        )

        # Verify results - job was updated due to force flag
        assert result['new_jobs'] == 0
        assert result['updated_jobs'] == 1
        assert result['unchanged_jobs'] == 0
