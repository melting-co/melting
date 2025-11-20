"""E2E tests for job tracking endpoints"""
from datetime import datetime
from .test_helpers import unique_name


async def test_track_job(authenticated_client):
    """Test tracking a job"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TrackJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Backend Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track job
    response = await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "interested",
            "notes": "Great opportunity"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["job_id"] == job_id
    assert data["data"]["status"] == "interested"
    assert data["data"]["notes"] == "Great opportunity"


async def test_track_job_minimal(authenticated_client):
    """Test tracking job with minimal fields"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("MinimalJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track with default status
    response = await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["job_id"] == job_id


async def test_track_job_invalid_status(authenticated_client):
    """Test that tracking with invalid status fails"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("InvalidJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Try to track with invalid status
    response = await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={"status": "invalid_status"}
    )

    assert response.status_code == 400
    data = response.json()
    assert data["status"] == "failed"


async def test_track_nonexistent_job(authenticated_client):
    """Test tracking non-existent job fails"""
    response = await authenticated_client.post(
        "/api/jobs/00000000-0000-0000-0000-000000000000/track",
        json={"status": "interested"}
    )

    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_track_job_upsert(authenticated_client):
    """Test that tracking same job again updates it"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UpsertJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track first time
    await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "interested",
            "notes": "Initial interest"
        }
    )

    # Track again with different status
    response = await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "applied",
            "notes": "Just applied!"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "applied"
    assert data["data"]["notes"] == "Just applied!"


async def test_untrack_job(authenticated_client):
    """Test untracking a job"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UntrackJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track job
    await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={"status": "interested"}
    )

    # Untrack
    response = await authenticated_client.delete(f"/api/jobs/{job_id}/track")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


async def test_update_job_tracking(authenticated_client):
    """Test updating job tracking status"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UpdateJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track job
    await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "interested",
            "notes": "Initial notes"
        }
    )

    # Update tracking
    response = await authenticated_client.put(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "applied",
            "notes": "Just submitted application"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "applied"
    assert data["data"]["notes"] == "Just submitted application"


async def test_mark_job_applied(authenticated_client):
    """Test marking job as applied with timestamp"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("AppliedJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track job first
    await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={"status": "interested"}
    )

    # Mark as applied
    applied_time = datetime.now().isoformat()
    response = await authenticated_client.post(
        f"/api/jobs/{job_id}/apply",
        json={
            "applied_at": applied_time,
            "notes": "Submitted through company website"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "applied"
    assert data["data"]["applied_at"] is not None
    assert data["data"]["notes"] == "Submitted through company website"


async def test_mark_job_applied_default_timestamp(authenticated_client):
    """Test marking job as applied with default timestamp (now)"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("AppliedDefaultJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track job first
    await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={"status": "interested"}
    )

    # Mark as applied without timestamp (should use now)
    response = await authenticated_client.post(
        f"/api/jobs/{job_id}/apply",
        json={"notes": "Applied just now"}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "applied"
    assert data["data"]["applied_at"] is not None


async def test_get_tracked_jobs(authenticated_client):
    """Test getting all tracked jobs"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TrackedJobsCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create and track multiple jobs
    job1_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Backend Engineer",
            "application_url": f"https://jobs.com/{unique_name('job1')}"
        }
    )
    job1_id = job1_response.json()["data"]["id"]

    job2_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Frontend Engineer",
            "application_url": f"https://jobs.com/{unique_name('job2')}"
        }
    )
    job2_id = job2_response.json()["data"]["id"]

    job3_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Full Stack Engineer",
            "application_url": f"https://jobs.com/{unique_name('job3')}"
        }
    )
    job3_id = job3_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/jobs/{job1_id}/track",
        json={"status": "interested"}
    )
    await authenticated_client.post(
        f"/api/jobs/{job2_id}/track",
        json={"status": "applied"}
    )
    await authenticated_client.post(
        f"/api/jobs/{job3_id}/track",
        json={"status": "interested"}
    )

    # Get all tracked jobs
    response = await authenticated_client.get("/api/jobs/tracked/list")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert len(data["data"]) >= 3

    job_ids = [j["job_id"] for j in data["data"]]
    assert job1_id in job_ids
    assert job2_id in job_ids
    assert job3_id in job_ids


async def test_get_tracked_jobs_filtered_by_status(authenticated_client):
    """Test getting tracked jobs filtered by status"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("FilteredJobsCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create and track jobs with different statuses
    job1_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Backend Engineer",
            "application_url": f"https://jobs.com/{unique_name('job1')}"
        }
    )
    job1_id = job1_response.json()["data"]["id"]

    job2_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Frontend Engineer",
            "application_url": f"https://jobs.com/{unique_name('job2')}"
        }
    )
    job2_id = job2_response.json()["data"]["id"]

    job3_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Full Stack Engineer",
            "application_url": f"https://jobs.com/{unique_name('job3')}"
        }
    )
    job3_id = job3_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/jobs/{job1_id}/track",
        json={"status": "interested"}
    )
    await authenticated_client.post(
        f"/api/jobs/{job2_id}/track",
        json={"status": "applied"}
    )
    await authenticated_client.post(
        f"/api/jobs/{job3_id}/track",
        json={"status": "applied"}
    )

    # Get only "applied" jobs
    response = await authenticated_client.get(
        "/api/jobs/tracked/list?status=applied"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Should have at least our 2 applied jobs
    job_ids = [j["job_id"] for j in data["data"]]
    assert job2_id in job_ids
    assert job3_id in job_ids

    # All returned jobs should have "applied" status
    for job in data["data"]:
        assert job["status"] == "applied"


async def test_get_job_tracking_status(authenticated_client):
    """Test getting tracking status for a specific job"""
    # Create company and job
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("StatusJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track job
    await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "interviewing",
            "notes": "Phone screen scheduled"
        }
    )

    # Get tracking status
    response = await authenticated_client.get(f"/api/jobs/{job_id}/tracking")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["job_id"] == job_id
    assert data["data"]["status"] == "interviewing"
    assert data["data"]["notes"] == "Phone screen scheduled"


