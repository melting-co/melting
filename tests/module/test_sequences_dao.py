"""Module tests for SequencesDAO"""
from datetime import datetime, timezone
import pytest
from melting.core.dao import companies_dao
from melting.core.dao.sequences_dao import sequences_dao


@pytest.fixture
async def test_company(clean_database):
    """Create a test company for sequence association"""
    company = await companies_dao.create({
        "name": "Pursuit Test Company",
        "website": "https://pursuitco.com"
    })
    return company


@pytest.fixture
async def test_sequence(test_company, test_user):
    """Create a test sequence"""
    steps = [
        {"step_number": 1, "delay_days": 0, "email_type": "initial", "use_personalization": True},
        {"step_number": 2, "delay_days": 3, "email_type": "followup_1", "use_personalization": True},
    ]
    sequence = await sequences_dao.create_sequence(
        user_id=test_user.id,
        company_id=test_company.id,
        name="Test Outreach",
        template_type="standard_outreach",
        personalization_level="light",
        steps=steps,
    )
    return sequence


@pytest.mark.asyncio
async def test_create_sequence(test_company, test_user):
    """Test creating a sequence with steps"""
    steps = [
        {"step_number": 1, "delay_days": 0, "email_type": "initial", "use_personalization": True},
    ]
    sequence = await sequences_dao.create_sequence(
        user_id=test_user.id,
        company_id=test_company.id,
        name="Cold Outreach",
        template_type="standard_outreach",
        personalization_level="full",
        steps=steps,
    )

    assert sequence.id is not None
    assert sequence.user_id == test_user.id
    assert sequence.company_id == test_company.id
    assert sequence.name == "Cold Outreach"
    assert sequence.template_type == "standard_outreach"
    assert sequence.personalization_level == "full"
    assert sequence.status == "draft"
    assert len(sequence.steps) == 1
    assert sequence.steps[0].step_number == 1
    assert sequence.enrolled_count == 0


@pytest.mark.asyncio
async def test_get_sequence_by_id(test_sequence):
    """Test retrieving a sequence by ID"""
    sequence = await sequences_dao.get_sequence_by_id(test_sequence.id)

    assert sequence is not None
    assert sequence.id == test_sequence.id
    assert sequence.name == "Test Outreach"


@pytest.mark.asyncio
async def test_get_sequence_by_id_not_found(clean_database):
    """Test retrieving non-existent sequence returns None"""
    from uuid import uuid4
    sequence = await sequences_dao.get_sequence_by_id(str(uuid4()))
    assert sequence is None


@pytest.mark.asyncio
async def test_get_sequence_for_company(test_sequence, test_company, test_user):
    """Test retrieving sequence by user+company"""
    sequence = await sequences_dao.get_sequence_for_company(test_user.id, test_company.id)

    assert sequence is not None
    assert sequence.id == test_sequence.id


@pytest.mark.asyncio
async def test_update_sequence_status(test_sequence):
    """Test updating sequence status"""
    updated = await sequences_dao.update_sequence_status(test_sequence.id, "active")

    assert updated.status == "active"
    assert updated.id == test_sequence.id


@pytest.mark.asyncio
async def test_update_sequence_steps(test_sequence):
    """Test replacing sequence steps"""
    new_steps = [
        {"step_number": 1, "delay_days": 0, "email_type": "initial", "use_personalization": False},
        {"step_number": 2, "delay_days": 2, "email_type": "followup_1", "use_personalization": False},
        {"step_number": 3, "delay_days": 5, "email_type": "final", "use_personalization": False},
    ]
    updated = await sequences_dao.update_sequence_steps(test_sequence.id, new_steps)

    assert len(updated.steps) == 3
    assert updated.steps[2].email_type == "final"


@pytest.mark.asyncio
async def test_delete_sequence(test_sequence):
    """Test deleting a sequence"""
    result = await sequences_dao.delete_sequence(test_sequence.id)
    assert result is True

    deleted = await sequences_dao.get_sequence_by_id(test_sequence.id)
    assert deleted is None


@pytest.mark.asyncio
async def test_increment_enrolled_count(test_sequence):
    """Test incrementing enrolled count stat"""
    await sequences_dao.increment_enrolled_count(test_sequence.id, 2)

    sequence = await sequences_dao.get_sequence_by_id(test_sequence.id)
    assert sequence.enrolled_count == 2


