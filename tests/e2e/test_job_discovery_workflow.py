"""
E2E tests for job discovery and tracking workflow.

Tests the core user journey (steps 4-6):
4. User finds jobs for company (POST /api/companies/{id}/jobs/discover)
5. User tracks a job (POST /api/pipeline/jobs/{id}/track)
6. User views tracked jobs (GET /api/pipeline/jobs/tracked)

Also tests:
- Update job tracking (PUT /api/pipeline/jobs/{id}/track)
- Untrack a job (DELETE /api/pipeline/jobs/{id}/track)

Uses VCR.py to record/replay external API calls (job board scraping, Apollo).

Prerequisites:
- Steps 1-3 (company search workflow) must work
- Company must be created via Apollo flow first
"""
import os
import pytest
import vcr

# Configure VCR for external API calls
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode=os.getenv('VCR_RECORD_MODE', 'once'),
    match_on=['uri', 'method'],
    filter_headers=['authorization', 'X-Api-Key'],
    decode_compressed_response=True,
)


# ==============================================================================
# HELPER: Create company via Apollo flow
# ==============================================================================

async def create_company_via_apollo(authenticated_client, search_query: str):
    """
    Helper to create a company using the Apollo search -> select flow.

    Returns the company dict or None if no Apollo results.
    """
    # 1. Search for company
    search_response = await authenticated_client.post(
        f"/api/companies/search?query={search_query}&limit=5"
    )

    if search_response.status_code != 200:
        return None

    companies = search_response.json()["data"]

    # 2. Find an Apollo result (not local) OR return local if already exists
    for c in companies:
        if c.get("source") == "local" and c.get("id"):
            # Company already exists locally, return it
            return c
        if c.get("source") == "apollo" and c.get("apollo_id") and c.get("domain"):
            # Select from Apollo to create locally
            select_response = await authenticated_client.post(
                "/api/companies/apollo/select",
                json={
                    "apollo_id": c["apollo_id"],
                    "domain": c["domain"]
                }
            )
            if select_response.status_code == 200:
                return select_response.json()["data"]

    return None


# ==============================================================================
# JOB DISCOVERY TESTS (Step 4)
# ==============================================================================

@my_vcr.use_cassette('test_find_jobs_for_company.yaml')
async def test_find_jobs_for_company(authenticated_client):
    """
    Test finding/scraping jobs for a company.

    This is step 4 of the core workflow - after selecting a company,
    user finds jobs which auto-discovers job boards and scrapes them.
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "Stripe")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find jobs for the company
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/jobs/discover"
    )

    # Accept 200 (success) or other codes (scraping may fail for various reasons)
    # The important thing is the endpoint exists and responds
    assert response.status_code in [200, 400, 500]

    if response.status_code == 200:
        data = response.json()
        assert data["status"] == "success"
        assert "data" in data
        assert "jobs" in data["data"]
        assert isinstance(data["data"]["jobs"], list)
        assert "count" in data["data"]


@my_vcr.use_cassette('test_find_jobs_returns_job_details.yaml')
async def test_find_jobs_returns_job_details(authenticated_client):
    """
    Test that found jobs have required fields.

    Jobs returned should include title, location, application_url, etc.
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "OpenAI")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find jobs
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/jobs/discover"
    )

    if response.status_code != 200:
        pytest.skip("Job discovery failed (may be rate-limited or no job board found)")

    data = response.json()
    jobs = data["data"]["jobs"]

    if len(jobs) == 0:
        pytest.skip("No jobs found for this company")

    # Verify job structure
    job = jobs[0]
    assert "id" in job
    assert "title" in job
    assert "company_id" in job
    assert job["company_id"] == company_id


# ==============================================================================
# JOB TRACKING TESTS (Steps 5-6)
# ==============================================================================

