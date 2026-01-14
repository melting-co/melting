"""Module tests for JobActivitiesDAO"""
import pytest
from melting.core.dao import companies_dao, jobs_dao
from melting.core.dao.job_activities_dao import job_activities_dao


@pytest.fixture
async def test_company(clean_database):
    """Create a test company for job association"""
    company = await companies_dao.create({
        "name": "Activity Test Company",
        "website": "https://activityco.com"
    })
    return company


@pytest.fixture
async def test_job(test_company):
    """Create a test job"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Software Engineer",
        "application_url": "https://activityco.com/jobs/1",
    })
    return job


@pytest.mark.asyncio
async def test_create_activity(test_job, test_user):
    """Test creating a job activity"""
    activity = await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="status_change",
        details={"from": "interested", "to": "applied"},
    )

    assert activity.id is not None
    assert activity.user_id == test_user.id
    assert activity.job_id == test_job.id
    assert activity.activity_type == "status_change"
    assert activity.details["from"] == "interested"
    assert activity.details["to"] == "applied"
    assert activity.created_at is not None


@pytest.mark.asyncio
async def test_create_activity_without_details(test_job, test_user):
    """Test creating an activity without details"""
    activity = await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="applied",
    )

    assert activity.activity_type == "applied"
    assert activity.details is None


@pytest.mark.asyncio
async def test_get_activities_for_job(test_job, test_user):
    """Test retrieving activities for a job, newest first"""
    # Create multiple activities
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="added_from_hunt",
    )
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="status_change",
        details={"from": "interested", "to": "applied"},
    )
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="interview_scheduled",
        details={"datetime": "2026-01-15T10:00:00", "type": "phone"},
    )

    activities = await job_activities_dao.get_activities_for_job(
        test_user.id, test_job.id
    )

    assert len(activities) == 3
    # Newest first
    assert activities[0].activity_type == "interview_scheduled"
    assert activities[2].activity_type == "added_from_hunt"


@pytest.mark.asyncio
async def test_get_activities_for_job_limit(test_job, test_user):
    """Test limiting returned activities"""
    for i in range(5):
        await job_activities_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note_added",
            details={"note": f"Note {i}"},
        )

    activities = await job_activities_dao.get_activities_for_job(
        test_user.id, test_job.id, limit=2
    )

    assert len(activities) == 2


@pytest.mark.asyncio
async def test_get_recent_activities_for_user(test_job, test_company, test_user):
    """Test retrieving recent activities with job details"""
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="applied",
    )

    activities = await job_activities_dao.get_recent_activities_for_user(test_user.id)

    assert len(activities) == 1
    assert activities[0]["job_title"] == "Software Engineer"
    assert activities[0]["company_name"] == "Activity Test Company"
    assert activities[0]["company_id"] == test_company.id


@pytest.mark.asyncio
async def test_get_activities_by_type(test_job, test_user):
    """Test filtering activities by type"""
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="applied",
    )
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="interview_scheduled",
        details={"datetime": "2026-01-15T10:00:00"},
    )
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="interview_scheduled",
        details={"datetime": "2026-01-20T14:00:00"},
    )

    interviews = await job_activities_dao.get_activities_by_type(
        test_user.id, "interview_scheduled"
    )

    assert len(interviews) == 2
    for activity in interviews:
        assert activity.activity_type == "interview_scheduled"


@pytest.mark.asyncio
async def test_delete_activities_for_job(test_job, test_user):
    """Test deleting all activities for a job"""
    # Create some activities
    for _ in range(3):
        await job_activities_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note_added",
        )

    deleted_count = await job_activities_dao.delete_activities_for_job(
        test_user.id, test_job.id
    )

    assert deleted_count == 3

    remaining = await job_activities_dao.get_activities_for_job(
        test_user.id, test_job.id
    )
    assert len(remaining) == 0


@pytest.mark.asyncio
async def test_count_activities_by_type(test_job, test_user):
    """Test counting activities by type"""
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="applied",
    )
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="interview_scheduled",
    )
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="interview_scheduled",
    )
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="note_added",
    )

    counts = await job_activities_dao.count_activities_by_type(test_user.id)

    assert counts["applied"] == 1
    assert counts["interview_scheduled"] == 2
    assert counts["note_added"] == 1


@pytest.mark.asyncio
async def test_activities_isolated_by_user(test_job, test_user, clean_database):
    """Test that activities are isolated per user"""
    from melting.core.auth.auth_utils import generate_password_hash
    from melting.core.dao import users_dao

    # Create another user
    other_user = await users_dao.create({
        "username": "otheruser",
        "email": "other@test.com",
        "password_hash": generate_password_hash("Password123!"),
    })

    # Create activities for both users
    await job_activities_dao.create_activity(
        user_id=test_user.id,
        job_id=test_job.id,
        activity_type="applied",
    )
    await job_activities_dao.create_activity(
        user_id=other_user.id,
        job_id=test_job.id,
        activity_type="note_added",
    )

    # Each user should only see their own activities
    user1_activities = await job_activities_dao.get_activities_for_job(
        test_user.id, test_job.id
    )
    user2_activities = await job_activities_dao.get_activities_for_job(
        other_user.id, test_job.id
    )

    assert len(user1_activities) == 1
    assert user1_activities[0].activity_type == "applied"

    assert len(user2_activities) == 1
    assert user2_activities[0].activity_type == "note_added"
