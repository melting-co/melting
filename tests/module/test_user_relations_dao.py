"""Module tests for UserRelationsDAO"""
import pytest
from datetime import datetime, timedelta
from melting.core.dao import user_relations_dao, companies_dao, jobs_dao, contacts_dao, users_dao
from melting.core.auth.auth_utils import generate_password_hash


@pytest.fixture
async def test_user(clean_database):
    """Create a test user"""
    user = await users_dao.create({
        "username": "moduleuser",
        "email": "module@example.com",
        "password_hash": generate_password_hash("testpass123")
    })
    return user


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })
    return company


@pytest.fixture
async def test_job(test_company):
    """Create a test job"""
    job = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Backend Engineer",
        "application_url": "https://test.com/jobs/1"
    })
    return job


@pytest.fixture
async def test_contact(test_company):
    """Create a test contact"""
    contact = await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com",
        "company_id": test_company.id
    })
    return contact


# ============================================
# USER-COMPANY TRACKING TESTS
# ============================================

@pytest.mark.asyncio
async def test_track_company(test_user, test_company):
    """Test tracking a company"""
    result = await user_relations_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id,
        status="interested",
        notes="Great startup"
    )

    assert result["user_id"] == test_user.id
    assert result["company_id"] == test_company.id
    assert result["status"] == "interested"
    assert result["notes"] == "Great startup"
    assert result["created_at"] is not None


@pytest.mark.asyncio
async def test_track_company_upsert(test_user, test_company):
    """Test that tracking same company again updates it (UPSERT)"""
    # First track
    result1 = await user_relations_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id,
        status="interested",
        notes="Initial note"
    )

    # Track again with different status
    result2 = await user_relations_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id,
        status="researching",
        notes="Updated note"
    )

    assert result2["status"] == "researching"
    assert result2["notes"] == "Updated note"
    # Should be same relationship (updated, not new)
    assert result1["user_id"] == result2["user_id"]
    assert result1["company_id"] == result2["company_id"]


@pytest.mark.asyncio
async def test_untrack_company(test_user, test_company):
    """Test untracking a company"""
    # Track first
    await user_relations_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id
    )

    # Untrack
    result = await user_relations_dao.untrack_company(test_user.id, test_company.id)
    assert result is True

    # Verify it's gone
    tracking = await user_relations_dao.get_company_tracking(test_user.id, test_company.id)
    assert tracking is None


@pytest.mark.asyncio
async def test_untrack_company_not_tracked(test_user, test_company):
    """Test untracking a company that isn't tracked returns False"""
    result = await user_relations_dao.untrack_company(test_user.id, test_company.id)
    assert result is False


@pytest.mark.asyncio
async def test_update_company_tracking(test_user, test_company):
    """Test updating company tracking status"""
    # Track first
    await user_relations_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id,
        status="interested",
        notes="Initial"
    )

    # Update status only
    updated = await user_relations_dao.update_company_tracking(
        user_id=test_user.id,
        company_id=test_company.id,
        status="researching"
    )

    assert updated["status"] == "researching"
    assert updated["notes"] == "Initial"  # Unchanged


@pytest.mark.asyncio
async def test_update_company_tracking_notes(test_user, test_company):
    """Test updating company tracking notes"""
    # Track first
    await user_relations_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id,
        status="interested"
    )

    # Update notes only
    updated = await user_relations_dao.update_company_tracking(
        user_id=test_user.id,
        company_id=test_company.id,
        notes="Added some notes"
    )

    assert updated["status"] == "interested"  # Unchanged
    assert updated["notes"] == "Added some notes"


@pytest.mark.asyncio
async def test_get_user_companies(test_user):
    """Test getting all companies user is tracking"""
    # Create multiple companies
    company1 = await companies_dao.create({"name": "Company 1", "website": "https://c1.com"})
    company2 = await companies_dao.create({"name": "Company 2", "website": "https://c2.com"})
    company3 = await companies_dao.create({"name": "Company 3", "website": "https://c3.com"})

    # Track them
    await user_relations_dao.track_company(test_user.id, company1.id, status="interested")
    await user_relations_dao.track_company(test_user.id, company2.id, status="researching")
    await user_relations_dao.track_company(test_user.id, company3.id, status="interested")

    # Get all tracked companies
    companies = await user_relations_dao.get_user_companies(test_user.id)

    assert len(companies) == 3
    company_ids = [c["id"] for c in companies]
    assert company1.id in company_ids
    assert company2.id in company_ids
    assert company3.id in company_ids


