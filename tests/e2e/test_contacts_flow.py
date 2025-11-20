"""E2E tests for contacts API endpoints"""
from datetime import datetime, timedelta
from .test_helpers import unique_name, unique_email


async def test_create_contact(authenticated_client):
    """Test creating a new contact"""
    # Create a company first
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TestCompany")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create contact
    email = unique_email("jane.smith")
    response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": "Smith",
            "email": email,
            "phone": "+1-555-0100",
            "title": "Engineering Manager",
            "company_id": company_id,
            "linkedin_url": f"https://linkedin.com/in/janesmith-{unique_name('')}",
            "source": "apollo",
            "source_metadata": {"apollo_person_id": "abc123"},
            "location": "San Francisco, CA",
            "bio": "Experienced engineering leader",
            "notes": "Met at conference"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["first_name"] == "Jane"
    assert data["data"]["last_name"] == "Smith"
    assert data["data"]["email"] == email
    assert data["data"]["title"] == "Engineering Manager"
    assert data["data"]["company_id"] == company_id
    assert "id" in data["data"]


async def test_create_contact_minimal(authenticated_client):
    """Test creating contact with only required fields"""
    response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "John",
            "last_name": "Doe"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["first_name"] == "John"
    assert data["data"]["last_name"] == "Doe"
    assert data["data"]["email"] is None
    assert data["data"]["company_id"] is None


async def test_create_contact_without_first_name(authenticated_client):
    """Test that creating contact without first name fails"""
    response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "",
            "last_name": "Smith"
        }
    )

    assert response.status_code == 400
    data = response.json()
    assert data["status"] == "failed"


async def test_create_contact_duplicate_email(authenticated_client):
    """Test that duplicate email is rejected"""
    email = unique_email("duplicate")

    # Create first contact
    await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": "Smith",
            "email": email
        }
    )

    # Try to create another with same email
    response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "John",
            "last_name": "Doe",
            "email": email
        }
    )

    assert response.status_code == 400
    data = response.json()
    assert data["status"] == "failed"


async def test_get_contact_by_id(authenticated_client):
    """Test retrieving contact by ID"""
    # Create contact
    email = unique_email("getbyid")
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": "Smith",
            "email": email
        }
    )
    contact_id = create_response.json()["data"]["id"]

    # Get contact
    response = await authenticated_client.get(f"/api/contacts/{contact_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["id"] == contact_id
    assert data["data"]["email"] == email


async def test_get_nonexistent_contact(authenticated_client):
    """Test getting non-existent contact returns 404"""
    response = await authenticated_client.get(
        "/api/contacts/00000000-0000-0000-0000-000000000000"
    )
    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_update_contact(authenticated_client):
    """Test updating a contact"""
    # Create contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": "Smith",
            "email": unique_email("update"),
            "title": "Engineer"
        }
    )
    contact_id = create_response.json()["data"]["id"]

    # Update contact
    response = await authenticated_client.put(
        f"/api/contacts/{contact_id}",
        json={
            "title": "Senior Engineer",
            "phone": "+1-555-0100",
            "notes": "Promoted"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["title"] == "Senior Engineer"
    assert data["data"]["phone"] == "+1-555-0100"
    assert data["data"]["notes"] == "Promoted"
    assert data["data"]["first_name"] == "Jane"  # Unchanged


async def test_delete_contact(authenticated_client):
    """Test deleting a contact"""
    # Create contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": "Smith",
            "email": unique_email("delete")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    # Delete contact
    response = await authenticated_client.delete(f"/api/contacts/{contact_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Verify contact is deleted
    get_response = await authenticated_client.get(f"/api/contacts/{contact_id}")
    assert get_response.status_code == 404


async def test_search_contacts_by_name(authenticated_client):
    """Test searching contacts by name"""
    search_term = unique_name("SearchContact")

    # Create test contacts
    await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": search_term,
            "last_name": "Smith"
        }
    )
    await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "John",
            "last_name": search_term
        }
    )

    # Search
    response = await authenticated_client.get(
        f"/api/contacts/search/query?name={search_term}"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] >= 2


