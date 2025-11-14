"""Module tests for ScrapingQueueDAO"""
import pytest
from melting.core.dao import scraping_queue_dao, companies_dao


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com",
        "domain": "test.com"
    })
    return company


@pytest.mark.asyncio
async def test_enqueue_job(test_company):
    """Test enqueueing a scraping job"""
    job = await scraping_queue_dao.enqueue(
        company_id=test_company.id,
        priority=1
    )

    assert job is not None
    assert str(job["company_id"]) == test_company.id
    assert job["priority"] == 1
    assert job["status"] == "pending"
    assert job["attempts"] == 0
    assert job["max_attempts"] == 3


@pytest.mark.asyncio
async def test_dequeue_job(test_company):
    """Test dequeuing a scraping job"""
    # Enqueue two jobs with different priorities
    await scraping_queue_dao.enqueue(test_company.id, priority=2)

    company2 = await companies_dao.create({
        "name": "Test Company 2",
        "website": "https://test2.com",
        "domain": "test2.com"
    })
    await scraping_queue_dao.enqueue(company2.id, priority=1)

    # Dequeue should return highest priority (lowest number)
    job = await scraping_queue_dao.dequeue()
    assert job is not None
    assert job["priority"] == 1
    assert str(job["company_id"]) == company2.id


@pytest.mark.asyncio
async def test_mark_in_progress(test_company):
    """Test marking job as in progress"""
    job = await scraping_queue_dao.enqueue(test_company.id)

    await scraping_queue_dao.mark_in_progress(job["id"])

    # Verify status updated
    status = await scraping_queue_dao.get_status(test_company.id)
    assert status["status"] == "in_progress"
    assert status["attempts"] == 1
    assert status["started_at"] is not None


@pytest.mark.asyncio
async def test_mark_completed(test_company):
    """Test marking job as completed"""
    job = await scraping_queue_dao.enqueue(test_company.id)
    await scraping_queue_dao.mark_in_progress(job["id"])

    await scraping_queue_dao.mark_completed(
        job_id=job["id"],
        jobs_found=15,
        scraper_used="greenhouse"
    )

    # Verify completion
    status = await scraping_queue_dao.get_status(test_company.id)
    assert status["status"] == "completed"
    assert status["jobs_found"] == 15
    assert status["scraper_used"] == "greenhouse"
    assert status["completed_at"] is not None


@pytest.mark.asyncio
async def test_mark_failed(test_company):
    """Test marking job as failed"""
    job = await scraping_queue_dao.enqueue(test_company.id)
    await scraping_queue_dao.mark_in_progress(job["id"])

    error_msg = "Network timeout"
    await scraping_queue_dao.mark_failed(job["id"], error_msg)

    # Verify failure
    status = await scraping_queue_dao.get_status(test_company.id)
    assert status["status"] == "failed"
    assert status["error_message"] == error_msg
    assert status["completed_at"] is not None


@pytest.mark.asyncio
async def test_get_pending_count(test_company, clean_database):
    """Test getting pending job count"""
    # Initially no pending jobs
    count = await scraping_queue_dao.get_pending_count()
    assert count == 0

    # Enqueue 3 jobs
    await scraping_queue_dao.enqueue(test_company.id, priority=1)

    company2 = await companies_dao.create({
        "name": "Test Company 2",
        "website": "https://test2.com"
    })
    await scraping_queue_dao.enqueue(company2.id, priority=2)

    company3 = await companies_dao.create({
        "name": "Test Company 3",
        "website": "https://test3.com"
    })
    await scraping_queue_dao.enqueue(company3.id, priority=3)

    # Should have 3 pending
    count = await scraping_queue_dao.get_pending_count()
    assert count == 3

    # Mark one as completed
    job = await scraping_queue_dao.dequeue()
    await scraping_queue_dao.mark_in_progress(job["id"])
    await scraping_queue_dao.mark_completed(job["id"], 10, "lever")

    # Should have 2 pending now
    count = await scraping_queue_dao.get_pending_count()
    assert count == 2


@pytest.mark.asyncio
async def test_get_status_returns_latest(test_company):
    """Test that get_status returns the latest job for a company"""
    # Enqueue and complete first job
    job1 = await scraping_queue_dao.enqueue(test_company.id, priority=1)
    await scraping_queue_dao.mark_in_progress(job1["id"])
    await scraping_queue_dao.mark_completed(job1["id"], 5, "greenhouse")

    # Enqueue second job
    job2 = await scraping_queue_dao.enqueue(test_company.id, priority=2)

    # get_status should return the latest (job2)
    status = await scraping_queue_dao.get_status(test_company.id)
    assert status["id"] == job2["id"]
    assert status["status"] == "pending"
    assert status["priority"] == 2


@pytest.mark.asyncio
async def test_cleanup_old_jobs(test_company):
    """Test cleanup of old completed/failed jobs"""
    # Note: This test can't actually test the time-based cleanup
    # without mocking timestamps, but we can test the method runs
    count = await scraping_queue_dao.cleanup_old_jobs(days=30)
    assert count >= 0  # Should not error
