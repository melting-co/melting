"""Module tests for ContactRepository"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.repositories.contacts import contact_repository
from melting.core.exceptions import ValidationException, ResourceNotFoundException


# ============================================
# CONTACT CRUD TESTS
# ============================================

@pytest.mark.asyncio
async def test_create_contact():
    """Test creating a contact via repository"""
    mock_company = {
        "id": "test-company-id",
        "name": "Test Company",
        "website": "https://test.com",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    mock_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane.smith@test.com",
        "phone": "+1-555-0100",
        "title": "Engineering Manager",
        "company_id": "test-company-id",
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "source": "apollo",
        "source_metadata": {"apollo_person_id": "abc123"},
        "location": "San Francisco, CA",
        "bio": "Experienced engineering leader",
        "notes": "Met at conference",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.companies_dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_contacts_dao.get_by_email = AsyncMock(return_value=None)
            mock_contacts_dao.get_by_linkedin_url = AsyncMock(return_value=None)
            mock_contacts_dao.create_contact = AsyncMock(return_value=mock_contact)

            contact = await contact_repository.create(
                first_name="Jane",
                last_name="Smith",
                email="jane.smith@test.com",
                phone="+1-555-0100",
                title="Engineering Manager",
                company_id="test-company-id",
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
            assert contact["company_id"] == "test-company-id"
            assert contact["id"] is not None


@pytest.mark.asyncio
async def test_create_contact_minimal():
    """Test creating a contact with only required fields"""
    mock_contact = {
        "id": "test-contact-id",
        "first_name": "John",
        "last_name": "Doe",
        "email": None,
        "phone": None,
        "title": None,
        "company_id": None,
        "linkedin_url": None,
        "source": None,
        "source_metadata": {},
        "location": None,
        "bio": None,
        "notes": None,
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.create_contact = AsyncMock(return_value=mock_contact)

        contact = await contact_repository.create(
            first_name="John",
            last_name="Doe"
        )

        assert contact["first_name"] == "John"
        assert contact["last_name"] == "Doe"
        assert contact["email"] is None
        assert contact["company_id"] is None


@pytest.mark.asyncio
async def test_create_contact_without_first_name():
    """Test that creating contact without first name fails"""
    with pytest.raises(ValidationException, match="First name is required"):
        await contact_repository.create(
            first_name="",
            last_name="Smith"
        )


@pytest.mark.asyncio
async def test_create_contact_without_last_name():
    """Test that creating contact without last name fails"""
    with pytest.raises(ValidationException, match="Last name is required"):
        await contact_repository.create(
            first_name="Jane",
            last_name=""
        )


@pytest.mark.asyncio
async def test_create_contact_with_invalid_company_id():
    """Test that creating contact with invalid company ID fails"""
    from uuid import uuid4

    with patch('melting.core.dao.companies_dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Invalid company ID"):
            await contact_repository.create(
                first_name="Jane",
                last_name="Smith",
                company_id=str(uuid4())
            )


@pytest.mark.asyncio
async def test_create_contact_duplicate_email():
    """Test that duplicate email addresses are rejected"""
    mock_company = {
        "id": "test-company-id",
        "name": "Test Company",
        "website": "https://test.com"
    }

    existing_contact = {
        "id": "existing-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com"
    }

    with patch('melting.core.dao.companies_dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_contacts_dao.get_by_email = AsyncMock(return_value=existing_contact)

            with pytest.raises(ValidationException, match="already exists"):
                await contact_repository.create(
                    first_name="John",
                    last_name="Doe",
                    email="jane@test.com",
                    company_id="test-company-id"
                )


@pytest.mark.asyncio
async def test_create_contact_duplicate_linkedin_url():
    """Test that duplicate LinkedIn URLs are rejected"""
    mock_company = {
        "id": "test-company-id",
        "name": "Test Company",
        "website": "https://test.com"
    }

    existing_contact = {
        "id": "existing-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "linkedin_url": "https://linkedin.com/in/janesmith"
    }

    with patch('melting.core.dao.companies_dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_contacts_dao.get_by_email = AsyncMock(return_value=None)
            mock_contacts_dao.get_by_linkedin_url = AsyncMock(return_value=existing_contact)

            with pytest.raises(ValidationException, match="already exists"):
                await contact_repository.create(
                    first_name="John",
                    last_name="Doe",
                    linkedin_url="https://linkedin.com/in/janesmith",
                    company_id="test-company-id"
                )


@pytest.mark.asyncio
async def test_get_contact():
    """Test getting contact by ID"""
    mock_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com",
        "company_id": "test-company-id",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)

        contact = await contact_repository.get("test-contact-id")

        assert contact["id"] == "test-contact-id"
        assert contact["first_name"] == "Jane"
        assert contact["last_name"] == "Smith"


@pytest.mark.asyncio
async def test_get_contact_not_found():
    """Test that getting non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_repository.get(str(uuid4()))


