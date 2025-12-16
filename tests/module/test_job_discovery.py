"""Module tests for JobDiscovery"""
import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.discovery.job_discovery import job_discovery, FRESHNESS_DAYS
from melting.core.dao.models import Job
from melting.core.exceptions import ResourceNotFoundException, ValidationException, SystemOperationException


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
    """Test that unsupported ATS returns appropriate message"""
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

        assert result["source"] == "none"
        assert result["count"] == 0
        assert "No supported job board found" in result["message"]


@pytest.mark.asyncio
async def test_find_jobs_for_company_discovers_job_board_urls():
    """Test that missing job board URLs are discovered"""
    mock_company_no_urls = _make_mock_company(domain="test.com", job_board_urls={})
    mock_job = _make_mock_job("job-1", "Engineer")

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.core.discovery.domain_finder.find_domain') as mock_find_domain, \
         patch('melting.core.discovery.job_board_discovery.discover_job_boards') as mock_discover, \
         patch('melting.connectors.greenhouse_client.greenhouse_client') as mock_greenhouse:

        mock_repo.get = AsyncMock(return_value=mock_company_no_urls)
        mock_job_repo.search = AsyncMock(side_effect=[
            {"jobs": [], "count": 0},
            {"jobs": [mock_job.model_dump()], "count": 1}
        ])
        mock_companies_dao.update = AsyncMock()
        mock_find_domain.return_value = {"domain": "test.com", "source": "apollo"}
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
    """Raises ValidationException when job board discovery finds no supported platforms"""
    mock_company_no_urls = _make_mock_company(domain="test.com", job_board_urls={})

    with patch('melting.core.repositories.company_repository') as mock_repo, \
         patch('melting.core.repositories.job_repository') as mock_job_repo, \
         patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch('melting.core.discovery.domain_finder.find_domain') as mock_find_domain, \
         patch('melting.core.discovery.job_board_discovery.discover_job_boards') as mock_discover:

        mock_repo.get = AsyncMock(return_value=mock_company_no_urls)
        mock_job_repo.search = AsyncMock(return_value={"jobs": [], "count": 0})
        mock_companies_dao.update = AsyncMock()
        mock_find_domain.return_value = {"domain": "test.com", "source": "apollo"}
        mock_discover.return_value = {
            "urls": {"greenhouse_url": None, "lever_url": None, "ashby_url": None}
        }

        with pytest.raises(ValidationException, match="Job board discovery found no supported platforms"):
            await job_discovery.find_jobs_for_company("test-company-id")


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


def test_map_job_fields_in_house():
    """Test field mapping for in-house scraped jobs"""
    raw_job = {
        "title": "SRE",
        "location": "Remote",
        "job_url": "https://company.com/jobs/sre",
        "description": "Site reliability role",
        "posting_date": "2024-01-15"
    }

    result = job_discovery._map_job_fields("company-id", raw_job, "in_house")

    assert result["title"] == "SRE"
    assert result["location"] == "Remote"
    assert result["application_url"] == "https://company.com/jobs/sre"
    assert result["external_id"] == "https://company.com/jobs/sre"


def test_map_job_fields_unsupported_platform():
    """Test that unsupported platform raises ValidationException"""
    with pytest.raises(ValidationException, match="Unsupported"):
        job_discovery._map_job_fields("company-id", {"title": "Test"}, "unknown")


# =============================================================================
# scrape_in_house_jobs Tests
# =============================================================================

@pytest.mark.asyncio
async def test_scrape_in_house_jobs_company_not_found():
    """Test that missing company raises ValidationException"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not found"):
            await job_discovery.scrape_in_house_jobs("invalid-id")


@pytest.mark.asyncio
async def test_scrape_in_house_jobs_no_domain():
    """Test that company without domain raises ValidationException"""
    mock_company = MagicMock()
    mock_company.name = "Test Company"
    mock_company.domain = None

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="does not have a domain"):
            await job_discovery.scrape_in_house_jobs("test-company-id")


@pytest.mark.asyncio
async def test_scrape_in_house_jobs_no_career_page():
    """Test that missing career page raises ValidationException"""
    mock_company = MagicMock()
    mock_company.name = "Test Company"
    mock_company.domain = "test.com"

    with patch('melting.core.dao.companies_dao') as mock_companies_dao, \
         patch.object(job_discovery, '_find_career_page', new_callable=AsyncMock) as mock_find:

        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
        mock_find.return_value = None

        with pytest.raises(ValidationException, match="Could not find career page"):
            await job_discovery.scrape_in_house_jobs("test-company-id")
