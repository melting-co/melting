"""Module tests for ApplicationsDAO"""
import pytest
from melting.core.dao.applications_dao import applications_dao
from melting.core.dao.users_dao import users_dao
from melting.core.auth.auth_utils import generate_password_hash


@pytest.fixture
async def test_admin_user(clean_database):
    """Create an admin user for reviewed_by tests"""
    user = await users_dao.create({
        "username": "adminuser",
        "email": "admin@example.com",
        "password_hash": generate_password_hash("testpass123")
    })
    return user


@pytest.mark.asyncio
async def test_create_application(clean_database):
    """Test creating a basic application"""
    application = await applications_dao.create(
        email="applicant@example.com",
        name="Test Applicant",
        why_join="I want to find a job",
        current_activities="Currently working at a startup",
        background="5 years of experience",
        looking_for="Senior engineering roles",
        job_search_process="Networking and applying online",
        job_priorities="Good team culture"
    )

    assert application is not None
    assert application["email"] == "applicant@example.com"
    assert application["name"] == "Test Applicant"
    assert application["status"] == "pending"
    assert application["reviewed_at"] is None
    assert application["reviewed_by"] is None
    assert application["admin_notes"] is None


@pytest.mark.asyncio
async def test_create_application_with_linkedin(clean_database):
    """Test creating application with LinkedIn URL"""
    application = await applications_dao.create(
        email="applicant@example.com",
        name="Test Applicant",
        why_join="Looking for opportunities",
        current_activities="Job searching",
        background="Background info",
        looking_for="Any role",
        job_search_process="Process",
        job_priorities="Priorities",
        linkedin_url="https://linkedin.com/in/testuser"
    )

    assert application["linkedin_url"] == "https://linkedin.com/in/testuser"


@pytest.mark.asyncio
async def test_create_application_with_ip(clean_database):
    """Test creating application with IP address"""
    application = await applications_dao.create(
        email="applicant@example.com",
        name="Test Applicant",
        why_join="Why",
        current_activities="Activities",
        background="Background",
        looking_for="Looking for",
        job_search_process="Process",
        job_priorities="Priorities",
        ip_address="192.168.1.1"
    )

    assert application["ip_address"] == "192.168.1.1"


