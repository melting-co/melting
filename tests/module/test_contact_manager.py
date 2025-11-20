"""Module tests for ContactManager"""
import pytest
from datetime import datetime, timedelta
from melting.core.contacts import contact_manager
from melting.core.dao import companies_dao, users_dao
from melting.core.exceptions import ValidationException, ResourceNotFoundException
from melting.core.auth.auth_utils import generate_password_hash


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })
    return company


@pytest.fixture
async def test_user(clean_database):
    """Create a test user"""
    user = await users_dao.create({
        "username": "moduleuser",
        "email": "module@example.com",
        "password_hash": generate_password_hash("testpass123")
    })
    return user


# ============================================
# CONTACT CRUD TESTS
# ============================================

@pytest.mark.asyncio
async def test_create_contact(test_company):
    """Test creating a contact via manager"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        email="jane.smith@test.com",
        phone="+1-555-0100",
        title="Engineering Manager",
        company_id=test_company.id,
        linkedin_url="https://linkedin.com/in/janesmith",
        source="apollo",
        source_metadata={"apollo_person_id": "abc123"},
        location="San Francisco, CA",
        bio="Experienced engineering leader",
        notes="Met at conference"
    )

    assert contact["first_name"] == "Jane"
    assert contact["last_name"] == "Smith"
    assert contact["email"] == "jane.smith@test.com"
    assert contact["title"] == "Engineering Manager"
    assert contact["company_id"] == test_company.id
    assert contact["id"] is not None


@pytest.mark.asyncio
async def test_create_contact_minimal(clean_database):
    """Test creating a contact with only required fields"""
    contact = await contact_manager.create_contact(
        first_name="John",
        last_name="Doe"
    )

    assert contact["first_name"] == "John"
    assert contact["last_name"] == "Doe"
    assert contact["email"] is None
    assert contact["company_id"] is None


@pytest.mark.asyncio
async def test_create_contact_without_first_name(clean_database):
    """Test that creating contact without first name fails"""
    with pytest.raises(ValidationException, match="First name is required"):
        await contact_manager.create_contact(
            first_name="",
            last_name="Smith"
        )


@pytest.mark.asyncio
async def test_create_contact_without_last_name(clean_database):
    """Test that creating contact without last name fails"""
    with pytest.raises(ValidationException, match="Last name is required"):
        await contact_manager.create_contact(
            first_name="Jane",
            last_name=""
        )


@pytest.mark.asyncio
async def test_create_contact_with_invalid_company_id(clean_database):
    """Test that creating contact with invalid company ID fails"""
    from uuid import uuid4

    with pytest.raises(ValidationException, match="Invalid company ID"):
        await contact_manager.create_contact(
            first_name="Jane",
            last_name="Smith",
            company_id=str(uuid4())  # Non-existent company
        )


@pytest.mark.asyncio
async def test_create_contact_duplicate_email(test_company):
    """Test that duplicate email addresses are rejected"""
    await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        email="jane@test.com",
        company_id=test_company.id
    )

    with pytest.raises(ValidationException, match="already exists"):
        await contact_manager.create_contact(
            first_name="John",
            last_name="Doe",
            email="jane@test.com",  # Same email
            company_id=test_company.id
        )


@pytest.mark.asyncio
async def test_create_contact_duplicate_linkedin_url(test_company):
    """Test that duplicate LinkedIn URLs are rejected"""
    await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        linkedin_url="https://linkedin.com/in/janesmith",
        company_id=test_company.id
    )

    with pytest.raises(ValidationException, match="already exists"):
        await contact_manager.create_contact(
            first_name="John",
            last_name="Doe",
            linkedin_url="https://linkedin.com/in/janesmith",  # Same LinkedIn
            company_id=test_company.id
        )


@pytest.mark.asyncio
async def test_get_contact(test_company):
    """Test getting contact by ID"""
    created = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        email="jane@test.com",
        company_id=test_company.id
    )

    contact = await contact_manager.get_contact(created["id"])

    assert contact["id"] == created["id"]
    assert contact["first_name"] == "Jane"
    assert contact["last_name"] == "Smith"


@pytest.mark.asyncio
async def test_get_contact_not_found(clean_database):
    """Test that getting non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with pytest.raises(ResourceNotFoundException, match="Contact not found"):
        await contact_manager.get_contact(str(uuid4()))


@pytest.mark.asyncio
async def test_get_contact_empty_id(clean_database):
    """Test that getting contact with empty ID fails"""
    with pytest.raises(ValidationException, match="Contact ID is required"):
        await contact_manager.get_contact("")


@pytest.mark.asyncio
async def test_search_contacts(test_company):
    """Test searching contacts"""
    await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )
    await contact_manager.create_contact(
        first_name="Janet",
        last_name="Wilson",
        company_id=test_company.id
    )
    await contact_manager.create_contact(
        first_name="John",
        last_name="Doe",
        company_id=test_company.id
    )

    # Search for "jan"
    result = await contact_manager.search_contacts(name="jan")

    assert result["count"] == 2
    assert len(result["contacts"]) == 2


