"""Module tests for JobRepository"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.repositories.jobs import job_repository
from melting.core.dao.models import Job, Company
from melting.core.exceptions import ResourceNotFoundException, ValidationException


@pytest.mark.asyncio
async def test_create_job():
    """Test creating a job via repository"""
    mock_company = Company(
        id="test-company-id",
        name="Test Company",
        website="https://test.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    mock_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Software Engineer",
        application_url="https://test.com/jobs/1",
        location="Remote",
        role_type="Backend",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_by_company_and_url = AsyncMock(return_value=None)
            mock_jobs_dao.create = AsyncMock(return_value=mock_job)

            job = await job_repository.create(
                company_id="test-company-id",
                title="Software Engineer",
                application_url="https://test.com/jobs/1",
                location="Remote",
                role_type="Backend"
            )

            assert job["title"] == "Software Engineer"
            assert job["company_id"] == "test-company-id"
            mock_companies_dao.get_by_id.assert_called_once_with("test-company-id")
            mock_jobs_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_create_job_validation():
    """Test job creation validation"""
    mock_company = Company(
        id="test-company-id",
        name="Test Company",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)

        # Missing title
        with pytest.raises(ValidationException, match="title is required"):
            await job_repository.create(
                company_id="test-company-id",
                title="",
                application_url="https://test.com/jobs/1"
            )

        # Missing URL
        with pytest.raises(ValidationException, match="Application URL is required"):
            await job_repository.create(
                company_id="test-company-id",
                title="Engineer",
                application_url=""
            )


@pytest.mark.asyncio
async def test_create_job_invalid_company():
    """Test creating job with invalid company ID"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Invalid company ID"):
            await job_repository.create(
                company_id="00000000-0000-0000-0000-000000000000",
                title="Engineer",
                application_url="https://test.com/jobs/1"
            )


@pytest.mark.asyncio
async def test_search_jobs():
    """Test searching jobs"""
    mock_jobs = [
        Job(
            id="job-1",
            company_id="test-company-id",
            title="Backend Engineer",
            application_url="https://test.com/jobs/1",
            role_type="Backend",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    ]

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.search = AsyncMock(return_value=mock_jobs)

        result = await job_repository.search(role_type="Backend")

        assert result["count"] == 1
        assert result["jobs"][0]["title"] == "Backend Engineer"
        mock_jobs_dao.search.assert_called_once()


@pytest.mark.asyncio
async def test_bulk_upsert():
    """Verifies multiple jobs can be upserted in a single call"""
    jobs_data = [
        {
            "company_id": "test-company-id",
            "title": "Job 1",
            "application_url": "https://test.com/jobs/1"
        },
        {
            "company_id": "test-company-id",
            "title": "Job 2",
            "application_url": "https://test.com/jobs/2"
        }
    ]

    mock_jobs = [
        Job(
            id="job-1",
            company_id="test-company-id",
            title="Job 1",
            application_url="https://test.com/jobs/1",
            created_at=datetime.now(),
            updated_at=datetime.now()
        ),
        Job(
            id="job-2",
            company_id="test-company-id",
            title="Job 2",
            application_url="https://test.com/jobs/2",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
    ]

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.bulk_upsert = AsyncMock(return_value=mock_jobs)

        result = await job_repository.bulk_upsert(jobs_data)

        assert result["count"] == 2
        mock_jobs_dao.bulk_upsert.assert_called_once()


@pytest.mark.asyncio
async def test_bulk_upsert_validation():
    """Rejects jobs missing required fields (company_id, title)"""
    # Missing company_id
    with pytest.raises(ValidationException, match="company_id"):
        await job_repository.bulk_upsert([
            {"title": "Job", "application_url": "https://test.com/jobs/1"}
        ])

    # Missing title
    with pytest.raises(ValidationException, match="title"):
        await job_repository.bulk_upsert([
            {"company_id": "test-company-id", "application_url": "https://test.com/jobs/1"}
        ])


@pytest.mark.asyncio
async def test_get_job():
    """Test getting job by ID"""
    mock_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Test Job",
        application_url="https://test.com/jobs/1",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.get_by_id = AsyncMock(return_value=mock_job)

        job = await job_repository.get("test-job-id")

        assert job["title"] == "Test Job"
        assert job["id"] == "test-job-id"
        mock_jobs_dao.get_by_id.assert_called_once_with("test-job-id")


@pytest.mark.asyncio
async def test_deactivate_job():
    """Test deactivating a job"""
    mock_deactivated_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Test Job",
        application_url="https://test.com/jobs/1",
        is_active=False,
        deactivated_at=datetime.now(),
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
        mock_jobs_dao.deactivate = AsyncMock(return_value=mock_deactivated_job)

        deactivated = await job_repository.deactivate("test-job-id")

        assert deactivated["is_active"] is False
        assert deactivated["deactivated_at"] is not None
        mock_jobs_dao.deactivate.assert_called_once_with("test-job-id")
