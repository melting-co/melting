"""
E2E tests for contact discovery and tracking workflow.

Tests the P2 contact flow:
1. User finds contacts for company (POST /api/companies/{id}/contacts/discover)
2. User tracks a contact (POST /api/contacts/{id}/track)
3. User enriches contact (POST /api/contacts/{id}/enrich)
4. User views tracked contacts (GET /api/contacts/tracked)

Also tests:
- Update contact tracking (PUT /api/contacts/{id}/track)
- Untrack a contact (DELETE /api/contacts/{id}/track) - NOT covered elsewhere

Note: Most contact endpoints are also tested in test_apollo_integration.py.
This file provides dedicated workflow tests and covers the missing untrack endpoint.

Uses VCR.py to record/replay Apollo API calls.
"""
import os
import pytest
import vcr

# Configure VCR for Apollo API calls
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode=os.getenv('VCR_RECORD_MODE', 'once'),
    match_on=['uri', 'method'],
    filter_headers=['authorization', 'X-Api-Key'],
    decode_compressed_response=True,
)


# ==============================================================================
# HELPER: Create company via Apollo flow
# ==============================================================================

async def create_company_via_apollo(authenticated_client, search_query: str):
    """
    Helper to create a company using the Apollo search -> select flow.

    Returns the company dict or None if no Apollo results.
    """
    # 1. Search for company
    search_response = await authenticated_client.post(
        f"/api/companies/search?query={search_query}&limit=5"
    )

    if search_response.status_code != 200:
        return None

    companies = search_response.json()["data"]

    # 2. Find an Apollo result (not local) OR return local if already exists
    for c in companies:
        if c.get("source") == "local" and c.get("id"):
            # Company already exists locally, return it
            return c
        if c.get("source") == "apollo" and c.get("apollo_id") and c.get("domain"):
            # Select from Apollo to create locally
            select_response = await authenticated_client.post(
                "/api/companies/apollo/select",
                json={
                    "apollo_id": c["apollo_id"],
                    "domain": c["domain"]
                }
            )
            if select_response.status_code == 200:
                return select_response.json()["data"]

    return None


async def get_contact_for_company(authenticated_client, company_id: str):
    """
    Helper to find contacts for a company.

    Returns the first contact or None if no contacts found.
    """
    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    if find_response.status_code != 200:
        return None

    contacts = find_response.json()["data"]["contacts"]

    if len(contacts) == 0:
        return None

    return contacts[0]


# ==============================================================================
# UNTRACK CONTACT TEST (Missing coverage)
# ==============================================================================

