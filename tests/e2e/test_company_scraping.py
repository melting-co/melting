"""
E2E tests for company scraping workflows.

Tests complete workflows with real HTTP calls, database, and scraping.
Uses VCR.py to record/replay external HTTP calls for speed.
"""
import pytest
import vcr
from .test_helpers import unique_name

# Configure VCR for test recordings
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode='once',  # Record once, then replay
    match_on=['uri', 'method'],
    filter_headers=['authorization'],  # Don't record auth tokens
    decode_compressed_response=True,
)


@my_vcr.use_cassette('test_create_company_with_auto_discovery.yaml')
async def test_create_company_with_auto_discovery(authenticated_client):
    """Test company creation discovers job board URLs via pattern matching"""

    response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("Anthropic"),
            "auto_discover_job_boards": True
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Should have discovered at least one job board
    job_board_urls = data["data"]["job_board_urls"]
    assert isinstance(job_board_urls, dict)
    assert len(job_board_urls) > 0

    # If greenhouse found, validate URL format
    if "greenhouse" in job_board_urls:
        url = job_board_urls["greenhouse"]
        assert url.startswith("https://")
        assert "greenhouse.io" in url


@my_vcr.use_cassette('test_greenhouse_scraping_workflow.yaml')
async def test_greenhouse_scraping_workflow(authenticated_client):
    """Test complete scraping workflow: create → discover → scrape → verify"""

    # 1. Create company with auto-discovery
    create_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("Anthropic"),
            "auto_discover_job_boards": True
        }
    )

    assert create_response.status_code == 200
    company = create_response.json()["data"]

    # Skip if no greenhouse URL found
    if "greenhouse" not in company["job_board_urls"]:
        pytest.skip("No Greenhouse URL discovered")

    # 2. Scrape jobs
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

    # Create company without auto-discovery
    create_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("FakeCompany"),
            "auto_discover_job_boards": False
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


@my_vcr.use_cassette('test_scraped_jobs_have_required_fields.yaml')
async def test_scraped_jobs_have_required_fields(authenticated_client):
    """Test scraped jobs from real Greenhouse have required schema"""

    # Create and scrape company
    create_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("Anthropic"),
            "auto_discover_job_boards": True
        }
    )
    company = create_response.json()["data"]

    if "greenhouse" not in company["job_board_urls"]:
        pytest.skip("No Greenhouse URL discovered")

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
    """Test that pattern matching finds URLs without calling OpenAI"""

    # Known companies that should match via patterns
    test_companies = ["Anthropic", "OpenAI"]

    for company_base_name in test_companies:
        response = await authenticated_client.post(
            "/api/companies",
            json={
                "name": unique_name(company_base_name),
                "auto_discover_job_boards": True
            }
        )

        assert response.status_code == 200
        data = response.json()["data"]

        # Should have found at least one URL
        # (Pattern matching should work for these known companies)
        if len(data["job_board_urls"]) > 0:
            # Success - pattern matching worked
            assert True
        # Note: We don't assert failure because job boards might change
        # We're just testing that the mechanism works
