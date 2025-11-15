"""Module tests for ScrapingManager"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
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


@pytest.fixture
async def test_company_with_ashby(clean_database):
    """Create a test company with Ashby URL"""
    company = await companies_dao.create({
        "name": "Ashby Test Company",
        "website": "https://ashbytest.com"
    })

    # Add Ashby URL
    await companies_dao.update_job_board_urls(
        company.id,
        {"ashby": "https://jobs.ashbyhq.com/ashby-test"}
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
async def test_scrape_ashby_company_not_found(clean_database):
    """Test Ashby scraping with non-existent company"""
    with pytest.raises(ValidationException, match="Company not found"):
        await scraping_manager.scrape_company_ashby_jobs(
            company_id="00000000-0000-0000-0000-000000000000"
        )


@pytest.mark.asyncio
async def test_scrape_ashby_company_no_url(clean_database):
    """Test scraping company without Ashby URL"""
    company = await companies_dao.create({
        "name": "No URL Company",
        "website": "https://nourl.com"
    })

    with pytest.raises(ValidationException, match="does not have an Ashby URL"):
        await scraping_manager.scrape_company_ashby_jobs(company_id=company.id)


@pytest.mark.asyncio
async def test_scrape_ashby_new_jobs(test_company_with_ashby):
    """Test scraping new jobs from Ashby"""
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

    with patch('melting.connectors.ashby.ashby_client.ashby_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_ashby_response

        # Run scraping
        result = await scraping_manager.scrape_company_ashby_jobs(
            company_id=test_company_with_ashby.id
        )

        # Verify results
        assert result['company_name'] == 'Ashby Test Company'
        assert result['total_jobs_found'] == 2
        assert result['new_jobs'] == 2
        assert result['updated_jobs'] == 0
        assert result['unchanged_jobs'] == 0
        assert len(result['errors']) == 0

        # Verify jobs were created in database
        job1 = await jobs_dao.get_by_external_id('job-uuid-1', 'ashby')
        assert job1 is not None
        assert job1.title == 'Backend Engineer'
        assert job1.location == 'San Francisco'
        assert job1.employment_type == 'FullTime'
        assert job1.scraper_source == 'ashby'
        assert job1.scraper_metadata is not None
        assert job1.scraper_metadata['workplace_type'] == 'OnSite'
        assert job1.scraper_metadata['compensation_summary'] == '$180K – $230K • Offers Equity'

        job2 = await jobs_dao.get_by_external_id('job-uuid-2', 'ashby')
        assert job2 is not None
        assert job2.title == 'Frontend Engineer'
        assert job2.location == 'Remote'
        assert job2.scraper_metadata['workplace_type'] == 'Remote'


@pytest.mark.asyncio
async def test_scrape_ashby_unchanged_jobs(test_company_with_ashby):
    """Test Ashby scraping when jobs already exist and haven't changed"""
    # Create existing job
    await jobs_dao.create({
        'company_id': test_company_with_ashby.id,
        'title': 'Backend Engineer',
        'location': 'San Francisco',
        'application_url': 'https://jobs.ashbyhq.com/ashby-test/job-uuid-1',
        'external_id': 'job-uuid-1',
        'scraper_source': 'ashby',
        'employment_type': 'FullTime',
        'description': None  # List-only scraping
    })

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

    with patch('melting.connectors.ashby.ashby_client.ashby_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_ashby_response

        # Run scraping
        result = await scraping_manager.scrape_company_ashby_jobs(
            company_id=test_company_with_ashby.id
        )

        # Verify results - job is unchanged
        assert result['new_jobs'] == 0
        assert result['updated_jobs'] == 0
        assert result['unchanged_jobs'] == 1


@pytest.mark.asyncio
async def test_scrape_ashby_updated_jobs(test_company_with_ashby):
    """Test Ashby scraping when existing job has changed"""
    # Create existing job
    await jobs_dao.create({
        'company_id': test_company_with_ashby.id,
        'title': 'Backend Engineer',
        'location': 'San Francisco',
        'application_url': 'https://jobs.ashbyhq.com/ashby-test/job-uuid-1',
        'external_id': 'job-uuid-1',
        'scraper_source': 'ashby',
        'description': None
    })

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

    with patch('melting.connectors.ashby.ashby_client.ashby_client.fetch_jobs', new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_ashby_response

        # Run scraping
        result = await scraping_manager.scrape_company_ashby_jobs(
            company_id=test_company_with_ashby.id
        )

        # Verify results - job was updated
        assert result['new_jobs'] == 0
        assert result['updated_jobs'] == 1
        assert result['unchanged_jobs'] == 0

        # Verify job was updated in database
        job = await jobs_dao.get_by_external_id('job-uuid-1', 'ashby')
        assert job.location == 'New York'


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


# ===== LEVER TESTS =====

@pytest.fixture
async def test_company_with_lever(clean_database):
    """Create a test company with Lever URL"""
    company = await companies_dao.create({
        "name": "Lever Test Company",
        "website": "https://levertest.com"
    })

    # Add Lever URL
    await companies_dao.update_job_board_urls(
        company.id,
        {"lever": "https://jobs.lever.co/levertest"}
    )

    # Fetch updated company
    return await companies_dao.get_by_id(company.id)


@pytest.mark.asyncio
async def test_scrape_lever_company_not_found(clean_database):
    """Test Lever scraping with non-existent company"""
    with pytest.raises(ValidationException, match="Company not found"):
        await scraping_manager.scrape_company_lever_jobs(
            company_id="00000000-0000-0000-0000-000000000000"
        )


@pytest.mark.asyncio
async def test_scrape_lever_company_no_url(clean_database):
    """Test scraping company without Lever URL"""
    company = await companies_dao.create({
        "name": "No URL Company",
        "website": "https://nourl.com"
    })

    with pytest.raises(ValidationException, match="does not have a Lever URL"):
        await scraping_manager.scrape_company_lever_jobs(company_id=company.id)


@pytest.mark.asyncio
async def test_scrape_lever_new_jobs(test_company_with_lever):
    """Test scraping new jobs from Lever"""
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

    with patch('melting.connectors.lever.lever_client.lever_client.fetch_jobs',
               new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_lever_response

        result = await scraping_manager.scrape_company_lever_jobs(
            company_id=test_company_with_lever.id
        )

        # Verify results
        assert result['company_name'] == 'Lever Test Company'
        assert result['total_jobs_found'] == 2
        assert result['new_jobs'] == 2
        assert result['updated_jobs'] == 0
        assert result['unchanged_jobs'] == 0
        assert result['errors'] == []

        # Verify jobs were created in database
        jobs = await jobs_dao.search(company_id=test_company_with_lever.id)
        assert len(jobs) == 2

        # Verify first job
        job1 = next(j for j in jobs if j.external_id == 'lever-job-1')
        assert job1.title == 'Software Engineer'
        assert job1.location == 'Remote'
        assert job1.employment_type == 'Full-time'
        assert job1.scraper_source == 'lever'
        assert job1.scraper_metadata['workplace_type'] == 'Remote'
        assert job1.scraper_metadata['department'] == 'Engineering'


@pytest.mark.asyncio
async def test_scrape_lever_unchanged_jobs(test_company_with_lever):
    """Test re-scraping existing Lever jobs (no changes)"""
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

    with patch('melting.connectors.lever.lever_client.lever_client.fetch_jobs',
               new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_lever_response

        # First scrape - should create new job
        result1 = await scraping_manager.scrape_company_lever_jobs(
            company_id=test_company_with_lever.id
        )
        assert result1['new_jobs'] == 1

        # Second scrape - should be unchanged
        result2 = await scraping_manager.scrape_company_lever_jobs(
            company_id=test_company_with_lever.id
        )
        assert result2['new_jobs'] == 0
        assert result2['unchanged_jobs'] == 1


@pytest.mark.asyncio
async def test_scrape_lever_updated_jobs(test_company_with_lever):
    """Test re-scraping existing Lever jobs with changes"""
    # Initial job
    initial_job = {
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

    # Updated job with changed location
    updated_job = {
        **initial_job,
        'location': 'San Francisco, CA',  # Changed
        'workplace_type': 'Hybrid'  # Changed
    }

    with patch('melting.connectors.lever.lever_client.lever_client.fetch_jobs',
               new_callable=AsyncMock) as mock_fetch:
        # First scrape - create job
        mock_fetch.return_value = {
            'total_jobs': 1,
            'total_pages': 1,
            'current_page': 1,
            'jobs': [initial_job]
        }
        result1 = await scraping_manager.scrape_company_lever_jobs(
            company_id=test_company_with_lever.id
        )
        assert result1['new_jobs'] == 1

        # Second scrape - update job
        mock_fetch.return_value = {
            'total_jobs': 1,
            'total_pages': 1,
            'current_page': 1,
            'jobs': [updated_job]
        }
        result2 = await scraping_manager.scrape_company_lever_jobs(
            company_id=test_company_with_lever.id
        )
        assert result2['updated_jobs'] == 1

        # Verify job was updated
        jobs = await jobs_dao.search(company_id=test_company_with_lever.id)
        assert len(jobs) == 1
        assert jobs[0].location == 'San Francisco, CA'
        assert jobs[0].scraper_metadata['workplace_type'] == 'Hybrid'


@pytest.mark.asyncio
async def test_scrape_lever_field_mapping(test_company_with_lever):
    """Test Lever-specific field mapping to database schema"""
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

    with patch('melting.connectors.lever.lever_client.lever_client.fetch_jobs',
               new_callable=AsyncMock) as mock_fetch:
        mock_fetch.return_value = mock_lever_response

        await scraping_manager.scrape_company_lever_jobs(
            company_id=test_company_with_lever.id
        )

        # Verify field mapping
        jobs = await jobs_dao.search(company_id=test_company_with_lever.id)
        assert len(jobs) == 1

        job = jobs[0]
        assert job.title == 'Senior Backend Engineer'
        assert job.location == 'New York, NY'
        assert job.employment_type == 'Full-time'
        assert job.application_url == 'https://jobs.lever.co/levertest/lever-job-1'
        assert job.external_id == 'lever-job-1'
        assert job.scraper_source == 'lever'
        assert job.description is None  # Not available on listing page
        assert job.posted_date is None  # Not available on listing page

        # Verify scraper_metadata JSONB
        metadata = job.scraper_metadata
        assert metadata is not None
        assert metadata['workplace_type'] == 'On-site'
        assert metadata['department'] == 'Platform Engineering'
