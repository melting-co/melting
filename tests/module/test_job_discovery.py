"""Module tests for JobDiscovery"""
import asyncio

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from melting.core.discovery.job_discovery import job_discovery, FRESHNESS_DAYS
from melting.core.dao.models import Job
from melting.core.exceptions import ValidationException, SystemOperationException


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

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo:

        mock_repo.get = AsyncMock(return_value=mock_company)
        mock_job_repo.search = AsyncMock(return_value={"jobs": [j.model_dump() for j in mock_jobs], "count": 1})

        result = await job_discovery.find_jobs_for_company("test-company-id")

        assert result["source"] == "cache"
        assert result["count"] == 1
        assert "cached" in result["message"].lower()


@pytest.mark.asyncio
async def test_find_jobs_for_company_stale_cache_triggers_scrape():
    """Test that stale jobs (> 7 days) trigger re-scrape"""
    fresh_job = _make_mock_job("job-1", "Engineer", scraped_at=datetime.utcnow())
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"}
    )

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse:

        mock_repo.get = AsyncMock(return_value=mock_company)
        # First call returns empty (stale), second call returns fresh job
        mock_job_repo.search = AsyncMock(side_effect=[
            {"jobs": [], "count": 0},
            {"jobs": [fresh_job.model_dump()], "count": 1}
        ])
        mock_companies_dao.update = AsyncMock()
        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [{"id": "123", "title": "Engineer", "absolute_url": "https://boards.greenhouse.io/test/jobs/123"}],
            "total_jobs": 1
        })

        # Mock the _process_scraped_job to return 'new'
        with patch.object(job_discovery, '_process_scraped_job', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = 'new'
            result = await job_discovery.find_jobs_for_company("test-company-id")

        assert result["source"] == "greenhouse"
        mock_greenhouse.fetch_all_jobs.assert_called_once()


@pytest.mark.asyncio
async def test_find_jobs_for_company_no_supported_ats():
    """Test that unsupported ATS queues company for career page scraping"""
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"careers_page": "https://test.com/careers"}  # No supported ATS
    )

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao:

        mock_repo.get = AsyncMock(return_value=mock_company)
        mock_job_repo.search = AsyncMock(return_value={"jobs": [], "count": 0})
        mock_companies_dao.update = AsyncMock()

        result = await job_discovery.find_jobs_for_company("test-company-id")

        assert result["source"] == "queued_for_career_scrape"
        assert result["count"] == 0
        assert "queued for career page scraping" in result["message"]
        # Verify company was marked for career scraping
        mock_companies_dao.update.assert_any_call("test-company-id", {"job_scrape_status": "pending"})