@pytest.mark.asyncio
async def test_get_user_companies_filtered_by_status(test_user):
    """Test getting companies filtered by status"""
    # Create companies
    company1 = await companies_dao.create({"name": "Company 1", "website": "https://c1.com"})
    company2 = await companies_dao.create({"name": "Company 2", "website": "https://c2.com"})
    company3 = await companies_dao.create({"name": "Company 3", "website": "https://c3.com"})

    # Track with different statuses
    await user_relations_dao.track_company(test_user.id, company1.id, status="interested")
    await user_relations_dao.track_company(test_user.id, company2.id, status="researching")
    await user_relations_dao.track_company(test_user.id, company3.id, status="interested")

    # Get only "interested" companies
    interested = await user_relations_dao.get_user_companies(test_user.id, status="interested")

    assert len(interested) == 2
    for c in interested:
        assert c["status"] == "interested"


@pytest.mark.asyncio
async def test_get_company_tracking(test_user, test_company):
    """Test getting specific company tracking relationship"""
    await user_relations_dao.track_company(
        user_id=test_user.id,
        company_id=test_company.id,
        status="researching",
        notes="Looking into them"
    )

    tracking = await user_relations_dao.get_company_tracking(test_user.id, test_company.id)

    assert tracking is not None
    assert tracking["user_id"] == test_user.id
    assert tracking["company_id"] == test_company.id
    assert tracking["status"] == "researching"
    assert tracking["notes"] == "Looking into them"


@pytest.mark.asyncio
async def test_is_tracking_company(test_user, test_company):
    """Test checking if user is tracking a company"""
    # Not tracking yet
    is_tracking = await user_relations_dao.is_tracking_company(test_user.id, test_company.id)
    assert is_tracking is False

    # Track it
    await user_relations_dao.track_company(test_user.id, test_company.id)

    # Now tracking
    is_tracking = await user_relations_dao.is_tracking_company(test_user.id, test_company.id)
    assert is_tracking is True


# ============================================
# USER-JOB TRACKING TESTS
# ============================================

@pytest.mark.asyncio
async def test_track_job(test_user, test_job):
    """Test tracking a job"""
    result = await user_relations_dao.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="interested",
        notes="Great opportunity"
    )

    assert result["user_id"] == test_user.id
    assert result["job_id"] == test_job.id
    assert result["status"] == "interested"
    assert result["notes"] == "Great opportunity"
    assert result["applied_at"] is None


@pytest.mark.asyncio
async def test_track_job_with_applied_at(test_user, test_job):
    """Test tracking a job with applied_at timestamp"""
    applied_time = datetime.now()

    result = await user_relations_dao.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="applied",
        applied_at=applied_time
    )

    assert result["status"] == "applied"
    assert result["applied_at"] is not None


@pytest.mark.asyncio
async def test_track_job_upsert(test_user, test_job):
    """Test that tracking same job again updates it (UPSERT)"""
    # First track
    result1 = await user_relations_dao.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="interested"
    )

    # Track again with different status
    result2 = await user_relations_dao.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="applied",
        applied_at=datetime.now()
    )

    assert result2["status"] == "applied"
    assert result2["applied_at"] is not None


@pytest.mark.asyncio
async def test_untrack_job(test_user, test_job):
    """Test untracking a job"""
    # Track first
    await user_relations_dao.track_job(test_user.id, test_job.id)

    # Untrack
    result = await user_relations_dao.untrack_job(test_user.id, test_job.id)
    assert result is True

    # Verify it's gone
    tracking = await user_relations_dao.get_job_tracking(test_user.id, test_job.id)
    assert tracking is None


