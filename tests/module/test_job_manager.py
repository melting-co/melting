"""Module tests for JobManager"""
import pytest
from melting.core.jobs import job_manager
from melting.core.companies import company_manager
from melting.core.exceptions import ValidationException


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    result = await company_manager.create_company(
        name="Test Company",
        website="https://test.com",
        auto_discover_job_boards=False
    )
    return result["company"]


@pytest.mark.asyncio
async def test_create_job(test_company):
    """Test creating a job via manager"""
    job = await job_manager.create_job(
        company_id=test_company["id"],
        title="Software Engineer",
        application_url="https://test.com/jobs/1",
        location="Remote",
        role_type="Backend"
    )

    assert job["title"] == "Software Engineer"
    assert job["company_id"] == test_company["id"]


@pytest.mark.asyncio
async def test_create_job_validation(test_company):
    """Test job creation validation"""
    # Missing title
    with pytest.raises(ValidationException, match="title is required"):
        await job_manager.create_job(
            company_id=test_company["id"],
            title="",
            application_url="https://test.com/jobs/1"
        )

    # Missing URL
    with pytest.raises(ValidationException, match="Application URL is required"):
        await job_manager.create_job(
            company_id=test_company["id"],
            title="Engineer",
            application_url=""
        )


@pytest.mark.asyncio
async def test_create_job_invalid_company(clean_database):
    """Test creating job with invalid company ID"""
    with pytest.raises(ValidationException, match="Invalid company ID"):
        await job_manager.create_job(
            company_id="00000000-0000-0000-0000-000000000000",
            title="Engineer",
            application_url="https://test.com/jobs/1"
        )


@pytest.mark.asyncio
async def test_search_jobs(test_company):
    """Test searching jobs"""
    # Create multiple jobs
    await job_manager.create_job(
        company_id=test_company["id"],
        title="Backend Engineer",
        application_url="https://test.com/jobs/1",
        role_type="Backend"
    )
    await job_manager.create_job(
        company_id=test_company["id"],
        title="Frontend Engineer",
        application_url="https://test.com/jobs/2",
        role_type="Frontend"
    )

    # Search
    result = await job_manager.search_jobs(role_type="Backend")

    assert result["count"] == 1
    assert result["jobs"][0]["title"] == "Backend Engineer"


@pytest.mark.asyncio
async def test_bulk_upsert(test_company):
    """Test bulk upsert via manager"""
    jobs_data = [
        {
            "company_id": test_company["id"],
            "title": "Job 1",
            "application_url": "https://test.com/jobs/1"
        },
        {
            "company_id": test_company["id"],
            "title": "Job 2",
            "application_url": "https://test.com/jobs/2"
        }
    ]

    result = await job_manager.bulk_upsert_jobs(jobs_data)

    assert result["count"] == 2


@pytest.mark.asyncio
async def test_bulk_upsert_validation(test_company):
    """Test bulk upsert validation"""
    # Missing company_id
    with pytest.raises(ValidationException, match="company_id"):
        await job_manager.bulk_upsert_jobs([
            {"title": "Job", "application_url": "https://test.com/jobs/1"}
        ])

    # Missing title
    with pytest.raises(ValidationException, match="title"):
        await job_manager.bulk_upsert_jobs([
            {"company_id": test_company["id"], "application_url": "https://test.com/jobs/1"}
        ])


@pytest.mark.asyncio
async def test_get_job(test_company):
    """Test getting job by ID"""
    created = await job_manager.create_job(
        company_id=test_company["id"],
        title="Test Job",
        application_url="https://test.com/jobs/1"
    )

    job = await job_manager.get_job(created["id"])

    assert job["title"] == "Test Job"
    assert job["id"] == created["id"]


@pytest.mark.asyncio
async def test_deactivate_job(test_company):
    """Test deactivating a job"""
    created = await job_manager.create_job(
        company_id=test_company["id"],
        title="Test Job",
        application_url="https://test.com/jobs/1"
    )

    assert created["is_active"] is True

    deactivated = await job_manager.deactivate_job(created["id"])

    assert deactivated["is_active"] is False
    assert deactivated["deactivated_at"] is not None