@pytest.mark.asyncio
async def test_find_jobs_for_company_discovers_job_board_urls():
    """Test that missing job board URLs are discovered via pattern matching"""
    mock_company_no_urls = _make_mock_company(domain="test.com", job_board_urls={})
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.core.discovery.job_board_discovery.discover_job_boards') as mock_discover, \
         patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse:

        mock_repo.get = AsyncMock(return_value=mock_company_no_urls)
        mock_job_repo.search = AsyncMock(side_effect=[
            {"jobs": [], "count": 0},
            {"jobs": [mock_job.model_dump()], "count": 1}
        ])
        mock_companies_dao.update = AsyncMock()
        mock_discover.return_value = {
            "urls": {"greenhouse_url": "https://boards.greenhouse.io/test", "lever_url": None, "ashby_url": None}
        }
        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [{"id": "123", "title": "Engineer", "absolute_url": "https://boards.greenhouse.io/test/jobs/123"}],
            "total_jobs": 1
        })

        with patch.object(job_discovery, '_process_scraped_job', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = 'new'
            result = await job_discovery.find_jobs_for_company("test-company-id")

        mock_discover.assert_called_once()


@pytest.mark.asyncio
async def test_find_jobs_for_company_discovery_finds_nothing():
    """When job board discovery finds no platforms, queues for career page scraping"""
    mock_company_no_urls = _make_mock_company(domain="test.com", job_board_urls={})

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.core.discovery.job_board_discovery.discover_job_boards') as mock_discover:

        mock_repo.get = AsyncMock(return_value=mock_company_no_urls)
        mock_job_repo.search = AsyncMock(return_value={"jobs": [], "count": 0})
        mock_companies_dao.update = AsyncMock()
        mock_discover.return_value = {
            "urls": {"greenhouse_url": None, "lever_url": None, "ashby_url": None}
        }

        result = await job_discovery.find_jobs_for_company("test-company-id")

        assert result["source"] == "queued_for_career_scrape"
        assert result["count"] == 0
        assert "queued for career page scraping" in result["message"]
        # Verify company was marked for career scraping
        mock_companies_dao.update.assert_any_call("test-company-id", {"job_scrape_status": "pending"})


@pytest.mark.asyncio
async def test_find_jobs_for_company_concurrent_scrape_waits():
    """Test that concurrent scrape request waits instead of duplicating"""
    recent_start = datetime.utcnow() - timedelta(seconds=30)  # Started 30s ago
    mock_company = _make_mock_company(
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"},
        scrape_started_at=recent_start
    )
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:

        mock_repo.get = AsyncMock(return_value=mock_company)
        # First call (fresh check) returns empty, second call (after wait) returns job
        mock_job_repo.search = AsyncMock(return_value={"jobs": [], "count": 0})

        result = await job_discovery.find_jobs_for_company("test-company-id")

        assert result["source"] == "in_progress"
        mock_sleep.assert_called_once_with(10)


# =============================================================================
# _scrape_and_persist_jobs Tests
# =============================================================================

@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_greenhouse():
    """Test scraping from Greenhouse"""
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse, \
         patch.object(job_discovery, '_process_scraped_job', new_callable=AsyncMock) as mock_process:

        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "123", "title": "Engineer", "absolute_url": "https://boards.greenhouse.io/test/jobs/123", "location": "Remote"}
            ],
            "total_jobs": 1
        })
        mock_process.return_value = 'new'

        result = await job_discovery._scrape_and_persist_jobs(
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
    with patch('melting.connectors.lever_client.lever_client') as mock_lever, \
         patch.object(job_discovery, '_process_scraped_job', new_callable=AsyncMock) as mock_process:

        mock_lever.fetch_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "123", "title": "Engineer", "absolute_url": "https://jobs.lever.co/test/123", "location": "Remote"}
            ],
            "total_jobs": 1
        })
        mock_process.return_value = 'new'

        result = await job_discovery._scrape_and_persist_jobs(
            "test-company-id",
            "lever",
            "https://jobs.lever.co/test"
        )

        assert result["total_jobs_found"] == 1
        assert result["new_jobs"] == 1


@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_ashby():
    """Test scraping from Ashby"""
    with patch('melting.connectors.ashby_client.ashby_client') as mock_ashby, \
         patch.object(job_discovery, '_process_scraped_job', new_callable=AsyncMock) as mock_process:

        mock_ashby.fetch_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "123", "title": "Engineer", "locationName": "Remote"}
            ],
            "total_jobs": 1,
            "company_slug": "test-company"
        })
        mock_process.return_value = 'new'

        result = await job_discovery._scrape_and_persist_jobs(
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
        await job_discovery._scrape_and_persist_jobs(
            "test-company-id",
            "unknown_platform",
            "https://example.com/jobs"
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

    result = job_discovery._map_job_fields("company-id", raw_job, "greenhouse")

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

    result = job_discovery._map_job_fields("company-id", raw_job, "lever")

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

    result = job_discovery._map_job_fields("company-id", raw_job, "ashby")

    assert result["title"] == "PM"
    assert result["location"] == "SF"
    assert result["application_url"] == "https://jobs.ashbyhq.com/acme/789"
    assert result["employment_type"] == "Full-time"


def test_map_job_fields_unsupported_platform():
    """Test that unsupported platform raises ValidationException"""
    with pytest.raises(ValidationException, match="Unsupported"):
        job_discovery._map_job_fields("company-id", {"title": "Test"}, "unknown")


# =============================================================================
# _process_scraped_job Tests
# =============================================================================

@pytest.mark.asyncio
async def test_process_scraped_job_creates_new_job():
    """Test that new jobs are created when no existing job found"""
    raw_job = {
        "id": "123",
        "title": "Engineer",
        "absolute_url": "https://boards.greenhouse.io/test/jobs/123",
        "location": "Remote"
    }

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=None)
        mock_jobs_dao.create = AsyncMock()

        result = await job_discovery._process_scraped_job("company-id", raw_job, "greenhouse")

        assert result == 'new'
        mock_jobs_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_process_scraped_job_updates_existing_job():
    """Test that existing jobs are updated when fields change"""
    raw_job = {
        "id": "123",
        "title": "Senior Engineer",  # Changed title
        "absolute_url": "https://boards.greenhouse.io/test/jobs/123",
        "location": "Remote"
    }

    existing_job = _make_mock_job("existing-id", "Engineer")
    existing_job.application_url = "https://boards.greenhouse.io/test/jobs/123"

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=existing_job)
        mock_jobs_dao.update = AsyncMock()

        result = await job_discovery._process_scraped_job("company-id", raw_job, "greenhouse")

        assert result == 'updated'
        mock_jobs_dao.update.assert_called_once()