@pytest.mark.asyncio
async def test_update_job_tracking(test_user, test_job):
    """Test updating job tracking status"""
    # Track first
    await user_relations_dao.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="interested"
    )

    # Update to applied
    updated = await user_relations_dao.update_job_tracking(
        user_id=test_user.id,
        job_id=test_job.id,
        status="applied",
        applied_at=datetime.now()
    )

    assert updated["status"] == "applied"
    assert updated["applied_at"] is not None


@pytest.mark.asyncio
async def test_get_user_jobs(test_user, test_company):
    """Test getting all jobs user is tracking"""
    # Create multiple jobs
    job1 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 1",
        "application_url": "https://test.com/jobs/1"
    })
    job2 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 2",
        "application_url": "https://test.com/jobs/2"
    })
    job3 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 3",
        "application_url": "https://test.com/jobs/3"
    })

    # Track them
    await user_relations_dao.track_job(test_user.id, job1.id, status="interested")
    await user_relations_dao.track_job(test_user.id, job2.id, status="applied")
    await user_relations_dao.track_job(test_user.id, job3.id, status="interested")

    # Get all tracked jobs
    jobs = await user_relations_dao.get_user_jobs(test_user.id)

    assert len(jobs) == 3
    job_ids = [j["job_id"] for j in jobs]
    assert job1.id in job_ids
    assert job2.id in job_ids
    assert job3.id in job_ids


@pytest.mark.asyncio
async def test_get_user_jobs_filtered_by_status(test_user, test_company):
    """Test getting jobs filtered by status"""
    # Create jobs
    job1 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 1",
        "application_url": "https://test.com/jobs/1"
    })
    job2 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 2",
        "application_url": "https://test.com/jobs/2"
    })
    job3 = await jobs_dao.create({
        "company_id": test_company.id,
        "title": "Job 3",
        "application_url": "https://test.com/jobs/3"
    })

    # Track with different statuses
    await user_relations_dao.track_job(test_user.id, job1.id, status="interested")
    await user_relations_dao.track_job(test_user.id, job2.id, status="applied")
    await user_relations_dao.track_job(test_user.id, job3.id, status="interested")

    # Get only "applied" jobs
    applied = await user_relations_dao.get_user_jobs(test_user.id, status="applied")

    assert len(applied) == 1
    assert applied[0]["status"] == "applied"
    assert applied[0]["job_id"] == job2.id


@pytest.mark.asyncio
async def test_is_tracking_job(test_user, test_job):
    """Test checking if user is tracking a job"""
    # Not tracking yet
    is_tracking = await user_relations_dao.is_tracking_job(test_user.id, test_job.id)
    assert is_tracking is False

    # Track it
    await user_relations_dao.track_job(test_user.id, test_job.id)

    # Now tracking
    is_tracking = await user_relations_dao.is_tracking_job(test_user.id, test_job.id)
    assert is_tracking is True


# ============================================
# USER-CONTACT TRACKING TESTS
# ============================================

@pytest.mark.asyncio
async def test_track_contact(test_user, test_contact):
    """Test tracking a contact"""
    result = await user_relations_dao.track_contact(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        status="researching",
        notes="Potential lead"
    )

    assert result["user_id"] == test_user.id
    assert result["contact_id"] == test_contact["id"]
    assert result["status"] == "researching"
    assert result["notes"] == "Potential lead"
    assert result["last_activity_date"] is None
    assert result["next_followup_date"] is None


@pytest.mark.asyncio
async def test_track_contact_with_dates(test_user, test_contact):
    """Test tracking a contact with dates"""
    last_activity = datetime.now() - timedelta(days=1)
    next_followup = datetime.now() + timedelta(days=7)

    result = await user_relations_dao.track_contact(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        status="waiting_for_response",
        last_activity_date=last_activity,
        next_followup_date=next_followup
    )

    assert result["status"] == "waiting_for_response"
    assert result["last_activity_date"] is not None
    assert result["next_followup_date"] is not None


