"""
E2E tests for company scraping workflows.

Tests complete workflows with real HTTP calls, database, and scraping.
Uses VCR.py to record/replay external HTTP calls for speed.
"""
import os
import pytest
import vcr
from .test_helpers import unique_name

# Configure VCR for test recordings
# Use environment variable to control record mode (set by test runner)
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode=os.getenv('VCR_RECORD_MODE', 'once'),  # Default: record once, then replay
    match_on=['uri', 'method'],
    filter_headers=['authorization'],  # Don't record auth tokens
    decode_compressed_response=True,
)


@my_vcr.use_cassette('test_create_company_with_auto_discovery.yaml')
async def test_create_company_with_auto_discovery(authenticated_client):
    """
    Test company creation (job board discovery moved to find_jobs in Phase 3).

    NOTE: This test will need to be updated in Phase 3 when job board discovery
    is implemented in the find_jobs() method instead of during company creation.
    """

    response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("Anthropic")
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Company created successfully
    assert "name" in data["data"]
    assert data["data"]["id"] is not None


@pytest.mark.skip(reason="Cassette needs re-recording after cleanup - requires real Greenhouse API access")
@my_vcr.use_cassette('test_greenhouse_scraping_workflow.yaml')
async def test_greenhouse_scraping_workflow(authenticated_client):
    """
    Test complete scraping workflow: create → scrape → verify.

    NOTE: This test will be updated in Phase 3 when job board discovery
    is implemented. For now, we manually set the Greenhouse URL.

    TODO: Re-record cassette with --rerecord flag when ready to test with real API
    """

    # 1. Create company
    create_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("Anthropic")
        }
    )

    assert create_response.status_code == 200
    company = create_response.json()["data"]

    # 2. Set Greenhouse URL if not already set (old cassettes may have it from auto-discovery)
    if not company.get("job_board_urls") or "greenhouse" not in company.get("job_board_urls", {}):
        await authenticated_client.put(
            f"/api/companies/{company['id']}/job-board-urls",
            json={
                "job_board_urls": {
                    "greenhouse": "https://job-boards.greenhouse.io/anthropic"
                }
            }
        )

    # 3. Scrape jobs
    scrape_response = await authenticated_client.post(
        f"/api/companies/{company['id']}/scrape/greenhouse"
    )

    assert scrape_response.status_code == 200
    scrape_data = scrape_response.json()

    # Validate response structure
    assert scrape_data["status"] == "success"
    assert "data" in scrape_data

    data = scrape_data["data"]
    assert "total_jobs_found" in data
    assert "new_jobs" in data
    assert "updated_jobs" in data
    assert "unchanged_jobs" in data
    assert "errors" in data

    # Validate data types
    assert isinstance(data["total_jobs_found"], int)
    assert isinstance(data["new_jobs"], int)
    assert isinstance(data["errors"], list)

    # Should find at least one job
    assert data["total_jobs_found"] > 0
    assert data["new_jobs"] > 0

    # First scrape should have all new jobs
    assert data["unchanged_jobs"] == 0

    # Counts should add up
    assert (data["new_jobs"] + data["updated_jobs"] + data["unchanged_jobs"]) == data["total_jobs_found"]

    # 3. Re-scrape (test deduplication)
    rescrape_response = await authenticated_client.post(
        f"/api/companies/{company['id']}/scrape/greenhouse"
    )

    assert rescrape_response.status_code == 200
    rescrape_data = rescrape_response.json()["data"]

    # Should have no new jobs on immediate re-scrape
    assert rescrape_data["total_jobs_found"] == data["total_jobs_found"]  # Same total
    assert rescrape_data["new_jobs"] == 0  # No new jobs
    assert rescrape_data["unchanged_jobs"] > 0  # All unchanged


@my_vcr.use_cassette('test_invalid_greenhouse_url_returns_400.yaml')
async def test_invalid_greenhouse_url_returns_400(authenticated_client):
    """Test scraping invalid URL returns validation error (HTTP 400)"""

    # Create company
    create_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("FakeCompany")
        }
    )
    company = create_response.json()["data"]

    # Set invalid Greenhouse URL
    await authenticated_client.put(
        f"/api/companies/{company['id']}/job-board-urls",
        json={
            "job_board_urls": {
                "greenhouse": "https://job-boards.greenhouse.io/nonexistent404"
            }
        }
    )

    # Try to scrape (should fail with 400)
    scrape_response = await authenticated_client.post(
        f"/api/companies/{company['id']}/scrape/greenhouse"
    )

    # Should be validation error (HTTP 400, not 500)
    assert scrape_response.status_code == 400
    data = scrape_response.json()
    assert data["status"] == "failed"
    assert "error" in data
    assert "not found" in data["message"].lower()


@pytest.mark.skip(reason="Cassette needs re-recording after cleanup - requires real Greenhouse API access")
@my_vcr.use_cassette('test_scraped_jobs_have_required_fields.yaml')
async def test_scraped_jobs_have_required_fields(authenticated_client):
    """
    Test scraped jobs from real Greenhouse have required schema.

    TODO: Re-record cassette with --rerecord flag when ready to test with real API
    """

    # Create company
    create_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("Anthropic")
        }
    )
    company = create_response.json()["data"]

    # Set Greenhouse URL if not already set (old cassettes may have it from auto-discovery)
    if not company.get("job_board_urls") or "greenhouse" not in company.get("job_board_urls", {}):
        await authenticated_client.put(
            f"/api/companies/{company['id']}/job-board-urls",
            json={
                "job_board_urls": {
                    "greenhouse": "https://job-boards.greenhouse.io/anthropic"
                }
            }
        )

    # Scrape
    scrape_response = await authenticated_client.post(
        f"/api/companies/{company['id']}/scrape/greenhouse"
    )

    assert scrape_response.status_code == 200
    scrape_data = scrape_response.json()["data"]

    # Should have scraped at least one job
    assert scrape_data["total_jobs_found"] > 0

    # Fetch jobs from API
    jobs_response = await authenticated_client.get(
        f"/api/jobs/search?company_id={company['id']}"
    )

    assert jobs_response.status_code == 200
    jobs_data = jobs_response.json()["data"]
    jobs = jobs_data["jobs"]

    assert len(jobs) > 0

    # Validate schema of first job
    job = jobs[0]
    required_fields = [
        "id", "company_id", "title", "location",
        "application_url", "external_id", "scraper_source"
    ]

    for field in required_fields:
        assert field in job, f"Missing field: {field}"

    # Validate field types and values
    assert isinstance(job["title"], str)
    assert len(job["title"]) > 0
    assert job["scraper_source"] == "greenhouse"
    assert job["application_url"].startswith("https://")
    assert job["company_id"] == company["id"]


@my_vcr.use_cassette('test_pattern_discovery_without_openai.yaml')
async def test_pattern_discovery_without_openai(authenticated_client):
    """
    Test company creation (pattern discovery moved to find_jobs in Phase 3).

    NOTE: This test will be updated in Phase 3 to test job board URL discovery
    during the find_jobs() flow instead of during company creation.
    """

    # Known companies
    test_companies = ["Anthropic", "OpenAI"]

    for company_base_name in test_companies:
        response = await authenticated_client.post(
            "/api/companies",
            json={
                "name": unique_name(company_base_name)
            }
        )

        assert response.status_code == 200
        data = response.json()["data"]

        # Company created successfully
        assert "name" in data
        assert data["id"] is not None
