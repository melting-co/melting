"""E2E tests for jobs API endpoints"""
from .test_helpers import unique_name, unique_url



async def test_create_job(authenticated_client):
    """Test creating a new job"""
    # First create a company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TestCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create job
    response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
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
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["title"] == "Backend Engineer"
    assert data["data"]["company_id"] == company_id
    assert data["data"]["salary_min"] == 120000
    assert "id" in data["data"]
    assert data["data"]["is_active"] is True


async def test_create_job_minimal(authenticated_client):
    """Test creating job with only required fields"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("MinimalCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create minimal job
    response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Software Engineer",
            "application_url": unique_url("minimalco.com/jobs/1")
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["title"] == "Software Engineer"
    assert data["data"]["location"] is None


async def test_create_job_invalid_company(authenticated_client):
    """Test creating job with non-existent company fails"""
    response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": "00000000-0000-0000-0000-000000000000",
            "title": "Engineer",
            "application_url": unique_url("example.com/job")
        }
    )
    assert response.status_code == 400
    data = response.json()
    assert data["status"] == "failed"


async def test_get_job_by_id(authenticated_client):
    """Test retrieving job by ID"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("GetJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "DevOps Engineer",
            "application_url": unique_url("getjobco.com/devops")
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Get job
    response = await authenticated_client.get(f"/api/jobs/{job_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["id"] == job_id
    assert data["data"]["title"] == "DevOps Engineer"


async def test_get_nonexistent_job(authenticated_client):
    """Test getting non-existent job returns 404"""
    response = await authenticated_client.get(
        "/api/jobs/00000000-0000-0000-0000-000000000000"
    )
    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_search_jobs_by_title(authenticated_client):
    """Test searching jobs by title"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("SearchCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create multiple jobs
    await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Backend Engineer",
            "application_url": unique_url("searchco.com/backend")
        }
    )
    await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Frontend Engineer",
            "application_url": unique_url("searchco.com/frontend")
        }
    )
    await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Product Manager",
            "application_url": unique_url("searchco.com/pm")
        }
    )

    # Search for "Engineer" - should find at least our 2 jobs (may find others from previous tests)
    response = await authenticated_client.post("/api/jobs/search?title=Engineer")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] >= 2  # At least the 2 we created


async def test_search_jobs_by_company(authenticated_client):
    """Test searching jobs by company"""
    # Create two companies
    company1 = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Company1")}
    )
    company1_id = company1.json()["data"]["id"]

    company2 = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Company2")}
    )
    company2_id = company2.json()["data"]["id"]

    # Create jobs for each company
    await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company1_id,
            "title": "Job1",
            "application_url": unique_url("company1.com/job1")
        }
    )
    await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company1_id,
            "title": "Job2",
            "application_url": unique_url("company1.com/job2")
        }
    )
    await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company2_id,
            "title": "Job3",
            "application_url": unique_url("company2.com/job3")
        }
    )

    # Search jobs for company1
    response = await authenticated_client.post(
        f"/api/jobs/search?company_id={company1_id}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] == 2


async def test_search_jobs_active_only(authenticated_client):
    """Test searching only active jobs"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("ActiveCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create active job
    active_job = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Active Job",
            "application_url": unique_url("activeco.com/active")
        }
    )
    active_job_id = active_job.json()["data"]["id"]

    # Create another job and deactivate it
    inactive_job = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Inactive Job",
            "application_url": unique_url("activeco.com/inactive")
        }
    )
    inactive_job_id = inactive_job.json()["data"]["id"]
    await authenticated_client.post(f"/api/jobs/{inactive_job_id}/deactivate")

    # Search for active jobs only
    response = await authenticated_client.post("/api/jobs/search?is_active=true")
    assert response.status_code == 200
    data = response.json()
    job_ids = [j["id"] for j in data["data"]["jobs"]]
    assert active_job_id in job_ids
    assert inactive_job_id not in job_ids


async def test_deactivate_job(authenticated_client):
    """Test deactivating a job"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("DeactivateCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Temp Job",
            "application_url": unique_url("deactivateco.com/temp")
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Deactivate job
    response = await authenticated_client.post(f"/api/jobs/{job_id}/deactivate")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["is_active"] is False
    assert data["data"]["deactivated_at"] is not None


async def test_bulk_upsert_jobs(authenticated_client):
    """Test bulk upserting jobs"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("BulkCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Bulk upsert jobs
    response = await authenticated_client.post(
        "/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": company_id,
                    "title": "Job 1",
                    "application_url": unique_url("bulkco.com/job1")
                },
                {
                    "company_id": company_id,
                    "title": "Job 2",
                    "application_url": unique_url("bulkco.com/job2")
                },
                {
                    "company_id": company_id,
                    "title": "Job 3",
                    "application_url": unique_url("bulkco.com/job3")
                }
            ]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] == 3
    assert len(data["data"]["jobs"]) == 3


async def test_bulk_upsert_updates_existing(authenticated_client):
    """Test bulk upsert updates existing jobs"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UpdateCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_url = "https://updateco.com/unique-job"

    # Create initial job
    await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Old Title",
            "application_url": job_url
        }
    )

    # Upsert with updated title
    response = await authenticated_client.post(
        "/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": company_id,
                    "title": "New Title",
                    "application_url": job_url
                }
            ]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["data"]["jobs"][0]["title"] == "New Title"

    # Verify only one job exists
    search_response = await authenticated_client.post(
        f"/api/jobs/search?company_id={company_id}"
    )
    assert search_response.json()["data"]["count"] == 1


async def test_job_with_scraper_metadata(authenticated_client):
    """Test that scraper_metadata JSONB field is handled correctly"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("ScraperJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create job (scraper_metadata should default to {})
    response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Test Job",
            "application_url": unique_url("scraperjobco.com/test")
        }
    )
    assert response.status_code == 200
    data = response.json()
    # scraper_metadata should be an empty dict
    assert data["data"]["scraper_metadata"] == {}
