"""Module tests for ContactManager"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from melting.core.contact_manager import contact_manager
from melting.core.exceptions import ValidationException, ResourceNotFoundException


# ============================================
# CONTACT CRUD TESTS
# ============================================

@pytest.mark.asyncio
async def test_create_contact():
    """Test creating a contact via manager"""
    # Mock company
    mock_company = {
        "id": "test-company-id",
        "name": "Test Company",
        "website": "https://test.com",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    # Mock created contact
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

            contact = await contact_manager.create_contact(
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

        contact = await contact_manager.create_contact(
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
        await contact_manager.create_contact(
            first_name="",
            last_name="Smith"
        )


@pytest.mark.asyncio
async def test_create_contact_without_last_name():
    """Test that creating contact without last name fails"""
    with pytest.raises(ValidationException, match="Last name is required"):
        await contact_manager.create_contact(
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
            await contact_manager.create_contact(
                first_name="Jane",
                last_name="Smith",
                company_id=str(uuid4())  # Non-existent company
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
                await contact_manager.create_contact(
                    first_name="John",
                    last_name="Doe",
                    email="jane@test.com",  # Same email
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
                await contact_manager.create_contact(
                    first_name="John",
                    last_name="Doe",
                    linkedin_url="https://linkedin.com/in/janesmith",  # Same LinkedIn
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

        contact = await contact_manager.get_contact("test-contact-id")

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
            await contact_manager.get_contact(str(uuid4()))


@pytest.mark.asyncio
async def test_get_contact_empty_id():
    """Test that getting contact with empty ID fails"""
    with pytest.raises(ValidationException, match="Contact ID is required"):
        await contact_manager.get_contact("")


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

        # Search for "jan"
        result = await contact_manager.search_contacts(name="jan")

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

        result = await contact_manager.search_contacts(company_id="test-company-id")

        assert result["count"] == 1
        assert result["contacts"][0]["company_id"] == "test-company-id"


@pytest.mark.asyncio
async def test_get_company_contacts():
    """Test getting all contacts at a company"""
    mock_contacts = [
        {
            "id": "contact-1",
            "first_name": "Jane",
            "last_name": "Smith",
            "company_id": "test-company-id"
        },
        {
            "id": "contact-2",
            "first_name": "John",
            "last_name": "Doe",
            "company_id": "test-company-id"
        }
    ]

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_contacts_by_company = AsyncMock(return_value=mock_contacts)

        contacts = await contact_manager.get_company_contacts("test-company-id")

        assert len(contacts) == 2
        for contact in contacts:
            assert contact["company_id"] == "test-company-id"


@pytest.mark.asyncio
async def test_get_company_contacts_empty_id():
    """Test that getting contacts with empty company ID fails"""
    with pytest.raises(ValidationException, match="Company ID is required"):
        await contact_manager.get_company_contacts("")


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

        updated = await contact_manager.update_contact(
            "test-contact-id",
            title="Senior Engineer",
            phone="+1-555-0100",
            notes="Promoted"
        )

        assert updated["title"] == "Senior Engineer"
        assert updated["phone"] == "+1-555-0100"
        assert updated["notes"] == "Promoted"
        assert updated["first_name"] == "Jane"  # Unchanged


@pytest.mark.asyncio
async def test_update_contact_not_found():
    """Test that updating non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_manager.update_contact(str(uuid4()), title="Manager")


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
                await contact_manager.update_contact(
                    "test-contact-id",
                    company_id=str(uuid4())  # Non-existent company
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
            await contact_manager.update_contact(
                "contact-2",
                email="jane@test.com"  # Same as contact1
            )


@pytest.mark.asyncio
async def test_delete_contact():
    """Test deleting a contact"""
    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.delete_contact = AsyncMock(return_value=True)

        result = await contact_manager.delete_contact("test-contact-id")
        assert result is True

        mock_contacts_dao.delete_contact.assert_called_once_with("test-contact-id")


@pytest.mark.asyncio
async def test_delete_contact_not_found():
    """Test that deleting non-existent contact raises ResourceNotFoundException"""
    from uuid import uuid4

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.delete_contact = AsyncMock(return_value=False)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_manager.delete_contact(str(uuid4()))


# ============================================
# CONTACT TRACKING TESTS
# ============================================

@pytest.mark.asyncio
async def test_track_contact():
    """Test tracking a contact"""
    mock_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": "test-company-id"
    }

    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "researching",
        "notes": "Potential lead",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_relations_dao.track_contact = AsyncMock(return_value=mock_tracking)

            tracking = await contact_manager.track_contact(
                user_id="test-user-id",
                contact_id="test-contact-id",
                status="researching",
                notes="Potential lead"
            )

            assert tracking["user_id"] == "test-user-id"
            assert tracking["contact_id"] == "test-contact-id"
            assert tracking["status"] == "researching"
            assert tracking["notes"] == "Potential lead"