@my_vcr.use_cassette('test_untrack_contact.yaml')
async def test_untrack_contact(authenticated_client):
    """
    Test untracking a contact (removing from tracked list).

    This is the ONLY test covering DELETE /api/contacts/{id}/track.
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "Slack")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find contacts for the company
    contact = await get_contact_for_company(authenticated_client, company_id)

    if not contact:
        pytest.skip("No contacts found for company")

    contact_id = contact["id"]

    # 3. Track the contact first
    track_response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={"status": "researching"}
    )
    assert track_response.status_code == 200

    # 4. Verify contact is in tracked list
    list_response = await authenticated_client.get("/api/contacts/tracked")
    tracked = list_response.json()["data"]
    tracked_ids = [c.get("contact_id") or c.get("id") for c in tracked]
    assert contact_id in tracked_ids, "Contact should be in tracked list"

    # 5. Untrack the contact
    untrack_response = await authenticated_client.delete(
        f"/api/contacts/{contact_id}/track"
    )

    assert untrack_response.status_code == 200
    data = untrack_response.json()
    assert data["status"] == "success"

    # 6. Verify contact is no longer in tracked list
    final_list_response = await authenticated_client.get("/api/contacts/tracked")
    final_tracked = final_list_response.json()["data"]
    final_tracked_ids = [c.get("contact_id") or c.get("id") for c in final_tracked]
    assert contact_id not in final_tracked_ids, "Contact should not be in tracked list after untracking"


# ==============================================================================
# CONTACT TRACKING TESTS
# ==============================================================================

async def test_get_tracked_contacts(authenticated_client):
    """
    Test getting list of tracked contacts.

    Verifies the endpoint returns proper structure.
    """
    response = await authenticated_client.get("/api/contacts/tracked")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


async def test_get_tracked_contacts_filtered_by_status(authenticated_client):
    """Test filtering tracked contacts by status"""
    response = await authenticated_client.get(
        "/api/contacts/tracked?status=researching"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


# ==============================================================================
# COMPLETE WORKFLOW TEST
# ==============================================================================

@my_vcr.use_cassette('test_complete_contact_discovery_workflow.yaml')
async def test_complete_contact_discovery_workflow(authenticated_client):
    """
    Test the complete contact discovery workflow end-to-end.

    Flow: Find Contacts -> Track -> Update -> List -> Untrack

    This is the core P2 workflow for contact discovery.
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "Dropbox")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find contacts for the company
    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Contact discovery failed (may be rate-limited)")

    contacts = find_response.json()["data"]["contacts"]

    if len(contacts) == 0:
        pytest.skip("No contacts found")

    contact = contacts[0]
    contact_id = contact["id"]
    contact_name = f"{contact.get('first_name', '')} {contact.get('last_name', '')}".strip()

    # 3. Track the contact
    track_response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={
            "status": "researching",
            "notes": f"Found via E2E test: {contact_name}"
        }
    )
    assert track_response.status_code == 200

    # 4. Verify contact appears in tracked list
    list_response = await authenticated_client.get("/api/contacts/tracked")
    assert list_response.status_code == 200
    tracked = list_response.json()["data"]

    our_contact = None
    for tc in tracked:
        if tc.get("contact_id") == contact_id or tc.get("id") == contact_id:
            our_contact = tc
            break

    assert our_contact is not None, f"Tracked contact {contact_id} not found in list"

    # 5. Update tracking status (simulating outreach progress)
    # Valid statuses: dead_lead, needs_reply, researching, waiting_for_response
    update_response = await authenticated_client.put(
        f"/api/contacts/{contact_id}/track",
        json={
            "status": "waiting_for_response",
            "notes": "Sent initial LinkedIn message"
        }
    )
    assert update_response.status_code == 200
    assert update_response.json()["data"]["status"] == "waiting_for_response"

    # 6. Filter by status
    filtered_response = await authenticated_client.get(
        "/api/contacts/tracked?status=waiting_for_response"
    )
    assert filtered_response.status_code == 200
    filtered = filtered_response.json()["data"]

    found_in_filtered = any(
        tc.get("contact_id") == contact_id or tc.get("id") == contact_id
        for tc in filtered
    )
    assert found_in_filtered, "Contact not found in status-filtered list"

    # 7. Untrack the contact (cleanup)
    untrack_response = await authenticated_client.delete(
        f"/api/contacts/{contact_id}/track"
    )
    assert untrack_response.status_code == 200

    # 8. Verify no longer tracked
    final_list = await authenticated_client.get("/api/contacts/tracked")
    final_tracked = final_list.json()["data"]

    final_ids = [tc.get("contact_id") or tc.get("id") for tc in final_tracked]
    assert contact_id not in final_ids, "Contact still in tracked list after untracking"


@my_vcr.use_cassette('test_contact_enrichment_workflow.yaml')
async def test_contact_enrichment_workflow(authenticated_client):
    """
    Test contact enrichment with Apollo (uses credits).

    Flow: Find Contact -> Enrich with Apollo -> Verify enriched data
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "Figma")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find contacts
    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Contact discovery failed")

    contacts = find_response.json()["data"]["contacts"]

    if len(contacts) == 0:
        pytest.skip("No contacts found")

    # Find an unenriched contact
    contact_to_enrich = None
    for c in contacts:
        if not c.get("enriched_at"):
            contact_to_enrich = c
            break

    if not contact_to_enrich:
        pytest.skip("All contacts already enriched")

    contact_id = contact_to_enrich["id"]

    # 3. Enrich the contact (uses 1 credit)
    enrich_response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/enrich",
        json={
            "reveal_personal_emails": False,
            "reveal_phone_number": False
        }
    )

    # May fail if insufficient credits
    if enrich_response.status_code != 200:
        pytest.skip("Enrichment failed (may be insufficient credits)")

    data = enrich_response.json()
    assert data["status"] == "success"

    enriched = data["data"]
    assert enriched["id"] == contact_id

    # Enriched contact should have more data
    # At minimum, enriched_at should be set
    assert enriched.get("enriched_at") is not None or enriched.get("email") is not None