@pytest.mark.asyncio
async def test_process_scraped_job_unchanged_updates_scraped_at():
    """Test that unchanged jobs only update scraped_at timestamp"""
    raw_job = {
        "id": "123",
        "title": "Engineer",
        "absolute_url": "https://boards.greenhouse.io/test/jobs/123",
        "location": "Remote",
        "content": "Job description"  # Greenhouse maps content -> description
    }

    existing_job = _make_mock_job("existing-id", "Engineer")
    existing_job.location = "Remote"
    existing_job.description = "Job description"  # Must match mapped value
    existing_job.application_url = "https://boards.greenhouse.io/test/jobs/123"

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_external_id = AsyncMock(return_value=existing_job)
        mock_jobs_dao.update = AsyncMock()

        result = await job_discovery._process_scraped_job("company-id", raw_job, "greenhouse")

        assert result == 'unchanged'
        # Should only update scraped_at
        mock_jobs_dao.update.assert_called_once()
        call_args = mock_jobs_dao.update.call_args
        assert 'scraped_at' in call_args[0][1]


@pytest.mark.asyncio
async def test_process_scraped_job_validates_company_id():
    """Test that empty company_id raises ValidationException"""
    raw_job = {"id": "123", "title": "Engineer"}

    with pytest.raises(ValidationException, match="company_id is required"):
        await job_discovery._process_scraped_job("", raw_job, "greenhouse")


@pytest.mark.asyncio
async def test_process_scraped_job_validates_title():
    """Test that missing title raises ValidationException"""
    raw_job = {"id": "123"}

    with pytest.raises(ValidationException, match="missing required field 'title'"):
        await job_discovery._process_scraped_job("company-id", raw_job, "greenhouse")


@pytest.mark.asyncio
async def test_process_scraped_job_validates_empty_title():
    """Test that empty title raises ValidationException"""
    raw_job = {"id": "123", "title": "   "}

    with pytest.raises(ValidationException, match="must be a non-empty string"):
        await job_discovery._process_scraped_job("company-id", raw_job, "greenhouse")


# =============================================================================
# _job_needs_update Tests
# =============================================================================

def test_job_needs_update_returns_true_when_title_changes():
    """Test that changed title triggers update"""
    existing = _make_mock_job("job-1", "Engineer")
    new = {"title": "Senior Engineer", "location": None, "description": None}

    assert job_discovery._job_needs_update(existing, new) is True


def test_job_needs_update_returns_true_when_location_changes():
    """Test that changed location triggers update"""
    existing = _make_mock_job("job-1", "Engineer")
    existing.location = "NYC"
    new = {"title": "Engineer", "location": "Remote", "description": None}

    assert job_discovery._job_needs_update(existing, new) is True


def test_job_needs_update_returns_false_when_no_changes():
    """Test that identical fields don't trigger update"""
    existing = _make_mock_job("job-1", "Engineer")
    existing.location = "Remote"
    existing.description = "A job"
    new = {"title": "Engineer", "location": "Remote", "description": "A job"}

    assert job_discovery._job_needs_update(existing, new) is False


# =============================================================================
# _is_valid_extracted_job Tests
# =============================================================================