@pytest.mark.asyncio
async def test_track_contact_invalid_status():
    """Test that tracking with invalid status fails"""
    mock_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith"
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)

        with pytest.raises(ValidationException, match="Invalid status"):
            await contact_manager.track_contact(
                user_id="test-user-id",
                contact_id="test-contact-id",
                status="invalid_status"
            )


@pytest.mark.asyncio
async def test_track_contact_not_found():
    """Test that tracking non-existent contact fails"""
    from uuid import uuid4

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_manager.track_contact(
                user_id="test-user-id",
                contact_id=str(uuid4())
            )


@pytest.mark.asyncio
async def test_untrack_contact():
    """Test untracking a contact"""
    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.untrack_contact = AsyncMock(return_value=True)

        result = await contact_manager.untrack_contact("test-user-id", "test-contact-id")
        assert result is True


@pytest.mark.asyncio
async def test_update_contact_tracking():
    """Test updating contact tracking status"""
    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "outreach_sent",
        "notes": "Sent LinkedIn message",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=mock_tracking)

        updated = await contact_manager.update_contact_tracking(
            user_id="test-user-id",
            contact_id="test-contact-id",
            status="outreach_sent",
            notes="Sent LinkedIn message"
        )

        assert updated["status"] == "outreach_sent"
        assert updated["notes"] == "Sent LinkedIn message"


@pytest.mark.asyncio
async def test_update_contact_tracking_invalid_status():
    """Test that updating with invalid status fails"""
    with pytest.raises(ValidationException, match="Invalid status"):
        await contact_manager.update_contact_tracking(
            user_id="test-user-id",
            contact_id="test-contact-id",
            status="invalid_status"
        )


@pytest.mark.asyncio
async def test_update_contact_tracking_not_tracked():
    """Test that updating non-tracked contact fails"""
    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact tracking not found"):
            await contact_manager.update_contact_tracking(
                user_id="test-user-id",
                contact_id="test-contact-id",
                status="outreach_sent"
            )


@pytest.mark.asyncio
async def test_record_contact_outreach():
    """Test recording contact outreach"""
    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "outreach_sent",
        "last_contact_date": datetime.now(),
        "notes": "Sent intro email",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=mock_tracking)

        updated = await contact_manager.record_contact_outreach(
            user_id="test-user-id",
            contact_id="test-contact-id",
            notes="Sent intro email"
        )

        assert updated["status"] == "outreach_sent"
        assert updated["last_contact_date"] is not None
        assert updated["notes"] == "Sent intro email"


@pytest.mark.asyncio
async def test_schedule_followup():
    """Test scheduling followup with a contact"""
    followup_date = datetime.now() + timedelta(days=7)
    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "next_followup_date": followup_date,
        "notes": "Follow up next week",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=mock_tracking)

        updated = await contact_manager.schedule_followup(
            user_id="test-user-id",
            contact_id="test-contact-id",
            followup_date=followup_date,
            notes="Follow up next week"
        )

        assert updated["next_followup_date"] is not None
        assert updated["notes"] == "Follow up next week"


