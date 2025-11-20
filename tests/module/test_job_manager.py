"""Module tests for JobManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.jobs import job_manager
from melting.core.dao.models import Job, Company
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_create_job():
    """Test creating a job via manager"""
    # Mock company
    mock_company = Company(
        id="test-company-id",
        name="Test Company",
        website="https://test.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    # Mock job that will be created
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
            # Setup mocks
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.create = AsyncMock(return_value=mock_job)

            # Call manager
            job = await job_manager.create_job(
                company_id="test-company-id",
                title="Software Engineer",
                application_url="https://test.com/jobs/1",
                location="Remote",
                role_type="Backend"
            )

            # Assertions
            assert job["title"] == "Software Engineer"
            assert job["company_id"] == "test-company-id"

            # Verify DAO was called
            mock_companies_dao.get_by_id.assert_called_once_with("test-company-id")
            mock_jobs_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_create_job_validation():
    """Test job creation validation"""
    # Mock company (for context)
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
            await job_manager.create_job(
                company_id="test-company-id",
                title="",
                application_url="https://test.com/jobs/1"
            )

        # Missing URL
        with pytest.raises(ValidationException, match="Application URL is required"):
            await job_manager.create_job(
                company_id="test-company-id",
                title="Engineer",
                application_url=""
            )


@pytest.mark.asyncio
async def test_create_job_invalid_company():
    """Test creating job with invalid company ID"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        # Mock get_by_id to return None (company not found)
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Invalid company ID"):
            await job_manager.create_job(
                company_id="00000000-0000-0000-0000-000000000000",
                title="Engineer",
                application_url="https://test.com/jobs/1"
            )

        mock_companies_dao.get_by_id.assert_called_once()


@pytest.mark.asyncio
async def test_search_jobs():
    """Test searching jobs"""
    # Mock job search results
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
        # Mock search to return list of jobs
        mock_jobs_dao.search = AsyncMock(return_value=mock_jobs)

        # Search
        result = await job_manager.search_jobs(role_type="Backend")

        assert result["count"] == 1
        assert result["jobs"][0]["title"] == "Backend Engineer"

        # Verify DAO was called
        mock_jobs_dao.search.assert_called_once()


@pytest.mark.asyncio
async def test_bulk_upsert():
    """Test bulk upsert via manager"""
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

    # Mock jobs that will be returned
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
        # Mock bulk_upsert to return list of jobs
        mock_jobs_dao.bulk_upsert = AsyncMock(return_value=mock_jobs)

        result = await job_manager.bulk_upsert_jobs(jobs_data)

        assert result["count"] == 2

        # Verify DAO was called
        mock_jobs_dao.bulk_upsert.assert_called_once()


@pytest.mark.asyncio
async def test_bulk_upsert_validation():
    """Test bulk upsert validation"""
    # Missing company_id - validation happens before DAO call
    with pytest.raises(ValidationException, match="company_id"):
        await job_manager.bulk_upsert_jobs([
            {"title": "Job", "application_url": "https://test.com/jobs/1"}
        ])

    # Missing title
    with pytest.raises(ValidationException, match="title"):
        await job_manager.bulk_upsert_jobs([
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

        job = await job_manager.get_job("test-job-id")

        assert job["title"] == "Test Job"
        assert job["id"] == "test-job-id"

        # Verify DAO was called
        mock_jobs_dao.get_by_id.assert_called_once_with("test-job-id")


@pytest.mark.asyncio
async def test_deactivate_job():
    """Test deactivating a job"""
    # Mock active job
    mock_active_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Test Job",
        application_url="https://test.com/jobs/1",
        is_active=True,
        deactivated_at=None,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    # Mock deactivated job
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
        mock_jobs_dao.get_by_id = AsyncMock(return_value=mock_active_job)
        mock_jobs_dao.deactivate = AsyncMock(return_value=mock_deactivated_job)

        deactivated = await job_manager.deactivate_job("test-job-id")

        assert deactivated["is_active"] is False
        assert deactivated["deactivated_at"] is not None

        # Verify DAO was called
        mock_jobs_dao.deactivate.assert_called_once_with("test-job-id")
