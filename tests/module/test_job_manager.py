"""Module tests for JobManager"""
import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.jobs.job_manager import job_manager, FRESHNESS_DAYS
from melting.core.dao.models import Job, Company
from melting.core.exceptions import ResourceNotFoundException, ValidationException, SystemOperationException


@pytest.mark.asyncio
async def test_create_job():
    """Test creating a job via manager"""
    # Mock company
    mock_company = Company(
        id="test-company-id",
        name="Test Company",
        website="https://test.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    # Mock job that will be created
    mock_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Software Engineer",
        application_url="https://test.com/jobs/1",
        location="Remote",
        role_type="Backend",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
            # Setup mocks
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_by_company_and_url = AsyncMock(return_value=None)  # No existing job
            mock_jobs_dao.create = AsyncMock(return_value=mock_job)

            # Call manager
            job = await job_manager.create_job(
                company_id="test-company-id",
                title="Software Engineer",
                application_url="https://test.com/jobs/1",
                location="Remote",
                role_type="Backend"
            )

            # Assertions
            assert job["title"] == "Software Engineer"
            assert job["company_id"] == "test-company-id"

            # Verify DAO was called
            mock_companies_dao.get_by_id.assert_called_once_with("test-company-id")
            mock_jobs_dao.get_by_company_and_url.assert_called_once_with("test-company-id", "https://test.com/jobs/1")
            mock_jobs_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_create_job_validation():
    """Test job creation validation"""
    # Mock company (for context)
    mock_company = Company(
        id="test-company-id",
        name="Test Company",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)

        # Missing title
        with pytest.raises(ValidationException, match="title is required"):
            await job_manager.create_job(
                company_id="test-company-id",
                title="",
                application_url="https://test.com/jobs/1"
            )

        # Missing URL
        with pytest.raises(ValidationException, match="Application URL is required"):
            await job_manager.create_job(
                company_id="test-company-id",
                title="Engineer",
                application_url=""
            )


@pytest.mark.asyncio
async def test_create_job_invalid_company():
    """Test creating job with invalid company ID"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        # Mock get_by_id to return None (company not found)
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Invalid company ID"):
            await job_manager.create_job(
                company_id="00000000-0000-0000-0000-000000000000",
                title="Engineer",
                application_url="https://test.com/jobs/1"
            )

        mock_companies_dao.get_by_id.assert_called_once()


@pytest.mark.asyncio
async def test_search_jobs():
    """Test searching jobs"""
    # Mock job search results
    mock_jobs = [
        Job(
            id="job-1",
            company_id="test-company-id",
            title="Backend Engineer",
            application_url="https://test.com/jobs/1",
            role_type="Backend",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    ]

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        # Mock search to return list of jobs
        mock_jobs_dao.search = AsyncMock(return_value=mock_jobs)

        # Search
        result = await job_manager.search_jobs(role_type="Backend")

        assert result["count"] == 1
        assert result["jobs"][0]["title"] == "Backend Engineer"

        # Verify DAO was called
        mock_jobs_dao.search.assert_called_once()


@pytest.mark.asyncio
async def test_bulk_upsert():
    """Verifies multiple jobs can be upserted in a single call"""
    jobs_data = [
        {
            "company_id": "test-company-id",
            "title": "Job 1",
            "application_url": "https://test.com/jobs/1"
        },
        {
            "company_id": "test-company-id",
            "title": "Job 2",
            "application_url": "https://test.com/jobs/2"
        }
    ]

    # Mock jobs that will be returned
    mock_jobs = [
        Job(
            id="job-1",
            company_id="test-company-id",
            title="Job 1",
            application_url="https://test.com/jobs/1",
            created_at=datetime.now(),
            updated_at=datetime.now()
        ),
        Job(
            id="job-2",
            company_id="test-company-id",
            title="Job 2",
            application_url="https://test.com/jobs/2",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    ]

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        # Mock bulk_upsert to return list of jobs
        mock_jobs_dao.bulk_upsert = AsyncMock(return_value=mock_jobs)

        result = await job_manager.bulk_upsert_jobs(jobs_data)

        assert result["count"] == 2

        # Verify DAO was called
        mock_jobs_dao.bulk_upsert.assert_called_once()


@pytest.mark.asyncio
async def test_bulk_upsert_validation():
    """Rejects jobs missing required fields (company_id, title)"""
    # Missing company_id - validation happens before DAO call
    with pytest.raises(ValidationException, match="company_id"):
        await job_manager.bulk_upsert_jobs([
            {"title": "Job", "application_url": "https://test.com/jobs/1"}
        ])

    # Missing title
    with pytest.raises(ValidationException, match="title"):
        await job_manager.bulk_upsert_jobs([
            {"company_id": "test-company-id", "application_url": "https://test.com/jobs/1"}
        ])


@pytest.mark.asyncio
async def test_get_job():
    """Test getting job by ID"""
    mock_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Test Job",
        application_url="https://test.com/jobs/1",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_id = AsyncMock(return_value=mock_job)

        job = await job_manager.get_job("test-job-id")

        assert job["title"] == "Test Job"
        assert job["id"] == "test-job-id"

        # Verify DAO was called
        mock_jobs_dao.get_by_id.assert_called_once_with("test-job-id")


@pytest.mark.asyncio
async def test_deactivate_job():
    """Test deactivating a job"""
    # Mock active job
    mock_active_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Test Job",
        application_url="https://test.com/jobs/1",
        is_active=True,
        deactivated_at=None,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    # Mock deactivated job
    mock_deactivated_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Test Job",
        application_url="https://test.com/jobs/1",
        is_active=False,
        deactivated_at=datetime.now(),
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_id = AsyncMock(return_value=mock_active_job)
        mock_jobs_dao.deactivate = AsyncMock(return_value=mock_deactivated_job)

        deactivated = await job_manager.deactivate_job("test-job-id")

        assert deactivated["is_active"] is False
        assert deactivated["deactivated_at"] is not None

        # Verify DAO was called
        mock_jobs_dao.deactivate.assert_called_once_with("test-job-id")


# =============================================================================
# find_jobs_for_company Tests
# =============================================================================

def _make_mock_job(job_id: str, title: str, scraped_at: datetime = None) -> Job:
    """Helper to create mock Job objects"""
    return Job(
        id=job_id,
        company_id="test-company-id",
        title=title,
        application_url=f"https://test.com/jobs/{job_id}",
        scraped_at=scraped_at or datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )


def _make_mock_company(
    company_id: str = "test-company-id",
    name: str = "Test Company",
    domain: str = "test.com",
    job_board_urls: dict = None,
    scrape_started_at: datetime = None
) -> dict:
    """Helper to create mock company dict"""
    return {
        "id": company_id,
        "name": name,
        "domain": domain,
        "website": f"https://{domain}" if domain else None,
        "job_board_urls": job_board_urls or {},
        "scrape_started_at": scrape_started_at
    }


@pytest.mark.asyncio
async def test_find_jobs_for_company_fresh_cache_hit():
    """Test that fresh cached jobs are returned without scraping"""
    mock_jobs = [_make_mock_job("job-1", "Engineer")]
    mock_company = _make_mock_company(job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"})

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        mock_jobs_dao.search = AsyncMock(return_value=mock_jobs)

        result = await job_manager.find_jobs_for_company("test-company-id")

        assert result["source"] == "cache"
        assert result["count"] == 1
        assert "cached" in result["message"].lower()

        # Verify no scraping occurred
        mock_jobs_dao.search.assert_called_once()


@pytest.mark.asyncio
async def test_find_jobs_for_company_stale_cache_triggers_scrape():
    """Test that stale jobs (> 7 days) trigger re-scrape"""
    fresh_job = _make_mock_job("job-1", "Engineer", scraped_at=datetime.utcnow())
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"}
    )

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        # First call (with scraped_after filter) returns empty, second call returns fresh job
        mock_jobs_dao.search = AsyncMock(side_effect=[[], [fresh_job]])
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock(return_value=fresh_job)
        mock_companies_dao.update = AsyncMock()
        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [{"id": "123", "title": "Engineer", "absolute_url": "https://boards.greenhouse.io/test/jobs/123"}],
            "total_jobs": 1
        })

        result = await job_manager.find_jobs_for_company("test-company-id")

        assert result["source"] == "greenhouse"
        mock_greenhouse.fetch_all_jobs.assert_called_once()


@pytest.mark.asyncio
async def test_find_jobs_for_company_no_supported_ats():
    """Test that unsupported ATS returns appropriate message"""
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"careers_page": "https://test.com/careers"}  # No supported ATS
    )

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        mock_jobs_dao.search = AsyncMock(return_value=[])
        mock_companies_dao.update = AsyncMock()

        result = await job_manager.find_jobs_for_company("test-company-id")

        assert result["source"] == "none"
        assert result["count"] == 0
        assert "No supported job board found" in result["message"]


@pytest.mark.asyncio
async def test_find_jobs_for_company_discovers_job_board_urls():
    """Test that missing job board URLs are discovered"""
    mock_company_no_urls = _make_mock_company(domain="test.com", job_board_urls={})
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.core.helpers.domain_finder.find_domain') as mock_find_domain, \
         patch('melting.core.helpers.job_board_discovery.discover_job_boards') as mock_discover, \
         patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse:

        mock_cm.get_company = AsyncMock(return_value=mock_company_no_urls)
        mock_jobs_dao.search = AsyncMock(side_effect=[[], [mock_job]])
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock(return_value=mock_job)
        mock_companies_dao.update = AsyncMock()
        mock_find_domain.return_value = {"domain": "test.com", "source": "apollo"}
        mock_discover.return_value = {
            "urls": {"greenhouse_url": "https://boards.greenhouse.io/test", "lever_url": None, "ashby_url": None}
        }
        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [{"id": "123", "title": "Engineer", "absolute_url": "https://boards.greenhouse.io/test/jobs/123"}],
            "total_jobs": 1
        })

        result = await job_manager.find_jobs_for_company("test-company-id")

        mock_discover.assert_called_once()


@pytest.mark.asyncio
async def test_find_jobs_for_company_discovery_finds_nothing():
    """Raises ValidationException when job board discovery finds no supported platforms"""
    mock_company_no_urls = _make_mock_company(domain="test.com", job_board_urls={})

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.core.helpers.domain_finder.find_domain') as mock_find_domain, \
         patch('melting.core.helpers.job_board_discovery.discover_job_boards') as mock_discover:

        mock_cm.get_company = AsyncMock(return_value=mock_company_no_urls)
        mock_jobs_dao.search = AsyncMock(return_value=[])
        mock_companies_dao.update = AsyncMock()
        mock_find_domain.return_value = {"domain": "test.com", "source": "apollo"}
        # Discovery returns no supported job board URLs
        mock_discover.return_value = {
            "urls": {"greenhouse_url": None, "lever_url": None, "ashby_url": None}
        }

        with pytest.raises(ValidationException, match="Job board discovery found no supported platforms"):
            await job_manager.find_jobs_for_company("test-company-id")


@pytest.mark.asyncio
async def test_find_jobs_for_company_concurrent_scrape_waits():
    """Test that concurrent scrape request waits instead of duplicating"""
    recent_start = datetime.utcnow() - timedelta(seconds=30)  # Started 30s ago
    mock_company = _make_mock_company(
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"},
        scrape_started_at=recent_start
    )
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        # First call (fresh check) returns empty, second call (after wait) returns job
        mock_jobs_dao.search = AsyncMock(side_effect=[[], [mock_job]])

        result = await job_manager.find_jobs_for_company("test-company-id")

        assert result["source"] == "in_progress"
        mock_sleep.assert_called_once_with(10)


@pytest.mark.asyncio
async def test_find_jobs_for_company_clears_scrape_started_on_success():
    """Test that scrape_started_at is cleared after successful scrape"""
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"}
    )
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        mock_jobs_dao.search = AsyncMock(side_effect=[[], [mock_job]])
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock(return_value=mock_job)
        mock_companies_dao.update = AsyncMock()
        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [{"id": "123", "title": "Engineer", "absolute_url": "https://boards.greenhouse.io/test/jobs/123"}],
            "total_jobs": 1
        })

        await job_manager.find_jobs_for_company("test-company-id")

        # Verify scrape_started_at was set then cleared
        calls = mock_companies_dao.update.call_args_list
        assert len(calls) == 2
        # First call sets scrape_started_at
        assert "scrape_started_at" in calls[0][0][1]
        assert calls[0][0][1]["scrape_started_at"] is not None
        # Second call clears it
        assert calls[1][0][1]["scrape_started_at"] is None


@pytest.mark.asyncio
async def test_find_jobs_for_company_clears_scrape_started_on_error():
    """Test that scrape_started_at is cleared even when scrape fails"""
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"}
    )

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        mock_jobs_dao.search = AsyncMock(return_value=[])
        mock_companies_dao.update = AsyncMock()
        mock_greenhouse.fetch_all_jobs = AsyncMock(
            side_effect=Exception("Fetch failed")
        )

        with pytest.raises(SystemOperationException):
            await job_manager.find_jobs_for_company("test-company-id")

        # Verify scrape_started_at was cleared in finally block
        calls = mock_companies_dao.update.call_args_list
        assert len(calls) == 2
        assert calls[1][0][1]["scrape_started_at"] is None


@pytest.mark.asyncio
async def test_find_jobs_for_company_timeout():
    """Test that slow scrape returns timeout message"""
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"}
    )

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch.object(job_manager, '_scrape_and_persist_jobs', new_callable=AsyncMock) as mock_scrape:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        mock_jobs_dao.search = AsyncMock(return_value=[])
        mock_companies_dao.update = AsyncMock()

        # Simulate timeout at the scrape level (caught by asyncio.timeout in find_jobs_for_company)
        mock_scrape.side_effect = asyncio.TimeoutError()

        result = await job_manager.find_jobs_for_company("test-company-id")

        assert result["source"] == "greenhouse"
        assert "timed out" in result["message"].lower()


@pytest.mark.asyncio
async def test_find_jobs_for_company_role_filter():
    """Test that role_filter is passed through correctly"""
    mock_jobs = [_make_mock_job("job-1", "Backend Engineer")]
    mock_company = _make_mock_company(job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"})

    with patch('melting.core.companies.company_manager.company_manager') as mock_cm, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao:

        mock_cm.get_company = AsyncMock(return_value=mock_company)
        mock_jobs_dao.search = AsyncMock(return_value=mock_jobs)

        await job_manager.find_jobs_for_company(
            "test-company-id",
            role_filter="Backend"
        )

        # Verify role_filter was passed to search
        call_kwargs = mock_jobs_dao.search.call_args[1]
        assert call_kwargs["title"] == "Backend"


@pytest.mark.asyncio
async def test_find_jobs_for_company_invalid_company():
    """Test that invalid company raises ResourceNotFoundException"""
    with patch('melting.core.companies.company_manager.company_manager') as mock_cm:
        mock_cm.get_company = AsyncMock(
            side_effect=ResourceNotFoundException("Company not found")
        )

        with pytest.raises(ResourceNotFoundException):
            await job_manager.find_jobs_for_company("invalid-id")


# =============================================================================
# _scrape_and_persist_jobs Tests
# =============================================================================

@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_greenhouse():
    """Test scraping from Greenhouse"""
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao:

        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "123", "title": "Engineer", "absolute_url": "https://boards.greenhouse.io/test/jobs/123", "location": "Remote"}
            ],
            "total_jobs": 1
        })
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock(return_value=mock_job)

        result = await job_manager._scrape_and_persist_jobs(
            "test-company-id",
            "greenhouse",
            "https://boards.greenhouse.io/test"
        )

        assert result["total_jobs_found"] == 1
        assert result["new_jobs"] == 1
        mock_greenhouse.fetch_all_jobs.assert_called_once_with("https://boards.greenhouse.io/test")


@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_lever():
    """Test scraping from Lever"""
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.connectors.lever_client.lever_client') as mock_lever, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao:

        mock_lever.fetch_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "123", "title": "Engineer", "absolute_url": "https://jobs.lever.co/test/123", "location": "Remote"}
            ],
            "total_jobs": 1
        })
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock(return_value=mock_job)

        result = await job_manager._scrape_and_persist_jobs(
            "test-company-id",
            "lever",
            "https://jobs.lever.co/test"
        )

        assert result["total_jobs_found"] == 1
        assert result["new_jobs"] == 1


@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_ashby():
    """Test scraping from Ashby"""
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.connectors.ashby_client.ashby_client') as mock_ashby, \
         patch('melting.core.dao.jobs_dao') as mock_jobs_dao:

        mock_ashby.fetch_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "123", "title": "Engineer", "locationName": "Remote"}
            ],
            "total_jobs": 1,
            "company_slug": "test-company"
        })
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock(return_value=mock_job)

        result = await job_manager._scrape_and_persist_jobs(
            "test-company-id",
            "ashby",
            "https://jobs.ashbyhq.com/test-company"
        )

        assert result["total_jobs_found"] == 1
        assert result["new_jobs"] == 1


@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_unsupported_platform():
    """Test that unsupported platform raises ValidationException"""
    with pytest.raises(ValidationException, match="Unsupported platform"):
        await job_manager._scrape_and_persist_jobs(
            "test-company-id",
            "unknown_platform",
            "https://example.com/jobs"
        )


# =============================================================================
# _process_scraped_job Tests
# =============================================================================

@pytest.mark.asyncio
async def test_process_scraped_job_new():
    """Test processing a new job"""
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock(return_value=mock_job)

        result = await job_manager._process_scraped_job(
            "test-company-id",
            {"id": "123", "title": "Engineer", "absolute_url": "https://test.com/jobs/123"},
            "greenhouse"
        )

        assert result == "new"
        mock_jobs_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_process_scraped_job_unchanged():
    """Test processing an existing unchanged job"""
    existing_job = MagicMock()
    existing_job.id = "job-1"
    existing_job.title = "Engineer"
    existing_job.location = "Remote"
    existing_job.description = "Test"
    existing_job.application_url = "https://test.com/jobs/123"

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=existing_job)
        mock_jobs_dao.update = AsyncMock()

        result = await job_manager._process_scraped_job(
            "test-company-id",
            {"id": "123", "title": "Engineer", "absolute_url": "https://test.com/jobs/123", "location": "Remote", "content": "Test"},
            "greenhouse"
        )

        assert result == "unchanged"
        # Update should be called with just scraped_at
        mock_jobs_dao.update.assert_called_once()


@pytest.mark.asyncio
async def test_process_scraped_job_updated():
    """Test processing an existing job that needs update"""
    existing_job = MagicMock()
    existing_job.id = "job-1"
    existing_job.title = "Old Title"  # Different from new
    existing_job.location = "Remote"
    existing_job.description = "Test"
    existing_job.application_url = "https://test.com/jobs/123"

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=existing_job)
        mock_jobs_dao.update = AsyncMock()

        result = await job_manager._process_scraped_job(
            "test-company-id",
            {"id": "123", "title": "New Title", "absolute_url": "https://test.com/jobs/123", "location": "Remote"},
            "greenhouse"
        )

        assert result == "updated"


@pytest.mark.asyncio
async def test_process_scraped_job_missing_title():
    """Test that missing title raises ValidationException"""
    with pytest.raises(ValidationException, match="title"):
        await job_manager._process_scraped_job(
            "test-company-id",
            {"id": "123", "absolute_url": "https://test.com/jobs/123"},
            "greenhouse"
        )


# =============================================================================
# _map_job_fields Tests
# =============================================================================

def test_map_job_fields_greenhouse():
    """Test field mapping for Greenhouse jobs"""
    raw_job = {
        "id": "123",
        "title": "Engineer",
        "location": "Remote",
        "absolute_url": "https://boards.greenhouse.io/test/jobs/123",
        "content": "Job description here",
        "published_at": "2024-01-15T10:00:00Z"
    }

    result = job_manager._map_job_fields("company-id", raw_job, "greenhouse")

    assert result["title"] == "Engineer"
    assert result["location"] == "Remote"
    assert result["application_url"] == "https://boards.greenhouse.io/test/jobs/123"
    assert result["description"] == "Job description here"
    assert result["external_id"] == "123"
    assert result["scraper_source"] == "greenhouse"


def test_map_job_fields_lever():
    """Test field mapping for Lever jobs"""
    raw_job = {
        "id": "456",
        "title": "Designer",
        "location": "NYC",
        "absolute_url": "https://jobs.lever.co/test/456",
        "content": "Design role",
        "employment_type": "Full-time",
        "workplace_type": "Remote"
    }

    result = job_manager._map_job_fields("company-id", raw_job, "lever")

    assert result["title"] == "Designer"
    assert result["location"] == "NYC"
    assert result["employment_type"] == "Full-time"
    assert result["scraper_metadata"]["workplace_type"] == "Remote"


def test_map_job_fields_ashby():
    """Test field mapping for Ashby jobs"""
    raw_job = {
        "id": "789",
        "title": "PM",
        "locationName": "SF",
        "publishedDate": "2024-01-15",
        "employmentType": "Full-time",
        "company_slug": "acme"
    }

    result = job_manager._map_job_fields("company-id", raw_job, "ashby")

    assert result["title"] == "PM"
    assert result["location"] == "SF"
    assert result["application_url"] == "https://jobs.ashbyhq.com/acme/789"
    assert result["employment_type"] == "Full-time"


def test_map_job_fields_in_house():
    """Test field mapping for in-house scraped jobs"""
    raw_job = {
        "title": "SRE",
        "location": "Remote",
        "job_url": "https://company.com/jobs/sre",
        "description": "Site reliability role",
        "posting_date": "2024-01-15"
    }

    result = job_manager._map_job_fields("company-id", raw_job, "in_house")

    assert result["title"] == "SRE"
    assert result["location"] == "Remote"
    assert result["application_url"] == "https://company.com/jobs/sre"
    assert result["external_id"] == "https://company.com/jobs/sre"  # Uses URL as ID


def test_map_job_fields_unsupported_platform():
    """Test that unsupported platform raises ValidationException"""
    with pytest.raises(ValidationException, match="Unsupported"):
        job_manager._map_job_fields("company-id", {"title": "Test"}, "unknown")


# =============================================================================
# _find_career_page Tests
# =============================================================================

@pytest.mark.asyncio
async def test_find_career_page_found():
    """Test finding a career page"""
    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock()
        mock_client_class.return_value = mock_client

        # First URL returns 404, second returns 200
        mock_response_404 = MagicMock()
        mock_response_404.status_code = 404
        mock_response_200 = MagicMock()
        mock_response_200.status_code = 200

        mock_client.get = AsyncMock(side_effect=[mock_response_404, mock_response_200])

        result = await job_manager._find_career_page("example.com")

        assert result == "https://example.com/jobs"


@pytest.mark.asyncio
async def test_find_career_page_not_found():
    """Test when no career page is found"""
    with patch('httpx.AsyncClient') as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock()
        mock_client_class.return_value = mock_client

        # All URLs return 404
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_client.get = AsyncMock(return_value=mock_response)

        result = await job_manager._find_career_page("example.com")

        assert result is None


# =============================================================================
# scrape_in_house_jobs Tests
# =============================================================================

@pytest.mark.asyncio
async def test_scrape_in_house_jobs_company_not_found():
    """Test that missing company raises ValidationException"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not found"):
            await job_manager.scrape_in_house_jobs("invalid-id")


@pytest.mark.asyncio
async def test_scrape_in_house_jobs_no_domain():
    """Test that company without domain raises ValidationException"""
    mock_company = MagicMock()
    mock_company.name = "Test Company"
    mock_company.domain = None

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="does not have a domain"):
            await job_manager.scrape_in_house_jobs("test-company-id")


@pytest.mark.asyncio
async def test_scrape_in_house_jobs_no_career_page():
    """Test that missing career page raises ValidationException"""
    mock_company = MagicMock()
    mock_company.name = "Test Company"
    mock_company.domain = "test.com"

    with patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch.object(job_manager, '_find_career_page', new_callable=AsyncMock) as mock_find:

        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
        mock_find.return_value = None

        with pytest.raises(ValidationException, match="Could not find career page"):
            await job_manager.scrape_in_house_jobs("test-company-id")