async def test_get_job_tracking_status_not_tracked(authenticated_client):
    """Test getting tracking status for job not being tracked"""
    # Create company and job but don't track it
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("NotTrackedJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Try to get tracking status
    response = await authenticated_client.get(f"/api/jobs/{job_id}/tracking")

    # Should return 404 since not tracked
    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_full_job_tracking_workflow(authenticated_client):
    """Test complete workflow: create, track, apply, interview, untrack"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("WorkflowJobCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create job
    job_response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Senior Backend Engineer",
            "application_url": f"https://jobs.com/{unique_name('job')}",
            "location": "San Francisco, CA",
            "role_type": "Backend"
        }
    )
    job_id = job_response.json()["data"]["id"]

    # Track with "interested" status
    track_response = await authenticated_client.post(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "interested",
            "notes": "Great fit for my background"
        }
    )
    assert track_response.status_code == 200

    # Verify it's in tracked list
    list_response = await authenticated_client.get("/api/jobs/tracked/list")
    job_ids = [j["job_id"] for j in list_response.json()["data"]]
    assert job_id in job_ids

    # Mark as applied
    apply_response = await authenticated_client.post(
        f"/api/jobs/{job_id}/apply",
        json={"notes": "Applied through company portal"}
    )
    assert apply_response.status_code == 200
    assert apply_response.json()["data"]["status"] == "applied"
    assert apply_response.json()["data"]["applied_at"] is not None

    # Update to "interviewing"
    interview_response = await authenticated_client.put(
        f"/api/jobs/{job_id}/track",
        json={
            "status": "interviewing",
            "notes": "Phone screen next week"
        }
    )
    assert interview_response.status_code == 200
    assert interview_response.json()["data"]["status"] == "interviewing"

    # Get tracking status
    status_response = await authenticated_client.get(f"/api/jobs/{job_id}/tracking")
    assert status_response.status_code == 200
    assert status_response.json()["data"]["status"] == "interviewing"
    assert status_response.json()["data"]["applied_at"] is not None

    # Untrack
    untrack_response = await authenticated_client.delete(f"/api/jobs/{job_id}/track")
    assert untrack_response.status_code == 200

    # Verify no longer tracked
    final_status = await authenticated_client.get(f"/api/jobs/{job_id}/tracking")
    assert final_status.status_code == 404