@pytest.mark.asyncio
async def test_get_active_sequences_for_user(test_company, test_user):
    """Test retrieving active sequences for a user"""
    # Create draft sequence
    await sequences_dao.create_sequence(
        user_id=test_user.id,
        company_id=test_company.id,
        name="Draft Sequence",
        template_type="standard_outreach",
        personalization_level="light",
        steps=[],
    )

    # Create another company for active sequence
    company2 = await companies_dao.create({"name": "Company2", "website": "https://c2.com"})

    seq = await sequences_dao.create_sequence(
        user_id=test_user.id,
        company_id=company2.id,
        name="Active Sequence",
        template_type="standard_outreach",
        personalization_level="light",
        steps=[],
    )
    await sequences_dao.update_sequence_status(seq.id, "active")

    active = await sequences_dao.get_active_sequences_for_user(test_user.id)

    assert len(active) == 1
    assert active[0].name == "Active Sequence"


# ============================================
# Enrollment Tests
# ============================================


@pytest.fixture
async def test_contact(test_company):
    """Create a test contact for enrollment"""
    from melting.core.dao import contacts_dao
    contact = await contacts_dao.create_contact({
        "first_name": "Test",
        "last_name": "Contact",
        "email": "test@pursuitco.com",
        "company_id": test_company.id,
    })
    return contact


@pytest.mark.asyncio
async def test_create_enrollment(test_sequence, test_contact):
    """Test enrolling a contact in a sequence"""
    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    assert enrollment.id is not None
    assert enrollment.sequence_id == test_sequence.id
    assert enrollment.contact_id == test_contact["id"]
    assert enrollment.current_step == 1
    assert enrollment.status == "active"


@pytest.mark.asyncio
async def test_get_enrollment_by_id(test_sequence, test_contact):
    """Test retrieving enrollment by ID"""
    created = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    enrollment = await sequences_dao.get_enrollment_by_id(created.id)

    assert enrollment is not None
    assert enrollment.id == created.id


@pytest.mark.asyncio
async def test_get_enrollments_for_sequence(test_sequence, test_company):
    """Test retrieving all enrollments for a sequence"""
    from melting.core.dao import contacts_dao

    # Create multiple contacts and enroll them
    for i in range(3):
        contact = await contacts_dao.create_contact({
            "first_name": f"Contact{i}",
            "last_name": "Test",
            "email": f"contact{i}@pursuitco.com",
            "company_id": test_company.id,
        })
        await sequences_dao.create_enrollment(
            sequence_id=test_sequence.id,
            contact_id=contact["id"],
        )

    enrollments = await sequences_dao.get_enrollments_for_sequence(test_sequence.id)

    assert len(enrollments) == 3


@pytest.mark.asyncio
async def test_update_enrollment_draft(test_sequence, test_contact, test_user):
    """Test linking a draft message to an enrollment"""
    from melting.core.dao.messages_dao import messages_dao

    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    # Create a real draft message to link to enrollment
    draft_message = await messages_dao.create_message({
        "user_id": test_user.id,
        "contact_id": test_contact["id"],
        "company_id": test_sequence.company_id,
        "from_email": "test@example.com",
        "to_email": test_contact["email"],
        "subject": "Hello from Melting",
        "body_text": "I wanted to reach out...",
        "direction": "sent",
        "status": "draft",
    })

    updated = await sequences_dao.update_enrollment_draft(
        enrollment_id=enrollment.id,
        draft_message_id=draft_message.id,
        status="draft_pending",
    )

    assert updated.draft_message_id == draft_message.id
    assert updated.status == "draft_pending"


@pytest.mark.asyncio
async def test_advance_enrollment_step(test_sequence, test_contact):
    """Test advancing enrollment to next step"""
    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    now = datetime.now(timezone.utc)
    next_at = datetime(2026, 1, 10, tzinfo=timezone.utc)

    updated = await sequences_dao.advance_enrollment_step(
        enrollment_id=enrollment.id,
        current_step=2,
        next_step_at=next_at,
        last_sent_at=now,
        original_subject="Re: Hello",
    )

    assert updated.current_step == 2
    assert updated.original_subject == "Re: Hello"
    assert updated.status == "awaiting_response"


@pytest.mark.asyncio
async def test_complete_enrollment(test_sequence, test_contact):
    """Test marking enrollment as exhausted (default) or engaged"""
    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    now = datetime.now(timezone.utc)
    # Default status is "exhausted"
    completed = await sequences_dao.complete_enrollment(enrollment.id, now)

    assert completed.status == "exhausted"
    assert completed.completed_at is not None
    assert completed.next_step_at is None


