"""Module tests for ContactsDAO"""
import pytest
from melting.core.dao import contacts_dao, companies_dao
from melting.core.exceptions import SystemOperationException


@pytest.fixture
async def test_company(clean_database):
    """Create a test company for contact association"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })
    return company


@pytest.mark.asyncio
async def test_create_contact(test_company):
    """Test creating a contact with all fields"""
    data = {
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane.smith@test.com",
        "phone": "+1-555-0100",
        "title": "Engineering Manager",
        "company_id": test_company.id,
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "source": "apollo",
        "source_metadata": {"apollo_person_id": "abc123"},
        "location": "San Francisco, CA",
        "bio": "Experienced engineering leader",
        "notes": "Met at tech conference"
    }

    contact = await contacts_dao.create_contact(data)

    assert contact["first_name"] == "Jane"
    assert contact["last_name"] == "Smith"
    assert contact["email"] == "jane.smith@test.com"
    assert contact["phone"] == "+1-555-0100"
    assert contact["title"] == "Engineering Manager"
    assert contact["company_id"] == test_company.id
    assert contact["linkedin_url"] == "https://linkedin.com/in/janesmith"
    assert contact["source"] == "apollo"
    assert contact["source_metadata"]["apollo_person_id"] == "abc123"
    assert contact["location"] == "San Francisco, CA"
    assert contact["bio"] == "Experienced engineering leader"
    assert contact["notes"] == "Met at tech conference"
    assert contact["id"] is not None
    assert contact["created_at"] is not None


@pytest.mark.asyncio
async def test_create_contact_minimal(clean_database):
    """Test creating a contact with only required fields"""
    data = {
        "first_name": "John",
        "last_name": "Doe"
    }

    contact = await contacts_dao.create_contact(data)

    assert contact["first_name"] == "John"
    assert contact["last_name"] == "Doe"
    assert contact["email"] is None
    assert contact["phone"] is None
    assert contact["company_id"] is None


@pytest.mark.asyncio
async def test_get_contact_by_id(test_company):
    """Test getting contact by ID"""
    created = await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com",
        "company_id": test_company.id
    })

    contact = await contacts_dao.get_by_id(created["id"])

    assert contact is not None
    assert contact["id"] == created["id"]
    assert contact["first_name"] == "Jane"
    assert contact["last_name"] == "Smith"


@pytest.mark.asyncio
async def test_get_contact_by_id_not_found(clean_database):
    """Test getting non-existent contact returns None"""
    from uuid import uuid4
    contact = await contacts_dao.get_by_id(str(uuid4()))
    assert contact is None


@pytest.mark.asyncio
async def test_get_contact_by_email(test_company):
    """Test getting contact by email"""
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane.smith@test.com",
        "company_id": test_company.id
    })

    contact = await contacts_dao.get_by_email("jane.smith@test.com")

    assert contact is not None
    assert contact["email"] == "jane.smith@test.com"
    assert contact["first_name"] == "Jane"


@pytest.mark.asyncio
async def test_get_contact_by_email_case_insensitive(test_company):
    """Test that email lookup is case-insensitive"""
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "Jane.Smith@Test.COM",
        "company_id": test_company.id
    })

    # Search with different casing
    contact = await contacts_dao.get_by_email("jane.smith@test.com")

    assert contact is not None
    assert contact["first_name"] == "Jane"


@pytest.mark.asyncio
async def test_get_contact_by_email_not_found(clean_database):
    """Test getting contact by non-existent email returns None"""
    contact = await contacts_dao.get_by_email("nonexistent@test.com")
    assert contact is None


@pytest.mark.asyncio
async def test_get_contact_by_linkedin_url(test_company):
    """Test getting contact by LinkedIn URL"""
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "company_id": test_company.id
    })

    contact = await contacts_dao.get_by_linkedin_url("https://linkedin.com/in/janesmith")

    assert contact is not None
    assert contact["linkedin_url"] == "https://linkedin.com/in/janesmith"
    assert contact["first_name"] == "Jane"


@pytest.mark.asyncio
async def test_get_contact_by_linkedin_url_not_found(clean_database):
    """Test getting contact by non-existent LinkedIn URL returns None"""
    contact = await contacts_dao.get_by_linkedin_url("https://linkedin.com/in/nonexistent")
    assert contact is None


@pytest.mark.asyncio
async def test_search_contacts_by_name(test_company):
    """Test searching contacts by name"""
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "John",
        "last_name": "Doe",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "Janet",
        "last_name": "Wilson",
        "company_id": test_company.id
    })

    # Search for "jan" should match Jane and Janet
    results = await contacts_dao.search_contacts(name="jan")

    assert len(results) == 2
    names = [f"{c['first_name']} {c['last_name']}" for c in results]
    assert "Jane Smith" in names
    assert "Janet Wilson" in names


@pytest.mark.asyncio
async def test_search_contacts_by_company(test_company):
    """Test searching contacts by company_id"""
    # Create another company
    company2 = await companies_dao.create({
        "name": "Other Company",
        "website": "https://other.com"
    })

    # Create contacts at different companies
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "John",
        "last_name": "Doe",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "Bob",
        "last_name": "Wilson",
        "company_id": company2.id
    })

    # Search for contacts at test_company
    results = await contacts_dao.search_contacts(company_id=test_company.id)

    assert len(results) == 2
    for contact in results:
        assert contact["company_id"] == test_company.id


@pytest.mark.asyncio
async def test_search_contacts_by_source(test_company):
    """Test searching contacts by source"""
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "source": "apollo",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "John",
        "last_name": "Doe",
        "source": "linkedin",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "Bob",
        "last_name": "Wilson",
        "source": "apollo",
        "company_id": test_company.id
    })

    # Search for apollo contacts
    results = await contacts_dao.search_contacts(source="apollo")

    assert len(results) == 2
    for contact in results:
        assert contact["source"] == "apollo"


@pytest.mark.asyncio
async def test_search_contacts_combined_filters(test_company):
    """Test searching contacts with multiple filters"""
    company2 = await companies_dao.create({
        "name": "Other Company",
        "website": "https://other.com"
    })

    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "source": "apollo",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "Janet",
        "last_name": "Doe",
        "source": "linkedin",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Wilson",
        "source": "apollo",
        "company_id": company2.id
    })

    # Search for "jane" at test_company with source "apollo"
    results = await contacts_dao.search_contacts(
        name="jane",
        company_id=test_company.id,
        source="apollo"
    )

    assert len(results) == 1
    assert results[0]["first_name"] == "Jane"
    assert results[0]["last_name"] == "Smith"


@pytest.mark.asyncio
async def test_search_contacts_pagination(test_company):
    """Test pagination in contact search"""
    # Create 5 contacts
    for i in range(5):
        await contacts_dao.create_contact({
            "first_name": f"Person{i}",
            "last_name": "Test",
            "company_id": test_company.id
        })

    # Get first 2
    page1 = await contacts_dao.search_contacts(limit=2, offset=0)
    assert len(page1) == 2

    # Get next 2
    page2 = await contacts_dao.search_contacts(limit=2, offset=2)
    assert len(page2) == 2

    # Get last 1
    page3 = await contacts_dao.search_contacts(limit=2, offset=4)
    assert len(page3) == 1

    # Verify no overlap
    page1_ids = {c["id"] for c in page1}
    page2_ids = {c["id"] for c in page2}
    assert len(page1_ids & page2_ids) == 0


@pytest.mark.asyncio
async def test_get_contacts_by_company(test_company, test_user):
    """Test getting all contacts at a company with tracking status"""
    company2 = await companies_dao.create({
        "name": "Other Company",
        "website": "https://other.com"
    })

    # Create contacts at test_company
    await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": test_company.id
    })
    await contacts_dao.create_contact({
        "first_name": "John",
        "last_name": "Doe",
        "company_id": test_company.id
    })

    # Create contact at other company
    await contacts_dao.create_contact({
        "first_name": "Bob",
        "last_name": "Wilson",
        "company_id": company2.id
    })

    contacts = await contacts_dao.get_contacts_by_company_with_tracking(test_company.id, test_user.id)

    assert len(contacts) == 2
    for contact in contacts:
        assert contact["company_id"] == test_company.id
        assert "is_tracked" in contact
        assert "last_response_at" in contact
        assert "last_activity_date" in contact


@pytest.mark.asyncio
async def test_update_contact(test_company):
    """Test updating a contact"""
    contact = await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com",
        "title": "Engineer",
        "company_id": test_company.id
    })

    # Update title and add phone
    updated = await contacts_dao.update_contact(contact["id"], {
        "title": "Senior Engineer",
        "phone": "+1-555-0100",
        "notes": "Promoted"
    })

    assert updated["title"] == "Senior Engineer"
    assert updated["phone"] == "+1-555-0100"
    assert updated["notes"] == "Promoted"
    # Unchanged fields should remain
    assert updated["first_name"] == "Jane"
    assert updated["email"] == "jane@test.com"


@pytest.mark.asyncio
async def test_update_contact_not_found(clean_database):
    """Test updating non-existent contact returns None"""
    from uuid import uuid4
    updated = await contacts_dao.update_contact(str(uuid4()), {
        "title": "Manager"
    })
    assert updated is None


@pytest.mark.asyncio
async def test_update_contact_no_fields(test_company):
    """Test update with no valid fields returns contact unchanged"""
    contact = await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": test_company.id
    })

    # Update with only immutable fields (should be ignored)
    updated = await contacts_dao.update_contact(contact["id"], {
        "id": "should-be-ignored",
        "created_at": "should-be-ignored"
    })

    assert updated is not None
    assert updated["id"] == contact["id"]
    assert updated["first_name"] == "Jane"


@pytest.mark.asyncio
async def test_delete_contact(test_company):
    """Test deleting a contact"""
    contact = await contacts_dao.create_contact({
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": test_company.id
    })

    # Delete should succeed
    result = await contacts_dao.delete_contact(contact["id"])
    assert result is True

    # Contact should no longer exist
    deleted = await contacts_dao.get_by_id(contact["id"])
    assert deleted is None


@pytest.mark.asyncio
async def test_delete_contact_not_found(clean_database):
    """Test deleting non-existent contact returns False"""
    from uuid import uuid4
    result = await contacts_dao.delete_contact(str(uuid4()))
    assert result is False