@pytest.mark.asyncio
async def test_search_contacts_by_company(test_company):
    """Test searching contacts by company"""
    company2 = await companies_dao.create({
        "name": "Other Company",
        "website": "https://other.com"
    })

    await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )
    await contact_manager.create_contact(
        first_name="John",
        last_name="Doe",
        company_id=company2.id
    )

    result = await contact_manager.search_contacts(company_id=test_company.id)

    assert result["count"] == 1
    assert result["contacts"][0]["company_id"] == test_company.id


@pytest.mark.asyncio
async def test_get_company_contacts(test_company):
    """Test getting all contacts at a company"""
    await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )
    await contact_manager.create_contact(
        first_name="John",
        last_name="Doe",
        company_id=test_company.id
    )

    contacts = await contact_manager.get_company_contacts(test_company.id)

    assert len(contacts) == 2
    for contact in contacts:
        assert contact["company_id"] == test_company.id


@pytest.mark.asyncio
async def test_get_company_contacts_empty_id(clean_database):
    """Test that getting contacts with empty company ID fails"""
    with pytest.raises(ValidationException, match="Company ID is required"):
        await contact_manager.get_company_contacts("")


@pytest.mark.asyncio
async def test_update_contact(test_company):
    """Test updating a contact"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        email="jane@test.com",
        title="Engineer",
        company_id=test_company.id
    )

    updated = await contact_manager.update_contact(
        contact["id"],
        title="Senior Engineer",
        phone="+1-555-0100",
        notes="Promoted"
    )

    assert updated["title"] == "Senior Engineer"
    assert updated["phone"] == "+1-555-0100"
    assert updated["notes"] == "Promoted"
    assert updated["first_name"] == "Jane"  # Unchanged


@pytest.mark.asyncio
async def test_update_contact_not_found(clean_database):
    """Test that updating non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with pytest.raises(ResourceNotFoundException, match="Contact not found"):
        await contact_manager.update_contact(str(uuid4()), title="Manager")


@pytest.mark.asyncio
async def test_update_contact_with_invalid_company_id(test_company):
    """Test that updating contact with invalid company ID fails"""
    from uuid import uuid4

    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    with pytest.raises(ValidationException, match="Invalid company ID"):
        await contact_manager.update_contact(
            contact["id"],
            company_id=str(uuid4())  # Non-existent company
        )


@pytest.mark.asyncio
async def test_update_contact_email_duplicate(test_company):
    """Test that updating to duplicate email fails"""
    contact1 = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        email="jane@test.com",
        company_id=test_company.id
    )
    contact2 = await contact_manager.create_contact(
        first_name="John",
        last_name="Doe",
        email="john@test.com",
        company_id=test_company.id
    )

    with pytest.raises(ValidationException, match="already exists"):
        await contact_manager.update_contact(
            contact2["id"],
            email="jane@test.com"  # Same as contact1
        )


@pytest.mark.asyncio
async def test_delete_contact(test_company):
    """Test deleting a contact"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    result = await contact_manager.delete_contact(contact["id"])
    assert result is True

    # Contact should no longer exist
    with pytest.raises(ResourceNotFoundException):
        await contact_manager.get_contact(contact["id"])


@pytest.mark.asyncio
async def test_delete_contact_not_found(clean_database):
    """Test that deleting non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with pytest.raises(ResourceNotFoundException, match="Contact not found"):
        await contact_manager.delete_contact(str(uuid4()))


# ============================================
# CONTACT TRACKING TESTS
# ============================================

@pytest.mark.asyncio
async def test_track_contact(test_user, test_company):
    """Test tracking a contact"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    tracking = await contact_manager.track_contact(
        user_id=test_user.id,
        contact_id=contact["id"],
        status="researching",
        notes="Potential lead"
    )

    assert tracking["user_id"] == test_user.id
    assert tracking["contact_id"] == contact["id"]
    assert tracking["status"] == "researching"
    assert tracking["notes"] == "Potential lead"


@pytest.mark.asyncio
async def test_track_contact_invalid_status(test_user, test_company):
    """Test that tracking with invalid status fails"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    with pytest.raises(ValidationException, match="Invalid status"):
        await contact_manager.track_contact(
            user_id=test_user.id,
            contact_id=contact["id"],
            status="invalid_status"
        )


@pytest.mark.asyncio
async def test_track_contact_not_found(test_user, clean_database):
    """Test that tracking non-existent contact fails"""
    from uuid import uuid4

    with pytest.raises(ResourceNotFoundException, match="Contact not found"):
        await contact_manager.track_contact(
            user_id=test_user.id,
            contact_id=str(uuid4())
        )