def test_is_valid_extracted_job_valid():
    """Test that valid job passes validation"""
    from unittest.mock import MagicMock

    job = MagicMock()
    job.title = "Engineer"
    job.application_url = "https://example.com/jobs/123"

    assert job_discovery._is_valid_extracted_job(job) is True


def test_is_valid_extracted_job_empty_title():
    """Test that empty title fails validation"""
    from unittest.mock import MagicMock

    job = MagicMock()
    job.title = "   "
    job.application_url = "https://example.com/jobs/123"

    assert job_discovery._is_valid_extracted_job(job) is False


def test_is_valid_extracted_job_none_title():
    """Test that None title fails validation"""
    from unittest.mock import MagicMock

    job = MagicMock()
    job.title = None
    job.application_url = "https://example.com/jobs/123"

    assert job_discovery._is_valid_extracted_job(job) is False


def test_is_valid_extracted_job_missing_url():
    """Test that missing URL fails validation"""
    from unittest.mock import MagicMock

    job = MagicMock()
    job.title = "Engineer"
    job.application_url = None

    assert job_discovery._is_valid_extracted_job(job) is False


def test_is_valid_extracted_job_invalid_url_scheme():
    """Test that non-http URL fails validation"""
    from unittest.mock import MagicMock

    job = MagicMock()
    job.title = "Engineer"
    job.application_url = "javascript:alert(1)"

    assert job_discovery._is_valid_extracted_job(job) is False


def test_is_valid_extracted_job_invalid_url_no_host():
    """Test that URL without host fails validation"""
    from unittest.mock import MagicMock

    job = MagicMock()
    job.title = "Engineer"
    job.application_url = "https://"

    assert job_discovery._is_valid_extracted_job(job) is False


# =============================================================================
# _add_url_hashes Tests
# =============================================================================

def test_add_url_hashes_adds_unique_fragments():
    """Test that unique hash fragments are added to URLs"""
    jobs_data = [
        {"title": "Engineer", "location": "NYC", "application_url": "https://example.com/careers"},
        {"title": "Designer", "location": "NYC", "application_url": "https://example.com/careers"},
    ]

    result = job_discovery._add_url_hashes(jobs_data)

    # Both URLs should have different hash fragments
    assert "#" in result[0]["application_url"]
    assert "#" in result[1]["application_url"]
    assert result[0]["application_url"] != result[1]["application_url"]


def test_add_url_hashes_deterministic():
    """Test that same input produces same hash"""
    jobs_data = [
        {"title": "Engineer", "location": "NYC", "application_url": "https://example.com/careers"},
    ]

    result1 = job_discovery._add_url_hashes(jobs_data.copy())

    jobs_data2 = [
        {"title": "Engineer", "location": "NYC", "application_url": "https://example.com/careers"},
    ]
    result2 = job_discovery._add_url_hashes(jobs_data2)

    assert result1[0]["application_url"] == result2[0]["application_url"]


# =============================================================================
# scrape_single_company Tests
# =============================================================================

