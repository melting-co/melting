"""E2E tests for jobs API endpoints - DataLinx pattern"""
import time
from .test_helpers import unique_url


async def test_create_job(test_runner):
    """Test creating a new job"""
    test_runner.print_if_not_progress("\n🧪 Testing job creation")
    start = time.time()

    # Company already exists! Use test_runner.base_company_id
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": test_runner.base_company_id,
            "title": "Backend Engineer",
            "application_url": unique_url("testco.com/jobs/backend"),
            "location": "San Francisco, CA",
            "role_type": "Backend",
            "seniority_level": "Mid",
            "employment_type": "Full-time",
            "remote_policy": "Hybrid",
            "salary_min": 120000,
            "salary_max": 180000,
            "description": "Build scalable systems",
            "requirements": "5+ years Python",
            "benefits": "Health insurance, 401k"
        }
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Job Creation",
        success,
        "Created job successfully" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return  # Early return pattern

    # Assertions
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["title"] == "Backend Engineer"
    assert data["data"]["company_id"] == test_runner.base_company_id
    assert data["data"]["salary_min"] == 120000
    assert "id" in data["data"]
    assert data["data"]["is_active"] is True


async def test_create_job_minimal(test_runner):
    """Test creating job with only required fields"""
    test_runner.print_if_not_progress("\n🧪 Testing minimal job creation")
    start = time.time()

    # Use pre-configured company
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": test_runner.base_company_id,
            "title": "Software Engineer",
            "application_url": unique_url("testco.com/jobs/minimal")
        }
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Minimal Job Creation",
        success,
        "Created minimal job" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["title"] == "Software Engineer"
    assert data["data"]["location"] is None


async def test_create_job_invalid_company(test_runner):
    """Test creating job with non-existent company fails"""
    test_runner.print_if_not_progress("\n🧪 Testing invalid company rejection")
    start = time.time()

    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": "00000000-0000-0000-0000-000000000000",
            "title": "Engineer",
            "application_url": unique_url("example.com/job")
        }
    )

    success = response.status_code == 400
    test_runner.log_test(
        "Invalid Company Validation",
        success,
        "Correctly rejected invalid company" if success else f"Unexpected: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "failed"


async def test_get_job_by_id(test_runner):
    """Test retrieving job by ID"""
    test_runner.print_if_not_progress("\n🧪 Testing job retrieval by ID")

    # Use pre-configured job
    job_id = test_runner.base_jobs[0]
    start = time.time()

    response = await test_runner.authenticated_client.get(
        f"{test_runner.base_url}/api/jobs/{job_id}"
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Get Job by ID",
        success,
        "Retrieved job successfully" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["id"] == job_id
    assert data["data"]["title"] in ["Backend Engineer", "Frontend Engineer", "Full Stack Engineer", "DevOps Engineer"]


async def test_get_nonexistent_job(test_runner):
    """Test getting non-existent job returns 404"""
    test_runner.print_if_not_progress("\n🧪 Testing nonexistent job retrieval")
    start = time.time()

    response = await test_runner.authenticated_client.get(
        f"{test_runner.base_url}/api/jobs/00000000-0000-0000-0000-000000000000"
    )

    success = response.status_code == 404
    test_runner.log_test(
        "Nonexistent Job",
        success,
        "Correctly returned 404" if success else f"Unexpected: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "failed"


async def test_search_jobs_by_title(test_runner):
    """Test searching jobs by title"""
    test_runner.print_if_not_progress("\n🧪 Testing job search by title")
    start = time.time()

    # Search for "Engineer" - should find base jobs
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?title=Engineer"
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Search by Title",
        success,
        f"Found jobs with 'Engineer'" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] >= 4  # At least the 4 base jobs


async def test_search_jobs_by_company(test_runner):
    """Test searching jobs by company"""
    test_runner.print_if_not_progress("\n🧪 Testing job search by company")
    start = time.time()

    # Search jobs for base company
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?company_id={test_runner.base_company_id}"
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Search by Company",
        success,
        f"Found {response.json().get('data', {}).get('count', 0)} jobs" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] >= 4  # At least the 4 base jobs


async def test_search_jobs_active_only(test_runner):
    """Test searching only active jobs"""
    test_runner.print_if_not_progress("\n🧪 Testing active jobs filter")

    # Step 1: Create a new job and deactivate it
    start = time.time()
    inactive_job = await test_runner.create_test_job(
        test_runner.base_company_id,
        "Inactive Test Job"
    )
    inactive_job_id = inactive_job["id"]

    await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/{inactive_job_id}/deactivate"
    )
    test_runner.log_test(
        "Create & Deactivate Job",
        True,
        "Created and deactivated test job",
        time.time() - start
    )

    # Step 2: Search for active jobs only
    start = time.time()
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?is_active=true"
    )

    success = response.status_code == 200
    if success:
        job_ids = [j["id"] for j in response.json()["data"]["jobs"]]
        success = inactive_job_id not in job_ids

    test_runner.log_test(
        "Search Active Only",
        success,
        "Inactive job correctly excluded" if success else "Inactive job incorrectly included",
        time.time() - start
    )

    if not success:
        return

    assert response.status_code == 200