@pytest.mark.asyncio
async def test_track_contact_upsert(test_user, test_contact):
    """Test that tracking same contact again updates it (UPSERT)"""
    # First track
    result1 = await user_relations_dao.track_contact(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        status="researching"
    )

    # Track again with different status
    result2 = await user_relations_dao.track_contact(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        status="waiting_for_response",
        last_activity_date=datetime.now()
    )

    assert result2["status"] == "waiting_for_response"
    assert result2["last_activity_date"] is not None


@pytest.mark.asyncio
async def test_untrack_contact(test_user, test_contact):
    """Test untracking a contact"""
    # Track first
    await user_relations_dao.track_contact(test_user.id, test_contact["id"])

    # Untrack
    result = await user_relations_dao.untrack_contact(test_user.id, test_contact["id"])
    assert result is True

    # Verify it's gone
    tracking = await user_relations_dao.get_contact_tracking(test_user.id, test_contact["id"])
    assert tracking is None


@pytest.mark.asyncio
async def test_update_contact_tracking(test_user, test_contact):
    """Test updating contact tracking status"""
    # Track first
    await user_relations_dao.track_contact(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        status="researching"
    )

    # Update status
    updated = await user_relations_dao.update_contact_tracking(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        status="waiting_for_response",
        last_activity_date=datetime.now()
    )

    assert updated["status"] == "waiting_for_response"
    assert updated["last_activity_date"] is not None


@pytest.mark.asyncio
async def test_update_contact_tracking_followup_date(test_user, test_contact):
    """Test updating contact tracking with followup date"""
    # Track first
    await user_relations_dao.track_contact(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        status="waiting_for_response"
    )

    # Schedule followup
    followup_date = datetime.now() + timedelta(days=7)
    updated = await user_relations_dao.update_contact_tracking(
        user_id=test_user.id,
        contact_id=test_contact["id"],
        next_followup_date=followup_date,
        notes="Follow up next week"
    )

    assert updated["next_followup_date"] is not None
    assert updated["notes"] == "Follow up next week"


@pytest.mark.asyncio
async def test_get_user_contacts(test_user, test_company):
    """Test getting all contacts user is tracking"""
    # Create multiple contacts
    contact1 = await contacts_dao.create_contact({
        "first_name": "Contact",
        "last_name": "One",
        "company_id": test_company.id
    })
    contact2 = await contacts_dao.create_contact({
        "first_name": "Contact",
        "last_name": "Two",
        "company_id": test_company.id
    })
    contact3 = await contacts_dao.create_contact({
        "first_name": "Contact",
        "last_name": "Three",
        "company_id": test_company.id
    })

    # Track them
    await user_relations_dao.track_contact(test_user.id, contact1["id"], status="researching")
    await user_relations_dao.track_contact(test_user.id, contact2["id"], status="waiting_for_response")
    await user_relations_dao.track_contact(test_user.id, contact3["id"], status="researching")

    # Get all tracked contacts
    contacts = await user_relations_dao.get_user_contacts(test_user.id)

    assert len(contacts) == 3
    contact_ids = [c["contact_id"] for c in contacts]
    assert contact1["id"] in contact_ids
    assert contact2["id"] in contact_ids
    assert contact3["id"] in contact_ids


@pytest.mark.asyncio
async def test_get_user_contacts_filtered_by_status(test_user, test_company):
    """Test getting contacts filtered by status"""
    # Create contacts
    contact1 = await contacts_dao.create_contact({
        "first_name": "Contact",
        "last_name": "One",
        "company_id": test_company.id
    })
    contact2 = await contacts_dao.create_contact({
        "first_name": "Contact",
        "last_name": "Two",
        "company_id": test_company.id
    })
    contact3 = await contacts_dao.create_contact({
        "first_name": "Contact",
        "last_name": "Three",
        "company_id": test_company.id
    })

    # Track with different statuses
    await user_relations_dao.track_contact(test_user.id, contact1["id"], status="researching")
    await user_relations_dao.track_contact(test_user.id, contact2["id"], status="lead")
    await user_relations_dao.track_contact(test_user.id, contact3["id"], status="researching")

    # Get only "researching" contacts
    researching = await user_relations_dao.get_user_contacts(test_user.id, status="researching")

    assert len(researching) == 2
    for c in researching:
        assert c["status"] == "researching"