@pytest.mark.asyncio
async def test_untrack_contact(test_user, test_company):
    """Test untracking a contact"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    # Track first
    await contact_manager.track_contact(test_user.id, contact["id"])

    # Untrack
    result = await contact_manager.untrack_contact(test_user.id, contact["id"])
    assert result is True


@pytest.mark.asyncio
async def test_update_contact_tracking(test_user, test_company):
    """Test updating contact tracking status"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    # Track first
    await contact_manager.track_contact(
        user_id=test_user.id,
        contact_id=contact["id"],
        status="researching"
    )

    # Update status
    updated = await contact_manager.update_contact_tracking(
        user_id=test_user.id,
        contact_id=contact["id"],
        status="outreach_sent",
        notes="Sent LinkedIn message"
    )

    assert updated["status"] == "outreach_sent"
    assert updated["notes"] == "Sent LinkedIn message"


@pytest.mark.asyncio
async def test_update_contact_tracking_invalid_status(test_user, test_company):
    """Test that updating with invalid status fails"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    await contact_manager.track_contact(test_user.id, contact["id"])

    with pytest.raises(ValidationException, match="Invalid status"):
        await contact_manager.update_contact_tracking(
            user_id=test_user.id,
            contact_id=contact["id"],
            status="invalid_status"
        )


@pytest.mark.asyncio
async def test_update_contact_tracking_not_tracked(test_user, test_company):
    """Test that updating non-tracked contact fails"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    with pytest.raises(ResourceNotFoundException, match="Contact tracking not found"):
        await contact_manager.update_contact_tracking(
            user_id=test_user.id,
            contact_id=contact["id"],
            status="outreach_sent"
        )


@pytest.mark.asyncio
async def test_record_contact_outreach(test_user, test_company):
    """Test recording contact outreach"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    # Track first
    await contact_manager.track_contact(test_user.id, contact["id"])

    # Record outreach
    updated = await contact_manager.record_contact_outreach(
        user_id=test_user.id,
        contact_id=contact["id"],
        notes="Sent intro email"
    )

    assert updated["status"] == "outreach_sent"
    assert updated["last_contact_date"] is not None
    assert updated["notes"] == "Sent intro email"


@pytest.mark.asyncio
async def test_schedule_followup(test_user, test_company):
    """Test scheduling followup with a contact"""
    contact = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )

    # Track first
    await contact_manager.track_contact(test_user.id, contact["id"])

    # Schedule followup
    followup_date = datetime.now() + timedelta(days=7)
    updated = await contact_manager.schedule_followup(
        user_id=test_user.id,
        contact_id=contact["id"],
        followup_date=followup_date,
        notes="Follow up next week"
    )

    assert updated["next_followup_date"] is not None
    assert updated["notes"] == "Follow up next week"


@pytest.mark.asyncio
async def test_get_tracked_contacts(test_user, test_company):
    """Test getting all tracked contacts"""
    contact1 = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )
    contact2 = await contact_manager.create_contact(
        first_name="John",
        last_name="Doe",
        company_id=test_company.id
    )

    await contact_manager.track_contact(test_user.id, contact1["id"], status="researching")
    await contact_manager.track_contact(test_user.id, contact2["id"], status="outreach_sent")

    tracked = await contact_manager.get_tracked_contacts(test_user.id)

    assert len(tracked) == 2


@pytest.mark.asyncio
async def test_get_tracked_contacts_filtered_by_status(test_user, test_company):
    """Test getting tracked contacts filtered by status"""
    contact1 = await contact_manager.create_contact(
        first_name="Jane",
        last_name="Smith",
        company_id=test_company.id
    )
    contact2 = await contact_manager.create_contact(
        first_name="John",
        last_name="Doe",
        company_id=test_company.id
    )

    await contact_manager.track_contact(test_user.id, contact1["id"], status="researching")
    await contact_manager.track_contact(test_user.id, contact2["id"], status="lead")

    leads = await contact_manager.get_tracked_contacts(test_user.id, status="lead")

    assert len(leads) == 1
    assert leads[0]["status"] == "lead"


@pytest.mark.asyncio
async def test_get_contacts_needing_followup(test_user, test_company):
    """Test getting contacts needing followup"""
    contact1 = await contact_manager.create_contact(
        first_name="Overdue",
        last_name="Contact",
        company_id=test_company.id
    )
    contact2 = await contact_manager.create_contact(
        first_name="Future",
        last_name="Contact",
        company_id=test_company.id
    )

    # Track with different followup dates
    overdue_date = datetime.now() - timedelta(days=1)
    future_date = datetime.now() + timedelta(days=30)

    await contact_manager.track_contact(
        test_user.id,
        contact1["id"],
        status="outreach_sent",
        next_followup_date=overdue_date
    )
    await contact_manager.track_contact(
        test_user.id,
        contact2["id"],
        status="outreach_sent",
        next_followup_date=future_date
    )

    needing_followup = await contact_manager.get_contacts_needing_followup(test_user.id)

    # Should only get overdue contact
    assert len(needing_followup) == 1
    assert needing_followup[0]["contact_id"] == contact1["id"]