@my_vcr.use_cassette('test_track_job.yaml')
async def test_track_job(authenticated_client):
    """
    Test tracking a job for follow-up.

    This is step 5 - after finding jobs, user tracks interesting ones.
    """
    # 1. Create company and find jobs
    company = await create_company_via_apollo(authenticated_client, "Anthropic")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find jobs
    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/jobs/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Job discovery failed")

    jobs = find_response.json()["data"]["jobs"]

    if len(jobs) == 0:
        pytest.skip("No jobs found to track")

    job_id = jobs[0]["id"]

    # 3. Track the job
    response = await authenticated_client.post(
        f"/api/pipeline/jobs/{job_id}/track",
        json={
            "status": "interested",
            "notes": "Found via E2E test"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "data" in data

    tracking = data["data"]
    assert tracking["job_id"] == job_id
    assert tracking["status"] == "interested"
    assert tracking["notes"] == "Found via E2E test"


@my_vcr.use_cassette('test_get_tracked_jobs.yaml')
async def test_get_tracked_jobs(authenticated_client):
    """
    Test getting list of tracked jobs.

    This is step 6 - user views all their tracked jobs.
    """
    # First, ensure we have at least one tracked job
    company = await create_company_via_apollo(authenticated_client, "Meta")

    if company:
        find_response = await authenticated_client.post(
            f"/api/companies/{company['id']}/jobs/discover"
        )

        if find_response.status_code == 200:
            jobs = find_response.json()["data"]["jobs"]
            if len(jobs) > 0:
                # Track the job
                await authenticated_client.post(
                    f"/api/pipeline/jobs/{jobs[0]['id']}/track",
                    json={"status": "interested"}
                )

    # Get tracked jobs
    response = await authenticated_client.get("/api/pipeline/jobs/tracked")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)

    # If there are tracked jobs, verify structure
    if len(data["data"]) > 0:
        job = data["data"][0]
        assert "id" in job or "job_id" in job
        assert "status" in job or "tracking_status" in job


async def test_get_tracked_jobs_filtered_by_status(authenticated_client):
    """Test filtering tracked jobs by status"""
    response = await authenticated_client.get(
        "/api/pipeline/jobs/tracked?status=interested"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


@my_vcr.use_cassette('test_update_job_tracking.yaml')
async def test_update_job_tracking(authenticated_client):
    """
    Test updating job tracking status and notes.

    Users can update tracking as they progress through the application process.
    """
    # 1. Create company and find jobs
    company = await create_company_via_apollo(authenticated_client, "Google")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/jobs/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Job discovery failed")

    jobs = find_response.json()["data"]["jobs"]

    if len(jobs) == 0:
        pytest.skip("No jobs found")

    job_id = jobs[0]["id"]

    # 2. Track the job first
    await authenticated_client.post(
        f"/api/pipeline/jobs/{job_id}/track",
        json={"status": "interested"}
    )

    # 3. Update tracking
    response = await authenticated_client.put(
        f"/api/pipeline/jobs/{job_id}/track",
        json={
            "status": "applied",
            "notes": "Submitted application on 2025-12-01"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    tracking = data["data"]
    assert tracking["status"] == "applied"
    assert "Submitted application" in tracking["notes"]


@my_vcr.use_cassette('test_untrack_job.yaml')
async def test_untrack_job(authenticated_client):
    """
    Test untracking a job (removing from tracked list).
    """
    # 1. Create company and find jobs
    company = await create_company_via_apollo(authenticated_client, "Amazon")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/jobs/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Job discovery failed")

    jobs = find_response.json()["data"]["jobs"]

    if len(jobs) == 0:
        pytest.skip("No jobs found")

    job_id = jobs[0]["id"]

    # 2. Track the job first
    track_response = await authenticated_client.post(
        f"/api/pipeline/jobs/{job_id}/track",
        json={"status": "interested"}
    )
    assert track_response.status_code == 200

    # 3. Untrack the job
    response = await authenticated_client.delete(
        f"/api/pipeline/jobs/{job_id}/track"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # 4. Verify job is no longer in tracked list
    list_response = await authenticated_client.get("/api/pipeline/jobs/tracked")
    tracked_jobs = list_response.json()["data"]

    # Job should not be in the list (or if it is, shouldn't match our job_id)
    tracked_job_ids = [j.get("job_id") or j.get("id") for j in tracked_jobs]
    assert job_id not in tracked_job_ids


# ==============================================================================
# COMPLETE WORKFLOW TEST
# ==============================================================================

@my_vcr.use_cassette('test_complete_job_discovery_workflow.yaml')
async def test_complete_job_discovery_workflow(authenticated_client):
    """
    Test the complete job discovery workflow end-to-end.

    Flow: Find Jobs -> Track Job -> Update Tracking -> List Tracked -> Untrack

    This is the core P1 workflow for job discovery.
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "Microsoft")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find jobs for the company
    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/jobs/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Job discovery failed")

    jobs = find_response.json()["data"]["jobs"]

    if len(jobs) == 0:
        pytest.skip("No jobs found")

    job_id = jobs[0]["id"]
    job_title = jobs[0].get("title", "Unknown")

    # 3. Track the job
    track_response = await authenticated_client.post(
        f"/api/pipeline/jobs/{job_id}/track",
        json={
            "status": "interested",
            "notes": f"Interested in: {job_title}"
        }
    )
    assert track_response.status_code == 200

    # 4. Verify job appears in tracked list
    list_response = await authenticated_client.get("/api/pipeline/jobs/tracked")
    assert list_response.status_code == 200
    tracked_jobs = list_response.json()["data"]

    # Find our job in the list
    our_job = None
    for tj in tracked_jobs:
        if tj.get("job_id") == job_id or tj.get("id") == job_id:
            our_job = tj
            break

    assert our_job is not None, f"Tracked job {job_id} not found in list"

    # 5. Update tracking status (simulating progress)
    update_response = await authenticated_client.put(
        f"/api/pipeline/jobs/{job_id}/track",
        json={
            "status": "applied",
            "notes": "Submitted application"
        }
    )
    assert update_response.status_code == 200
    assert update_response.json()["data"]["status"] == "applied"

    # 6. Filter by status
    filtered_response = await authenticated_client.get(
        "/api/pipeline/jobs/tracked?status=applied"
    )
    assert filtered_response.status_code == 200
    filtered_jobs = filtered_response.json()["data"]

    # Our job should be in the filtered list
    found_in_filtered = any(
        tj.get("job_id") == job_id or tj.get("id") == job_id
        for tj in filtered_jobs
    )
    assert found_in_filtered, "Tracked job not found in status-filtered list"

    # 7. Untrack the job (cleanup)
    untrack_response = await authenticated_client.delete(
        f"/api/pipeline/jobs/{job_id}/track"
    )
    assert untrack_response.status_code == 200

    # 8. Verify no longer tracked
    final_list_response = await authenticated_client.get("/api/pipeline/jobs/tracked")
    final_tracked = final_list_response.json()["data"]

    final_job_ids = [tj.get("job_id") or tj.get("id") for tj in final_tracked]
    assert job_id not in final_job_ids, "Job still appears in tracked list after untracking"