@pytest.mark.asyncio
async def test_is_tracking_contact(test_user, test_contact):
    """Test checking if user is tracking a contact"""
    # Not tracking yet
    is_tracking = await user_relations_dao.is_tracking_contact(test_user.id, test_contact["id"])
    assert is_tracking is False

    # Track it
    await user_relations_dao.track_contact(test_user.id, test_contact["id"])

    # Now tracking
    is_tracking = await user_relations_dao.is_tracking_contact(test_user.id, test_contact["id"])
    assert is_tracking is True


@pytest.mark.asyncio
async def test_get_contacts_needing_followup(test_user, test_company):
    """Test getting contacts with upcoming followup dates"""
    # Create contacts
    contact1 = await contacts_dao.create_contact({
        "first_name": "Past",
        "last_name": "Followup",
        "company_id": test_company.id
    })
    contact2 = await contacts_dao.create_contact({
        "first_name": "Soon",
        "last_name": "Followup",
        "company_id": test_company.id
    })
    contact3 = await contacts_dao.create_contact({
        "first_name": "Future",
        "last_name": "Followup",
        "company_id": test_company.id
    })
    contact4 = await contacts_dao.create_contact({
        "first_name": "No",
        "last_name": "Followup",
        "company_id": test_company.id
    })

    # Track with different followup dates
    # Use large time differences to avoid timezone edge cases
    past_date = datetime.now() - timedelta(days=7)  # Overdue (1 week ago)
    soon_date = datetime.now() + timedelta(days=1)  # Due tomorrow (not yet due)
    future_date = datetime.now() + timedelta(days=30)  # Far future

    await user_relations_dao.track_contact(
        test_user.id, contact1["id"],
        status="waiting_for_response",
        next_followup_date=past_date
    )
    await user_relations_dao.track_contact(
        test_user.id, contact2["id"],
        status="waiting_for_response",
        next_followup_date=soon_date
    )
    await user_relations_dao.track_contact(
        test_user.id, contact3["id"],
        status="waiting_for_response",
        next_followup_date=future_date
    )
    await user_relations_dao.track_contact(
        test_user.id, contact4["id"],
        status="waiting_for_response"
        # No followup date
    )

    # Get contacts needing followup (default: before NOW)
    needing_followup = await user_relations_dao.get_contacts_needing_followup(test_user.id)

    # Should only get contact1 (overdue)
    assert len(needing_followup) == 1
    assert needing_followup[0]["contact_id"] == contact1["id"]


@pytest.mark.asyncio
async def test_get_contacts_needing_followup_with_future_date(test_user, test_company):
    """Test getting contacts with followup dates before a future date"""
    # Create contacts
    contact1 = await contacts_dao.create_contact({
        "first_name": "Past",
        "last_name": "Contact",
        "company_id": test_company.id
    })
    contact2 = await contacts_dao.create_contact({
        "first_name": "Soon",
        "last_name": "Contact",
        "company_id": test_company.id
    })
    contact3 = await contacts_dao.create_contact({
        "first_name": "Future",
        "last_name": "Contact",
        "company_id": test_company.id
    })

    # Track with different followup dates
    past_date = datetime.now() - timedelta(days=1)
    soon_date = datetime.now() + timedelta(days=5)
    future_date = datetime.now() + timedelta(days=30)

    await user_relations_dao.track_contact(
        test_user.id, contact1["id"],
        next_followup_date=past_date
    )
    await user_relations_dao.track_contact(
        test_user.id, contact2["id"],
        next_followup_date=soon_date
    )
    await user_relations_dao.track_contact(
        test_user.id, contact3["id"],
        next_followup_date=future_date
    )

    # Get contacts needing followup within next 7 days
    before_date = datetime.now() + timedelta(days=7)
    needing_followup = await user_relations_dao.get_contacts_needing_followup(
        test_user.id,
        before_date=before_date
    )

    # Should get contact1 (overdue) and contact2 (within 7 days)
    assert len(needing_followup) == 2
    contact_ids = [c["contact_id"] for c in needing_followup]
    assert contact1["id"] in contact_ids
    assert contact2["id"] in contact_ids