async def test_search_contacts_by_company(authenticated_client):
    """Test searching contacts by company"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("CompanySearch")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create contacts at this company
    await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("Contact"),
            "company_id": company_id
        }
    )
    await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "John",
            "last_name": unique_name("Contact"),
            "company_id": company_id
        }
    )

    # Search by company
    response = await authenticated_client.get(
        f"/api/contacts/search/query?company_id={company_id}"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] >= 2


async def test_get_company_contacts(authenticated_client):
    """Test getting all contacts at a company"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("ContactListCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Create contacts
    await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("Employee"),
            "company_id": company_id
        }
    )
    await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "John",
            "last_name": unique_name("Employee"),
            "company_id": company_id
        }
    )

    # Get company contacts
    response = await authenticated_client.get(
        f"/api/contacts/company/{company_id}/list"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert len(data["data"]) >= 2
    for contact in data["data"]:
        assert contact["company_id"] == company_id


# ============================================
# CONTACT TRACKING TESTS
# ============================================

async def test_track_contact(authenticated_client):
    """Test tracking a contact"""
    # Create contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("Tracked")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    # Track contact
    response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={
            "status": "researching",
            "notes": "Potential lead"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["contact_id"] == contact_id
    assert data["data"]["status"] == "researching"
    assert data["data"]["notes"] == "Potential lead"


async def test_track_contact_invalid_status(authenticated_client):
    """Test that tracking with invalid status fails"""
    # Create contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("InvalidStatus")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    # Try to track with invalid status
    response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={
            "status": "invalid_status"
        }
    )

    assert response.status_code == 400
    data = response.json()
    assert data["status"] == "failed"


async def test_untrack_contact(authenticated_client):
    """Test untracking a contact"""
    # Create and track contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("Untrack")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={"status": "researching"}
    )

    # Untrack
    response = await authenticated_client.delete(f"/api/contacts/{contact_id}/track")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


async def test_update_contact_tracking(authenticated_client):
    """Test updating contact tracking status"""
    # Create and track contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("UpdateTracking")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={"status": "researching"}
    )

    # Update tracking
    response = await authenticated_client.put(
        f"/api/contacts/{contact_id}/track",
        json={
            "status": "outreach_sent",
            "notes": "Sent LinkedIn message"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "outreach_sent"
    assert data["data"]["notes"] == "Sent LinkedIn message"


async def test_get_tracked_contacts(authenticated_client):
    """Test getting all tracked contacts"""
    # Create and track multiple contacts
    contact1_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("TrackedList")
        }
    )
    contact1_id = contact1_response.json()["data"]["id"]

    contact2_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "John",
            "last_name": unique_name("TrackedList")
        }
    )
    contact2_id = contact2_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/contacts/{contact1_id}/track",
        json={"status": "researching"}
    )
    await authenticated_client.post(
        f"/api/contacts/{contact2_id}/track",
        json={"status": "lead"}
    )

    # Get all tracked contacts
    response = await authenticated_client.get("/api/contacts/tracked/list")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert len(data["data"]) >= 2

    contact_ids = [c["contact_id"] for c in data["data"]]
    assert contact1_id in contact_ids
    assert contact2_id in contact_ids


async def test_get_tracked_contacts_filtered(authenticated_client):
    """Test getting tracked contacts filtered by status"""
    # Create and track contacts with different statuses
    contact1_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("FilteredList")
        }
    )
    contact1_id = contact1_response.json()["data"]["id"]

    contact2_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "John",
            "last_name": unique_name("FilteredList")
        }
    )
    contact2_id = contact2_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/contacts/{contact1_id}/track",
        json={"status": "researching"}
    )
    await authenticated_client.post(
        f"/api/contacts/{contact2_id}/track",
        json={"status": "lead"}
    )

    # Get only "lead" contacts
    response = await authenticated_client.get("/api/contacts/tracked/list?status=lead")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Should contain at least our lead contact
    contact_ids = [c["contact_id"] for c in data["data"]]
    assert contact2_id in contact_ids

    # All returned contacts should have "lead" status
    for contact in data["data"]:
        assert contact["status"] == "lead"


async def test_record_outreach(authenticated_client):
    """Test recording contact outreach"""
    # Create and track contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("Outreach")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={"status": "researching"}
    )

    # Record outreach
    response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/outreach",
        json={"notes": "Sent intro email"}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "outreach_sent"
    assert data["data"]["last_contact_date"] is not None
    assert data["data"]["notes"] == "Sent intro email"


async def test_schedule_followup(authenticated_client):
    """Test scheduling followup with contact"""
    # Create and track contact
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("Followup")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={"status": "outreach_sent"}
    )

    # Schedule followup
    followup_date = (datetime.now() + timedelta(days=7)).isoformat()
    response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/followup",
        json={
            "followup_date": followup_date,
            "notes": "Follow up next week"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["next_followup_date"] is not None
    assert data["data"]["notes"] == "Follow up next week"


async def test_get_contacts_needing_followup(authenticated_client):
    """Test getting contacts with upcoming followup dates"""
    # Create and track contact with overdue followup
    create_response = await authenticated_client.post(
        "/api/contacts",
        json={
            "first_name": "Jane",
            "last_name": unique_name("NeedsFollowup")
        }
    )
    contact_id = create_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={"status": "outreach_sent"}
    )

    # Schedule followup in the past (overdue)
    overdue_date = (datetime.now() - timedelta(days=1)).isoformat()
    await authenticated_client.post(
        f"/api/contacts/{contact_id}/followup",
        json={"followup_date": overdue_date}
    )

    # Get contacts needing followup
    response = await authenticated_client.get("/api/contacts/followup/pending")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Should include our overdue contact
    contact_ids = [c["contact_id"] for c in data["data"]]
    assert contact_id in contact_ids