@pytest.mark.asyncio
async def test_scrape_single_company_success():
    """Test successful single company scrape"""
    from unittest.mock import MagicMock

    mock_company = MagicMock()
    mock_company.name = "Test Company"
    mock_company.domain = "test.com"
    mock_company.career_page_url = "https://test.com/careers"

    mock_result = MagicMock()
    mock_result.career_page_url = "https://test.com/careers"
    mock_result.jobs = []

    with patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.scrapers.career_page.career_page_scraper') as mock_scraper:

        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
        mock_companies_dao.update = AsyncMock()
        mock_scraper.scrape_company = AsyncMock(return_value=mock_result)

        with patch.object(job_discovery, '_process_career_scrape_result', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = {"jobs_found": 5}
            result = await job_discovery.scrape_single_company("test-company-id")

        assert result["company_id"] == "test-company-id"
        assert result["company_name"] == "Test Company"
        assert result["jobs_found"] == 5


@pytest.mark.asyncio
async def test_scrape_single_company_not_found():
    """Test scrape_single_company raises when company not found"""
    from melting.core.exceptions import ResourceNotFoundException

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Company not found"):
            await job_discovery.scrape_single_company("nonexistent-id")


@pytest.mark.asyncio
async def test_scrape_single_company_failure_marks_failed():
    """Test that scrape failure marks company as failed"""
    from unittest.mock import MagicMock

    mock_company = MagicMock()
    mock_company.name = "Test Company"
    mock_company.domain = "test.com"
    mock_company.career_page_url = "https://test.com/careers"

    with patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.scrapers.career_page.career_page_scraper') as mock_scraper:

        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
        mock_companies_dao.update = AsyncMock()
        mock_scraper.scrape_company = AsyncMock(side_effect=Exception("Scrape failed"))

        with pytest.raises(SystemOperationException):
            await job_discovery.scrape_single_company("test-company-id")

        # Verify company was marked as failed
        update_calls = mock_companies_dao.update.call_args_list
        assert any(
            call[0][1].get('job_scrape_status') == 'failed'
            for call in update_calls
        )


# =============================================================================
# Scrape Timeout Tests
# =============================================================================

@pytest.mark.asyncio
async def test_find_jobs_for_company_handles_timeout():
    """Test that scrape timeout queues company for career page scraping"""
    mock_company = _make_mock_company(
        domain="test.com",
        job_board_urls={"greenhouse": "https://boards.greenhouse.io/test"}
    )

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch.object(job_discovery, '_scrape_and_persist_jobs', new_callable=AsyncMock) as mock_scrape:

        mock_repo.get = AsyncMock(return_value=mock_company)
        mock_job_repo.search = AsyncMock(side_effect=[
            {"jobs": [], "count": 0},
            {"jobs": [], "count": 0}
        ])
        mock_companies_dao.update = AsyncMock()

        # Simulate timeout by raising TimeoutError (caught by asyncio.timeout context)
        mock_scrape.side_effect = TimeoutError()

        result = await job_discovery.find_jobs_for_company("test-company-id")

        # Timeout now queues for career page scraping instead of returning partial result
        assert result["source"] == "queued_for_career_scrape"
        assert "queued for career page scraping" in result["message"].lower()
        # Verify company was queued
        mock_companies_dao.update.assert_any_call(
            "test-company-id",
            {"job_scrape_status": "pending"}
        )


# =============================================================================
# _scrape_and_persist_jobs Edge Cases
# =============================================================================

@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_skips_invalid_jobs():
    """Test that invalid jobs are skipped with errors logged"""
    with patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse, \
         patch.object(job_discovery, '_process_scraped_job', new_callable=AsyncMock) as mock_process:

        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "1", "title": "Valid Job", "absolute_url": "https://test.com/1"},
                {"id": "2", "title": "", "absolute_url": "https://test.com/2"},  # Invalid
                {"id": "3", "title": "Another Valid", "absolute_url": "https://test.com/3"},
            ],
            "total_jobs": 3
        })

        # First and third succeed, second raises ValidationException
        mock_process.side_effect = [
            'new',
            ValidationException("Invalid job"),
            'new'
        ]

        result = await job_discovery._scrape_and_persist_jobs(
            "test-company-id",
            "greenhouse",
            "https://boards.greenhouse.io/test"
        )

        assert result["total_jobs_found"] == 3
        assert result["new_jobs"] == 2
        assert len(result["errors"]) == 1


@pytest.mark.asyncio
async def test_scrape_and_persist_jobs_counts_updated_unchanged():
    """Test that updated and unchanged counts are tracked"""
    with patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse, \
         patch.object(job_discovery, '_process_scraped_job', new_callable=AsyncMock) as mock_process:

        mock_greenhouse.fetch_all_jobs = AsyncMock(return_value={
            "jobs": [
                {"id": "1", "title": "Job 1", "absolute_url": "https://test.com/1"},
                {"id": "2", "title": "Job 2", "absolute_url": "https://test.com/2"},
                {"id": "3", "title": "Job 3", "absolute_url": "https://test.com/3"},
            ],
            "total_jobs": 3
        })

        mock_process.side_effect = ['new', 'updated', 'unchanged']

        result = await job_discovery._scrape_and_persist_jobs(
            "test-company-id",
            "greenhouse",
            "https://boards.greenhouse.io/test"
        )

        assert result["new_jobs"] == 1
        assert result["updated_jobs"] == 1
        assert result["unchanged_jobs"] == 1