@pytest.mark.asyncio
async def test_set_enrollment_error(test_sequence, test_contact):
    """Test recording an error on enrollment"""
    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    errored = await sequences_dao.set_enrollment_error(
        enrollment.id, "Email bounced"
    )

    assert errored.status == "error"
    assert errored.error_message == "Email bounced"
    assert errored.error_count == 1


@pytest.mark.asyncio
async def test_delete_enrollment(test_sequence, test_contact):
    """Test deleting an enrollment"""
    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    result = await sequences_dao.delete_enrollment(enrollment.id)
    assert result is True

    deleted = await sequences_dao.get_enrollment_by_id(enrollment.id)
    assert deleted is None


@pytest.mark.asyncio
async def test_count_pending_drafts_for_user(test_sequence, test_contact, test_user):
    """Test counting pending drafts"""
    from melting.core.dao.messages_dao import messages_dao

    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    # Initially no pending drafts
    count = await sequences_dao.count_pending_drafts_for_user(test_user.id)
    assert count == 0

    # Create a real draft message to link to enrollment
    draft_message = await messages_dao.create_message({
        "user_id": test_user.id,
        "contact_id": test_contact["id"],
        "company_id": test_sequence.company_id,
        "from_email": "test@example.com",
        "to_email": test_contact["email"],
        "subject": "Test",
        "body_text": "Body",
        "direction": "sent",
        "status": "draft",
    })

    await sequences_dao.update_enrollment_draft(
        enrollment_id=enrollment.id,
        draft_message_id=draft_message.id,
        status="draft_pending",
    )

    count = await sequences_dao.count_pending_drafts_for_user(test_user.id)
    assert count == 1


@pytest.mark.asyncio
async def test_get_active_enrollments_for_user(test_sequence, test_contact, test_user):
    """Test retrieving active enrollments for inbox monitoring"""
    # Create an active enrollment
    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    # Get active enrollments
    enrollments = await sequences_dao.get_active_enrollments_for_user(test_user.id)

    assert len(enrollments) == 1
    assert str(enrollments[0]["enrollment_id"]) == enrollment.id
    assert str(enrollments[0]["contact_id"]) == test_contact["id"]
    assert enrollments[0]["enrollment_status"] == "active"
    assert enrollments[0]["first_name"] == "Test"
    assert enrollments[0]["contact_email"] == "test@pursuitco.com"


@pytest.mark.asyncio
async def test_get_active_enrollments_excludes_completed(test_sequence, test_contact, test_user):
    """Test that completed/responded enrollments are excluded"""
    from melting.core.dao import contacts_dao

    # Create one active enrollment
    await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    # Create another contact and enroll as completed
    contact2 = await contacts_dao.create_contact({
        "first_name": "Completed",
        "last_name": "Contact",
        "email": "completed@pursuitco.com",
        "company_id": test_sequence.company_id,
    })
    enrollment2 = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=contact2["id"],
    )
    await sequences_dao.complete_enrollment(enrollment2.id, datetime.now(timezone.utc))

    # Only the active one should be returned
    enrollments = await sequences_dao.get_active_enrollments_for_user(test_user.id)

    assert len(enrollments) == 1
    assert enrollments[0]["contact_email"] == "test@pursuitco.com"


@pytest.mark.asyncio
async def test_get_active_enrollments_includes_draft_pending(test_sequence, test_contact, test_user):
    """Test that draft_pending enrollments are included"""
    from melting.core.dao.messages_dao import messages_dao

    enrollment = await sequences_dao.create_enrollment(
        sequence_id=test_sequence.id,
        contact_id=test_contact["id"],
    )

    # Create a real draft message to link to enrollment
    draft_message = await messages_dao.create_message({
        "user_id": test_user.id,
        "contact_id": test_contact["id"],
        "company_id": test_sequence.company_id,
        "from_email": "test@example.com",
        "to_email": test_contact["email"],
        "subject": "Test",
        "body_text": "Body",
        "direction": "sent",
        "status": "draft",
    })

    await sequences_dao.update_enrollment_draft(
        enrollment_id=enrollment.id,
        draft_message_id=draft_message.id,
        status="draft_pending",
    )

    enrollments = await sequences_dao.get_active_enrollments_for_user(test_user.id)

    assert len(enrollments) == 1
    assert enrollments[0]["enrollment_status"] == "draft_pending"