@pytest.mark.asyncio
async def test_get_tracked_contacts():
    """Test getting all tracked contacts"""
    mock_tracked = [
        {
            "user_id": "test-user-id",
            "contact_id": "contact-1",
            "status": "researching"
        },
        {
            "user_id": "test-user-id",
            "contact_id": "contact-2",
            "status": "outreach_sent"
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_user_contacts = AsyncMock(return_value=mock_tracked)

        tracked = await contact_manager.get_tracked_contacts("test-user-id")

        assert len(tracked) == 2


@pytest.mark.asyncio
async def test_get_tracked_contacts_filtered_by_status():
    """Test getting tracked contacts filtered by status"""
    mock_leads = [
        {
            "user_id": "test-user-id",
            "contact_id": "contact-2",
            "status": "lead"
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_user_contacts = AsyncMock(return_value=mock_leads)

        leads = await contact_manager.get_tracked_contacts("test-user-id", status="lead")

        assert len(leads) == 1
        assert leads[0]["status"] == "lead"


@pytest.mark.asyncio
async def test_get_contacts_needing_followup():
    """Test getting contacts needing followup"""
    mock_needing_followup = [
        {
            "user_id": "test-user-id",
            "contact_id": "contact-1",
            "status": "outreach_sent",
            "next_followup_date": datetime.now() - timedelta(days=1)
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_contacts_needing_followup = AsyncMock(return_value=mock_needing_followup)

        needing_followup = await contact_manager.get_contacts_needing_followup("test-user-id")

        # Should only get overdue contact
        assert len(needing_followup) == 1
        assert needing_followup[0]["contact_id"] == "contact-1"


# ============================================
# APOLLO INTEGRATION TESTS
# ============================================

@pytest.mark.asyncio
async def test_search_apollo_people():
    """Test searching people in Apollo (free search)"""
    mock_apollo_results = {
        "people": [
            {
                "id": "apollo-person-1",
                "first_name": "Jane",
                "last_name": "Smith",
                "title": "Engineering Manager",
                "organization_name": "Stripe",
                "city": "San Francisco",
                "state": "CA"
            },
            {
                "id": "apollo-person-2",
                "first_name": "John",
                "last_name": "Doe",
                "title": "Senior Engineer",
                "organization_name": "Stripe",
                "city": "Seattle",
                "state": "WA"
            }
        ],
        "pagination": {
            "page": 1,
            "per_page": 25,
            "total": 2
        }
    }

    with patch('melting.connectors.apollo_client.apollo_client') as mock_apollo:
        mock_apollo.search_people = AsyncMock(return_value=mock_apollo_results)

        # Call manager
        result = await contact_manager.search_apollo_people(
            user_id="test-user-id",
            person_titles=["Engineering Manager"],
            page=1,
            per_page=25
        )

        # Assertions
        assert len(result["people"]) == 2
        assert result["people"][0]["first_name"] == "Jane"
        assert result["people"][1]["first_name"] == "John"
        assert result["pagination"]["total"] == 2

        # Verify Apollo was called (free search - no credit check)
        mock_apollo.search_people.assert_called_once_with(
            organization_ids=None,
            person_titles=["Engineering Manager"],
            person_locations=None,
            page=1,
            per_page=25
        )


@pytest.mark.asyncio
async def test_search_apollo_people_empty_user_id():
    """Test searching with empty user ID fails"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await contact_manager.search_apollo_people(user_id="")


@pytest.mark.asyncio
async def test_enrich_contact_from_apollo():
    """Test enriching contact with Apollo data"""
    # Mock existing contact
    mock_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@stripe.com",
        "company_id": "test-company-id",
        "source_metadata": {}
    }

    # Mock company with domain (as object with domain attribute)
    from unittest.mock import MagicMock
    mock_company = MagicMock()
    mock_company.id = "test-company-id"
    mock_company.name = "Stripe"
    mock_company.domain = "stripe.com"

    # Mock Apollo enrichment response
    mock_apollo_data = {
        "id": "apollo-person-123",
        "email": "jane.smith@stripe.com",
        "phone_numbers": ["+1-555-0100"],
        "title": "Engineering Manager",
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "city": "San Francisco",
        "state": "CA",
        "country": "USA"
    }

    # Mock updated contact
    mock_updated = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane.smith@stripe.com",
        "phone": "+1-555-0100",
        "title": "Engineering Manager",
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "location": "San Francisco, CA, USA",
        "company_id": "test-company-id",
        "source_metadata": {
            "apollo_person_id": "apollo-person-123",
            "enriched_at": datetime.now().isoformat()
        }
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        with patch('melting.core.dao.companies_dao.companies_dao') as mock_companies_dao:
            with patch('melting.connectors.apollo_client.apollo_client') as mock_apollo:
                mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
                mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
                mock_apollo.enrich_person = AsyncMock(return_value=mock_apollo_data)
                mock_contacts_dao.update_contact = AsyncMock(return_value=mock_updated)

                # Call manager
                result = await contact_manager.enrich_contact_from_apollo(
                    contact_id="test-contact-id",
                    user_id="test-user-id",
                    reveal_phone_number=True
                )

                # Assertions
                assert result["email"] == "jane.smith@stripe.com"
                assert result["phone"] == "+1-555-0100"
                assert result["title"] == "Engineering Manager"
                assert result["location"] == "San Francisco, CA, USA"
                assert result["source_metadata"]["apollo_person_id"] == "apollo-person-123"

                # Verify calls
                mock_contacts_dao.get_by_id.assert_called_once_with("test-contact-id")
                mock_apollo.enrich_person.assert_called_once()
                mock_contacts_dao.update_contact.assert_called_once()


@pytest.mark.asyncio
async def test_enrich_contact_from_apollo_contact_not_found():
    """Test enriching non-existent contact fails"""
    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_manager.enrich_contact_from_apollo(
                contact_id="nonexistent-id",
                user_id="test-user-id"
            )


@pytest.mark.asyncio
async def test_enrich_contact_from_apollo_empty_user_id():
    """Test enriching with empty user ID fails"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await contact_manager.enrich_contact_from_apollo(
            contact_id="test-contact-id",
            user_id=""
        )


@pytest.mark.asyncio
async def test_create_contact_from_apollo():
    """Test creating contact from Apollo person ID"""
    # Mock Apollo enrichment response
    mock_apollo_data = {
        "id": "apollo-person-123",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@stripe.com",
        "phone_numbers": ["+1-555-0100", "+1-555-0101"],
        "title": "Engineering Manager",
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "city": "San Francisco",
        "state": "CA",
        "country": "USA"
    }

    # Mock created contact
    mock_created_contact = {
        "id": "new-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@stripe.com",
        "phone": "+1-555-0100",
        "title": "Engineering Manager",
        "linkedin_url": "https://linkedin.com/in/janesmith",
        "location": "San Francisco, CA, USA",
        "company_id": "test-company-id",
        "source": "apollo",
        "source_metadata": {
            "apollo_person_id": "apollo-person-123",
            "enriched_at": datetime.now().isoformat()
        }
    }

    with patch('melting.connectors.apollo_client.apollo_client') as mock_apollo:
        with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
            with patch('melting.core.dao.companies_dao.companies_dao') as mock_companies_dao:
                mock_apollo.enrich_person = AsyncMock(return_value=mock_apollo_data)
                mock_contacts_dao.get_by_email = AsyncMock(return_value=None)
                mock_contacts_dao.get_by_linkedin_url = AsyncMock(return_value=None)
                mock_contacts_dao.create_contact = AsyncMock(return_value=mock_created_contact)

                # Mock company validation in create_contact
                from unittest.mock import MagicMock
                mock_company_obj = MagicMock()
                mock_company_obj.id = "test-company-id"
                mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company_obj)

                # Call manager
                result = await contact_manager.create_contact_from_apollo(
                    apollo_person_id="apollo-person-123",
                    user_id="test-user-id",
                    company_id="test-company-id",
                    reveal_phone_number=True
                )

                # Assertions
                assert result["first_name"] == "Jane"
                assert result["last_name"] == "Smith"
                assert result["email"] == "jane@stripe.com"
                assert result["phone"] == "+1-555-0100"
                assert result["title"] == "Engineering Manager"
                assert result["location"] == "San Francisco, CA, USA"
                assert result["source"] == "apollo"
                assert result["source_metadata"]["apollo_person_id"] == "apollo-person-123"

                # Verify Apollo was called with person_id
                mock_apollo.enrich_person.assert_called_once()
                call_kwargs = mock_apollo.enrich_person.call_args[1]
                assert call_kwargs["user_id"] == "test-user-id"
                assert call_kwargs["person_id"] == "apollo-person-123"


@pytest.mark.asyncio
async def test_create_contact_from_apollo_empty_apollo_id():
    """Test creating contact with empty Apollo person ID fails"""
    with pytest.raises(ValidationException, match="Apollo person ID is required"):
        await contact_manager.create_contact_from_apollo(
            apollo_person_id="",
            user_id="test-user-id"
        )


@pytest.mark.asyncio
async def test_create_contact_from_apollo_empty_user_id():
    """Test creating contact with empty user ID fails"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await contact_manager.create_contact_from_apollo(
            apollo_person_id="apollo-person-123",
            user_id=""
        )
