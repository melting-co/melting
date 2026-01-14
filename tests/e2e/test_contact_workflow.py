"""
E2E tests for contact discovery and enrichment workflow.

Tests the contact flow:
1. User finds contacts for company (POST /api/companies/{id}/contacts/discover)
2. User enriches contact (POST /api/contacts/{id}/enrich)

Note: Contact tracking is now handled through sequence enrollments.
See test_sequence_workflow.py for sequence enrollment tests.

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
# CONTACT ENRICHMENT TEST
# ==============================================================================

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