@pytest.mark.asyncio
async def test_get_contact_empty_id():
    """Test that getting contact with empty ID fails"""
    with pytest.raises(ValidationException, match="Contact ID is required"):
        await contact_repository.get("")


@pytest.mark.asyncio
async def test_search_contacts():
    """Test searching contacts"""
    mock_contacts = [
        {
            "id": "contact-1",
            "first_name": "Jane",
            "last_name": "Smith",
            "company_id": "test-company-id"
        },
        {
            "id": "contact-2",
            "first_name": "Janet",
            "last_name": "Wilson",
            "company_id": "test-company-id"
        }
    ]

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.search_contacts = AsyncMock(return_value=mock_contacts)

        result = await contact_repository.search(name="jan")

        assert result["count"] == 2
        assert len(result["contacts"]) == 2


@pytest.mark.asyncio
async def test_search_contacts_by_company():
    """Test searching contacts by company"""
    mock_contacts = [
        {
            "id": "contact-1",
            "first_name": "Jane",
            "last_name": "Smith",
            "company_id": "test-company-id"
        }
    ]

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.search_contacts = AsyncMock(return_value=mock_contacts)

        result = await contact_repository.search(company_id="test-company-id")

        assert result["count"] == 1
        assert result["contacts"][0]["company_id"] == "test-company-id"


@pytest.mark.asyncio
async def test_get_company_contacts():
    """Test getting all contacts at a company with tracking status"""
    mock_contacts = [
        {
            "id": "contact-1",
            "first_name": "Jane",
            "last_name": "Smith",
            "company_id": "test-company-id",
            "is_tracked": True,
            "tracking_status": "outreach_sent"
        },
        {
            "id": "contact-2",
            "first_name": "John",
            "last_name": "Doe",
            "company_id": "test-company-id",
            "is_tracked": False,
            "tracking_status": None
        }
    ]

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_contacts_by_company_with_tracking = AsyncMock(return_value=mock_contacts)

        contacts = await contact_repository.get_by_company_with_tracking("test-company-id", "test-user-id")

        assert len(contacts) == 2
        for contact in contacts:
            assert contact["company_id"] == "test-company-id"
            assert "is_tracked" in contact
            assert "tracking_status" in contact


@pytest.mark.asyncio
async def test_get_company_contacts_empty_id():
    """Test that getting contacts with empty company ID fails"""
    with pytest.raises(ValidationException, match="Company ID is required"):
        await contact_repository.get_by_company_with_tracking("", "test-user-id")


@pytest.mark.asyncio
async def test_get_company_contacts_empty_user_id():
    """Test that getting contacts with empty user ID fails"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await contact_repository.get_by_company_with_tracking("test-company-id", "")


@pytest.mark.asyncio
async def test_update_contact():
    """Test updating a contact"""
    existing_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com",
        "title": "Engineer",
        "company_id": "test-company-id"
    }

    updated_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com",
        "title": "Senior Engineer",
        "phone": "+1-555-0100",
        "notes": "Promoted",
        "company_id": "test-company-id"
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=existing_contact)
        mock_contacts_dao.update_contact = AsyncMock(return_value=updated_contact)

        updated = await contact_repository.update(
            "test-contact-id",
            title="Senior Engineer",
            phone="+1-555-0100",
            notes="Promoted"
        )

        assert updated["title"] == "Senior Engineer"
        assert updated["phone"] == "+1-555-0100"
        assert updated["notes"] == "Promoted"
        assert updated["first_name"] == "Jane"


@pytest.mark.asyncio
async def test_update_contact_not_found():
    """Test that updating non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_repository.update(str(uuid4()), title="Manager")


@pytest.mark.asyncio
async def test_update_contact_with_invalid_company_id():
    """Test that updating contact with invalid company ID fails"""
    from uuid import uuid4

    existing_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": "old-company-id"
    }

    with patch('melting.core.dao.companies_dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=existing_contact)
            mock_companies_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="Invalid company ID"):
                await contact_repository.update(
                    "test-contact-id",
                    company_id=str(uuid4())
                )


@pytest.mark.asyncio
async def test_update_contact_email_duplicate():
    """Test that updating to duplicate email fails"""
    contact1 = {
        "id": "contact-1",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@test.com"
    }

    contact2 = {
        "id": "contact-2",
        "first_name": "John",
        "last_name": "Doe",
        "email": "john@test.com"
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=contact2)
        mock_contacts_dao.get_by_email = AsyncMock(return_value=contact1)

        with pytest.raises(ValidationException, match="already exists"):
            await contact_repository.update(
                "contact-2",
                email="jane@test.com"
            )


@pytest.mark.asyncio
async def test_delete_contact():
    """Test deleting a contact"""
    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.delete_contact = AsyncMock(return_value=True)

        result = await contact_repository.delete("test-contact-id")
        assert result is True

        mock_contacts_dao.delete_contact.assert_called_once_with("test-contact-id")


@pytest.mark.asyncio
async def test_delete_contact_not_found():
    """Test that deleting non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.delete_contact = AsyncMock(return_value=False)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_repository.delete(str(uuid4()))