async def test_deactivate_job(test_runner):
    """Test deactivating a job"""
    test_runner.print_if_not_progress("\n🧪 Testing job deactivation")

    # Restore base jobs to ensure they're active
    await test_runner.restore_base_jobs()

    # Use first base job
    job_id = test_runner.base_jobs[0]
    start = time.time()

    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/{job_id}/deactivate"
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Deactivate Job",
        success,
        "Deactivated job successfully" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["is_active"] is False
    assert data["data"]["deactivated_at"] is not None


async def test_bulk_upsert_jobs(test_runner):
    """Test bulk upserting jobs"""
    test_runner.print_if_not_progress("\n🧪 Testing bulk job upsert")
    start = time.time()

    # Bulk upsert jobs to base company
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": test_runner.base_company_id,
                    "title": "Bulk Job 1",
                    "application_url": unique_url("testco.com/bulk1")
                },
                {
                    "company_id": test_runner.base_company_id,
                    "title": "Bulk Job 2",
                    "application_url": unique_url("testco.com/bulk2")
                },
                {
                    "company_id": test_runner.base_company_id,
                    "title": "Bulk Job 3",
                    "application_url": unique_url("testco.com/bulk3")
                }
            ]
        }
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Bulk Upsert",
        success,
        f"Upserted 3 jobs" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] == 3
    assert len(data["data"]["jobs"]) == 3


async def test_bulk_upsert_updates_existing(test_runner):
    """Test bulk upsert updates existing jobs"""
    test_runner.print_if_not_progress("\n🧪 Testing bulk upsert update behavior")

    # Step 1: Create initial job
    job_url = unique_url("testco.com/upsert-test")
    start = time.time()

    await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": test_runner.base_company_id,
            "title": "Old Title",
            "application_url": job_url
        }
    )
    test_runner.log_test(
        "Create Initial Job",
        True,
        "Created job with old title",
        time.time() - start
    )

    # Step 2: Upsert with updated title
    start = time.time()
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": test_runner.base_company_id,
                    "title": "New Title",
                    "application_url": job_url
                }
            ]
        }
    )

    success = response.status_code == 200 and response.json()["data"]["jobs"][0]["title"] == "New Title"
    test_runner.log_test(
        "Upsert Update",
        success,
        "Updated existing job title" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    assert response.json()["data"]["jobs"][0]["title"] == "New Title"


async def test_job_with_scraper_metadata(test_runner):
    """Test that scraper_metadata JSONB field is handled correctly"""
    test_runner.print_if_not_progress("\n🧪 Testing scraper_metadata field")
    start = time.time()

    # Create job (scraper_metadata should default to {})
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": test_runner.base_company_id,
            "title": "Metadata Test Job",
            "application_url": unique_url("testco.com/metadata-test")
        }
    )

    success = response.status_code == 200
    test_runner.log_test(
        "Scraper Metadata Default",
        success,
        "Metadata defaults correctly" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    if not success:
        return

    data = response.json()
    # scraper_metadata should be an empty dict
    assert data["data"]["scraper_metadata"] == {}
