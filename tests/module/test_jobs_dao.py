"""Module tests for JobsDAO"""
import pytest
from melting.core.dao import jobs_dao
from melting.core.dao import companies_dao
from melting.core.exceptions import SystemOperationException


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })
    return company


@pytest.mark.asyncio
async def test_create_job(test_company):
    """Test creating a job"""
    data = {
        "company_id": test_company.id,
        "title": "Backend Engineer",
        "application_url": "https://test.com/jobs/backend",
        "location": "San Francisco",
        "role_type": "Backend",
        "description": "Build awesome stuff"
    }

    job = await jobs_dao.create(data)

    assert job.title == "Backend Engineer"
    assert job.company_id == test_company.id
    assert job.is_active is True


@pytest.mark.asyncio
async def test_unique_constraint(test_company):
    """Test that duplicate jobs are prevented by unique constraint"""
    data = {
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/123"
    }

    # First insert succeeds
    await jobs_dao.create(data)

    # Second insert with same company_id + application_url should fail
    with pytest.raises(SystemOperationException):
        await jobs_dao.create(data)


@pytest.mark.asyncio
async def test_bulk_upsert(test_company):
    """Test bulk upsert with updates"""
    jobs_data = [
        {
            "company_id": test_company.id,
            "title": "Engineer 1",
            "application_url": "https://test.com/jobs/1",
            "description": "Original description"
        },
        {
            "company_id": test_company.id,
            "title": "Engineer 2",
            "application_url": "https://test.com/jobs/2"
        }
    ]

    # First upsert
    result1 = await jobs_dao.bulk_upsert(jobs_data)
    assert len(result1) == 2

    # Update first job
    jobs_data[0]["description"] = "Updated description"

    # Second upsert (should update job 1)
    result2 = await jobs_dao.bulk_upsert(jobs_data)
    assert len(result2) == 2
    assert result2[0].description == "Updated description"


@pytest.mark.asyncio
async def test_search_jobs(test_company):
    """Test searching jobs"""
    # Create multiple jobs
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Backend Engineer",
        "application_url": "https://test.com/jobs/1",
        "location": "SF",
        "role_type": "Backend"
    })
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Frontend Engineer",
        "application_url": "https://test.com/jobs/2",
        "location": "NY",
        "role_type": "Frontend"
    })

    # Search by role type
    backend_jobs = await jobs_dao.search(role_type="Backend")
    assert len(backend_jobs) == 1
    assert backend_jobs[0].title == "Backend Engineer"

    # Search by location
    sf_jobs = await jobs_dao.search(location="SF")
    assert len(sf_jobs) == 1


@pytest.mark.asyncio
async def test_deactivate_job(test_company):
    """Test deactivating a job"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Test Job",
        "application_url": "https://test.com/jobs/1"
    })

    assert job.is_active is True

    # Deactivate
    updated = await jobs_dao.deactivate(job.id)

    assert updated.is_active is False
    assert updated.deactivated_at is not None


@pytest.mark.asyncio
async def test_get_active_by_company(test_company, test_user):
    """Test getting active jobs for a company with tracking status"""
    # Create some jobs
    job1 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Active Job",
        "application_url": "https://test.com/jobs/1"
    })
    job2 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Inactive Job",
        "application_url": "https://test.com/jobs/2"
    })

    # Deactivate one
    await jobs_dao.deactivate(job2.id)

    # Get active jobs with tracking status
    active_jobs = await jobs_dao.get_active_by_company_with_tracking(test_company.id, test_user.id)

    assert len(active_jobs) == 1
    assert active_jobs[0]["title"] == "Active Job"
    assert "is_tracked" in active_jobs[0]
    assert "tracking_status" in active_jobs[0]


@pytest.mark.asyncio
async def test_deactivate_missing_jobs(test_company, test_user):
    """Test deactivating jobs not in the provided URL list"""
    # Create jobs
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 1",
        "application_url": "https://test.com/jobs/1"
    })
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 2",
        "application_url": "https://test.com/jobs/2"
    })
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 3",
        "application_url": "https://test.com/jobs/3"
    })

    # Keep only job 1 and 2 active
    active_urls = ["https://test.com/jobs/1", "https://test.com/jobs/2"]
    count = await jobs_dao.deactivate_missing_jobs(test_company.id, active_urls)

    # Should deactivate 1 job (job 3)
    assert count == 1

    # Verify using the tracking-aware method
    active_jobs = await jobs_dao.get_active_by_company_with_tracking(test_company.id, test_user.id)
    assert len(active_jobs) == 2


@pytest.mark.asyncio
async def test_get_by_external_id(test_company):
    """Test getting a job by external_id and scraper_source"""
    # Create job with Greenhouse external ID
    greenhouse_job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Backend Engineer",
        "application_url": "https://test.com/jobs/1",
        "scraper_source": "greenhouse",
        "external_id": "12345",
        "raw_data": {"id": 12345, "title": "Backend Engineer"}
    })

    # Create job with Lever external ID
    lever_job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Frontend Engineer",
        "application_url": "https://test.com/jobs/2",
        "scraper_source": "lever",
        "external_id": "67890",
        "raw_data": {"id": 67890, "title": "Frontend Engineer"}
    })

    # Test: Find Greenhouse job by external_id
    found_greenhouse = await jobs_dao.get_by_external_id("12345", "greenhouse")
    assert found_greenhouse is not None
    assert found_greenhouse.id == greenhouse_job.id
    assert found_greenhouse.title == "Backend Engineer"
    assert found_greenhouse.external_id == "12345"

    # Test: Find Lever job by external_id
    found_lever = await jobs_dao.get_by_external_id("67890", "lever")
    assert found_lever is not None
    assert found_lever.id == lever_job.id
    assert found_lever.title == "Frontend Engineer"

    # Test: Same external_id but different source should return None
    not_found = await jobs_dao.get_by_external_id("12345", "lever")
    assert not_found is None

    # Test: Non-existent external_id
    not_found = await jobs_dao.get_by_external_id("99999", "greenhouse")
    assert not_found is None


@pytest.mark.asyncio
async def test_external_id_deduplication(test_company):
    """Test that external_id + scraper_source unique constraint prevents duplicates"""
    # Create job with external_id
    await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/1",
        "scraper_source": "greenhouse",
        "external_id": "12345"
    })

    # Try to create another job with same external_id + scraper_source
    # This should fail due to unique constraint
    with pytest.raises(SystemOperationException):
        await jobs_dao.create({
            "company_id": test_company.id,
            "title": "Different Title",
            "application_url": "https://test.com/jobs/different",
            "scraper_source": "greenhouse",
            "external_id": "12345"  # Same external_id + source
        })

    # But same external_id with DIFFERENT source should succeed
    job2 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Another Job",
        "application_url": "https://test.com/jobs/2",
        "scraper_source": "lever",  # Different source
        "external_id": "12345"  # Same external_id
    })
    assert job2.external_id == "12345"
    assert job2.scraper_source == "lever"


# ============================================
# JOB ENRICHMENT TESTS
# ============================================


@pytest.mark.asyncio
async def test_start_enrichment_success(test_company, test_user):
    """Test atomically starting job enrichment"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/enrich1"
    })

    # Should succeed on first call
    started = await jobs_dao.start_enrichment(job.id, test_user.id)
    assert started is True

    # Verify status was updated
    updated_job = await jobs_dao.get_by_id(job.id)
    assert updated_job.enrichment_status == "in_progress"
    assert updated_job.enrichment_started_at is not None
    assert updated_job.enrichment_requested_by == test_user.id