@pytest.mark.asyncio
async def test_get_by_id(clean_database):
    """Test getting application by ID"""
    created = await applications_dao.create(
        email="test@example.com",
        name="Test",
        why_join="Why",
        current_activities="Activities",
        background="Background",
        looking_for="Looking",
        job_search_process="Process",
        job_priorities="Priorities"
    )

    fetched = await applications_dao.get_by_id(str(created["id"]))

    assert fetched is not None
    assert str(fetched["id"]) == str(created["id"])
    assert fetched["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_get_by_id_not_found(clean_database):
    """Test getting non-existent application"""
    result = await applications_dao.get_by_id("00000000-0000-0000-0000-000000000000")
    assert result is None


@pytest.mark.asyncio
async def test_get_by_email(clean_database):
    """Test getting application by email"""
    await applications_dao.create(
        email="findme@example.com",
        name="Find Me",
        why_join="Why",
        current_activities="Activities",
        background="Background",
        looking_for="Looking",
        job_search_process="Process",
        job_priorities="Priorities"
    )

    result = await applications_dao.get_by_email("findme@example.com")

    assert result is not None
    assert result["email"] == "findme@example.com"
    assert result["name"] == "Find Me"


@pytest.mark.asyncio
async def test_get_by_email_case_insensitive(clean_database):
    """Test email lookup is case insensitive"""
    await applications_dao.create(
        email="Test@Example.com",
        name="Test",
        why_join="Why",
        current_activities="Activities",
        background="Background",
        looking_for="Looking",
        job_search_process="Process",
        job_priorities="Priorities"
    )

    result = await applications_dao.get_by_email("test@example.com")
    assert result is not None


@pytest.mark.asyncio
async def test_get_by_email_not_found(clean_database):
    """Test getting non-existent email"""
    result = await applications_dao.get_by_email("nonexistent@example.com")
    assert result is None


@pytest.mark.asyncio
async def test_get_all(clean_database):
    """Test getting all applications"""
    # Create 3 applications
    await applications_dao.create(
        email="one@example.com", name="One",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )
    await applications_dao.create(
        email="two@example.com", name="Two",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )
    await applications_dao.create(
        email="three@example.com", name="Three",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    results = await applications_dao.get_all()

    assert len(results) == 3


@pytest.mark.asyncio
async def test_get_all_with_status_filter(clean_database, test_admin_user):
    """Test filtering applications by status"""
    # Create applications with different statuses
    app1 = await applications_dao.create(
        email="pending@example.com", name="Pending",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )
    app2 = await applications_dao.create(
        email="approved@example.com", name="Approved",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    # Approve one
    await applications_dao.update_status(
        str(app2["id"]), "approved", test_admin_user.id
    )

    # Filter by pending
    pending = await applications_dao.get_all(status="pending")
    assert len(pending) == 1
    assert pending[0]["email"] == "pending@example.com"

    # Filter by approved
    approved = await applications_dao.get_all(status="approved")
    assert len(approved) == 1
    assert approved[0]["email"] == "approved@example.com"


@pytest.mark.asyncio
async def test_get_all_pagination(clean_database):
    """Test pagination of applications"""
    # Create 5 applications
    for i in range(5):
        await applications_dao.create(
            email=f"user{i}@example.com", name=f"User {i}",
            why_join="W", current_activities="A", background="B",
            looking_for="L", job_search_process="P", job_priorities="J"
        )

    # Get first page
    page1 = await applications_dao.get_all(limit=2, offset=0)
    assert len(page1) == 2

    # Get second page
    page2 = await applications_dao.get_all(limit=2, offset=2)
    assert len(page2) == 2

    # Get third page (partial)
    page3 = await applications_dao.get_all(limit=2, offset=4)
    assert len(page3) == 1


@pytest.mark.asyncio
async def test_get_all_ordered_by_created_at(clean_database):
    """Test applications ordered newest first"""
    app1 = await applications_dao.create(
        email="first@example.com", name="First",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )
    app2 = await applications_dao.create(
        email="second@example.com", name="Second",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )
    app3 = await applications_dao.create(
        email="third@example.com", name="Third",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    results = await applications_dao.get_all()

    # Newest first
    assert results[0]["email"] == "third@example.com"
    assert results[1]["email"] == "second@example.com"
    assert results[2]["email"] == "first@example.com"


@pytest.mark.asyncio
async def test_get_count(clean_database):
    """Test counting applications"""
    # Initially 0
    count = await applications_dao.get_count()
    assert count == 0

    # Create 3
    for i in range(3):
        await applications_dao.create(
            email=f"user{i}@example.com", name=f"User {i}",
            why_join="W", current_activities="A", background="B",
            looking_for="L", job_search_process="P", job_priorities="J"
        )

    count = await applications_dao.get_count()
    assert count == 3


@pytest.mark.asyncio
async def test_get_count_with_status(clean_database, test_admin_user):
    """Test counting applications by status"""
    # Create 3 applications
    app1 = await applications_dao.create(
        email="one@example.com", name="One",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )
    await applications_dao.create(
        email="two@example.com", name="Two",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )
    app3 = await applications_dao.create(
        email="three@example.com", name="Three",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    # Approve one, waitlist one
    await applications_dao.update_status(str(app1["id"]), "approved", test_admin_user.id)
    await applications_dao.update_status(str(app3["id"]), "waitlisted", test_admin_user.id)

    assert await applications_dao.get_count(status="pending") == 1
    assert await applications_dao.get_count(status="approved") == 1
    assert await applications_dao.get_count(status="waitlisted") == 1


@pytest.mark.asyncio
async def test_update_status(clean_database, test_admin_user):
    """Test updating application status"""
    application = await applications_dao.create(
        email="test@example.com", name="Test",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    assert application["status"] == "pending"
    assert application["reviewed_at"] is None

    # Approve
    updated = await applications_dao.update_status(
        str(application["id"]),
        "approved",
        test_admin_user.id
    )

    assert updated["status"] == "approved"
    assert updated["reviewed_at"] is not None
    assert str(updated["reviewed_by"]) == test_admin_user.id


@pytest.mark.asyncio
async def test_update_admin_notes(clean_database):
    """Test updating admin notes"""
    application = await applications_dao.create(
        email="test@example.com", name="Test",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    assert application["admin_notes"] is None

    updated = await applications_dao.update_admin_notes(
        str(application["id"]),
        "Great candidate!"
    )

    assert updated["admin_notes"] == "Great candidate!"


@pytest.mark.asyncio
async def test_update(clean_database, test_admin_user):
    """Test general update method"""
    application = await applications_dao.create(
        email="test@example.com", name="Test",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    # Update just admin_notes
    updated = await applications_dao.update(
        str(application["id"]),
        admin_notes="Notes only"
    )
    assert updated["admin_notes"] == "Notes only"
    assert updated["status"] == "pending"

    # Update status and notes together
    updated = await applications_dao.update(
        str(application["id"]),
        admin_notes="Updated notes",
        status="approved",
        reviewed_by=test_admin_user.id
    )
    assert updated["admin_notes"] == "Updated notes"
    assert updated["status"] == "approved"
    assert updated["reviewed_at"] is not None


@pytest.mark.asyncio
async def test_update_no_changes(clean_database):
    """Test update with no changes returns current state"""
    application = await applications_dao.create(
        email="test@example.com", name="Test",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    # Update with no parameters
    result = await applications_dao.update(str(application["id"]))

    assert result is not None
    assert result["email"] == "test@example.com"


@pytest.mark.asyncio
async def test_exists_by_email(clean_database):
    """Test checking if email exists"""
    # Initially doesn't exist
    exists = await applications_dao.exists_by_email("test@example.com")
    assert exists is False

    # Create application
    await applications_dao.create(
        email="test@example.com", name="Test",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    # Now exists
    exists = await applications_dao.exists_by_email("test@example.com")
    assert exists is True


@pytest.mark.asyncio
async def test_exists_by_email_case_insensitive(clean_database):
    """Test email existence check is case insensitive"""
    await applications_dao.create(
        email="Test@Example.com", name="Test",
        why_join="W", current_activities="A", background="B",
        looking_for="L", job_search_process="P", job_priorities="J"
    )

    # Should find regardless of case
    assert await applications_dao.exists_by_email("test@example.com") is True
    assert await applications_dao.exists_by_email("TEST@EXAMPLE.COM") is True