@pytest.mark.asyncio
async def test_start_enrichment_already_in_progress(test_company, test_user):
    """Test that concurrent enrichment attempts are rejected"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/enrich2"
    })

    # First call succeeds
    started1 = await jobs_dao.start_enrichment(job.id, test_user.id)
    assert started1 is True

    # Second call should fail (already in progress)
    started2 = await jobs_dao.start_enrichment(job.id, test_user.id)
    assert started2 is False


@pytest.mark.asyncio
async def test_start_enrichment_retry_after_failure(test_company, test_user):
    """Test that enrichment can be retried after failure"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/enrich3"
    })

    # Start enrichment
    await jobs_dao.start_enrichment(job.id, test_user.id)

    # Mark as failed
    await jobs_dao.fail_enrichment(job.id, "Test error")

    # Should be able to retry
    started = await jobs_dao.start_enrichment(job.id, test_user.id)
    assert started is True

    # Verify status was reset
    updated_job = await jobs_dao.get_by_id(job.id)
    assert updated_job.enrichment_status == "in_progress"
    assert updated_job.enrichment_error is None


@pytest.mark.asyncio
async def test_complete_enrichment(test_company, test_user):
    """Test completing job enrichment with extracted details"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/enrich4"
    })

    await jobs_dao.start_enrichment(job.id, test_user.id)

    # Complete with job details
    job_details = {
        "description": "Build amazing products",
        "requirements": ["Python", "FastAPI", "PostgreSQL"],
        "salary": {"min": 150000, "max": 200000, "currency": "USD"},
        "experience_years": {"min": 3, "max": 7},
        "additional_data": {"remote_policy": "Hybrid", "equity": True}
    }

    updated_job = await jobs_dao.complete_enrichment(job.id, job_details)

    assert updated_job.enrichment_status == "completed"
    assert updated_job.job_details is not None
    assert updated_job.job_details["description"] == "Build amazing products"
    assert len(updated_job.job_details["requirements"]) == 3
    assert updated_job.job_details["salary"]["min"] == 150000
    assert updated_job.job_details_scraped_at is not None
    assert updated_job.enrichment_error is None


@pytest.mark.asyncio
async def test_fail_enrichment(test_company, test_user):
    """Test marking job enrichment as failed"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/enrich5"
    })

    await jobs_dao.start_enrichment(job.id, test_user.id)

    # Fail with error message
    updated_job = await jobs_dao.fail_enrichment(job.id, "LLM extraction failed")

    assert updated_job.enrichment_status == "failed"
    assert updated_job.enrichment_error == "LLM extraction failed"


@pytest.mark.asyncio
async def test_get_enrichment_requested_by(test_company, test_user):
    """Test retrieving the user who requested enrichment"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/enrich6"
    })

    # Before enrichment starts, should return None
    user_id = await jobs_dao.get_enrichment_requested_by(job.id)
    assert user_id is None

    # Start enrichment
    await jobs_dao.start_enrichment(job.id, test_user.id)

    # Should return the user who requested enrichment
    user_id = await jobs_dao.get_enrichment_requested_by(job.id)
    assert user_id == test_user.id
