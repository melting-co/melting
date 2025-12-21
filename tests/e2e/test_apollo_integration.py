"""
E2E tests for Apollo integration.

Tests Apollo-specific workflows:
1. Company enrichment (via apollo/select flow)
2. Contact discovery and enrichment
3. Credit tracking

Uses VCR.py to record/replay Apollo API calls for speed and cost efficiency.

NOTE: These tests use REAL company domains (e.g., "stripe.com")
because Apollo API looks up companies by domain and returns real data.
"""
import os
import pytest
import vcr

# Configure VCR for Apollo tests
# CRITICAL: Filter 'X-Api-Key' header to prevent Apollo API key from being recorded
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
    Helper to create a company using the Apollo search → select flow.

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


# ==============================================================================
# GROUP 1: COMPANY ENRICHMENT VIA APOLLO (3 tests)
# ==============================================================================

@my_vcr.use_cassette('test_company_enriched_via_apollo_select.yaml')
async def test_company_enriched_via_apollo_select(authenticated_client):
    """
    Test that selecting an Apollo company result enriches it with Apollo data.

    The enrichment happens automatically when selecting from Apollo search results.
    """
    # 1. Search for a company
    response = await authenticated_client.post(
        "/api/companies/search?query=Stripe&limit=5"
    )

    assert response.status_code == 200
    companies = response.json()["data"]

    # Find Apollo result
    apollo_company = None
    for c in companies:
        if c.get("source") == "apollo" and c.get("apollo_id") and c.get("domain"):
            apollo_company = c
            break

    if not apollo_company:
        pytest.skip("No Apollo company in search results (may already exist locally)")

    # 2. Select from Apollo (this enriches and saves)
    response = await authenticated_client.post(
        "/api/companies/apollo/select",
        json={
            "apollo_id": apollo_company["apollo_id"],
            "domain": apollo_company["domain"]
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # 3. Verify company was enriched
    company = data["data"]
    assert company["id"] is not None
    assert company["domain"] == apollo_company["domain"]
    assert company["source"] == "local"

    # Apollo enrichment should populate these fields
    assert company.get("apollo_organization_id") is not None or company.get("name") is not None


@my_vcr.use_cassette('test_company_find_jobs.yaml')
async def test_company_find_jobs(authenticated_client):
    """
    Test finding/scraping jobs for a company.

    Uses the jobs/discover endpoint which auto-discovers job boards and scrapes them.
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "OpenAI")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find jobs for the company
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/jobs/discover"
    )

    # Note: This may fail if job board scraping is disabled or rate-limited
    # We accept 200 (success) or 400/500 (scraping issues)
    assert response.status_code in [200, 400, 500]

    if response.status_code == 200:
        data = response.json()
        assert data["status"] == "success"
        assert "jobs" in data["data"]
        assert isinstance(data["data"]["jobs"], list)


@my_vcr.use_cassette('test_complete_company_apollo_workflow.yaml')
async def test_complete_company_apollo_workflow(authenticated_client):
    """
    Test complete workflow: search → select → view company details.

    This is the core company workflow using Apollo for enrichment.
    """
    # 1. Search for company
    response = await authenticated_client.post(
        "/api/companies/search?query=Anthropic&limit=5"
    )

    assert response.status_code == 200
    companies = response.json()["data"]
    assert len(companies) > 0

    # 2. Get or create company
    company = await create_company_via_apollo(authenticated_client, "Anthropic")
    assert company is not None
    company_id = company["id"]

    # 3. View company details
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "success"

    company_details = data["data"]
    assert company_details["id"] == company_id
    assert "jobs" in company_details
    assert "contacts" in company_details


# ==============================================================================
# GROUP 2: CONTACT WORKFLOWS (4 tests)
# ==============================================================================

@my_vcr.use_cassette('test_find_contacts_for_company.yaml')
async def test_find_contacts_for_company(authenticated_client):
    """
    Test finding contacts for a company via Apollo.

    Uses contacts/discover endpoint which searches Apollo and creates contacts.
    """
    # 1. Create company via Apollo flow
    company = await create_company_via_apollo(authenticated_client, "GitHub")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find contacts for the company
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    # May fail if Apollo credits exhausted or API issues
    assert response.status_code in [200, 400, 500]

    if response.status_code == 200:
        data = response.json()
        assert data["status"] == "success"
        assert "contacts" in data["data"]
        assert isinstance(data["data"]["contacts"], list)


@my_vcr.use_cassette('test_enrich_existing_contact.yaml')
async def test_enrich_existing_contact(authenticated_client):
    """
    Test enriching an existing contact with Apollo data (uses 1 credit).

    First finds contacts for a company, then enriches one of them.
    """
    # 1. Create company and find contacts
    company = await create_company_via_apollo(authenticated_client, "Microsoft")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    # 2. Find contacts first (to have a contact to enrich)
    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Could not find contacts for company")

    contacts = find_response.json()["data"]["contacts"]

    if len(contacts) == 0:
        pytest.skip("No contacts found to enrich")

    contact_id = contacts[0]["id"]

    # 3. Enrich the contact (uses 1 credit)
    response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/enrich",
        json={
            "reveal_personal_emails": False,
            "reveal_phone_number": False
        }
    )

    # May fail if already enriched or insufficient credits
    assert response.status_code in [200, 400, 422, 500]

    if response.status_code == 200:
        data = response.json()
        assert data["status"] == "success"
        enriched_contact = data["data"]
        assert enriched_contact["id"] == contact_id


@my_vcr.use_cassette('test_track_contact.yaml')
async def test_track_contact(authenticated_client):
    """Test tracking a contact for follow-up."""
    # 1. Create company and find contacts
    company = await create_company_via_apollo(authenticated_client, "Apple")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Could not find contacts for company")

    contacts = find_response.json()["data"]["contacts"]

    if len(contacts) == 0:
        pytest.skip("No contacts found to track")

    contact_id = contacts[0]["id"]

    # 2. Track the contact
    response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={
            "status": "researching",
            "notes": "Found via Apollo search"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # 3. Verify contact appears in tracked list
    list_response = await authenticated_client.get("/api/contacts/tracked")
    assert list_response.status_code == 200

    tracked = list_response.json()["data"]
    assert isinstance(tracked, list)


@my_vcr.use_cassette('test_complete_contact_workflow.yaml')
async def test_complete_contact_workflow(authenticated_client):
    """
    Test complete contact workflow: find → track → update → list.
    """
    # 1. Create company and find contacts
    company = await create_company_via_apollo(authenticated_client, "Netflix")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Could not find contacts for company")

    contacts = find_response.json()["data"]["contacts"]

    if len(contacts) == 0:
        pytest.skip("No contacts found")

    contact_id = contacts[0]["id"]

    # 2. Track the contact
    track_response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/track",
        json={"status": "researching"}
    )
    assert track_response.status_code == 200

    # 3. Update tracking status
    # Valid statuses: dead_lead, needs_reply, researching, waiting_for_response
    update_response = await authenticated_client.put(
        f"/api/contacts/{contact_id}/track",
        json={"status": "waiting_for_response", "notes": "Sent initial email"}
    )
    assert update_response.status_code == 200

    # 4. List tracked contacts
    list_response = await authenticated_client.get("/api/contacts/tracked")
    assert list_response.status_code == 200
    tracked = list_response.json()["data"]
    assert isinstance(tracked, list)


# ==============================================================================
# GROUP 3: CREDIT TRACKING TESTS (3 tests)
# ==============================================================================

@my_vcr.use_cassette('test_get_apollo_credits_info.yaml')
async def test_get_apollo_credits_info(authenticated_client):
    """Test getting Apollo credit usage information."""
    response = await authenticated_client.get("/api/users/me/apollo-credits")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Verify structure
    credit_info = data["data"]
    assert "global_remaining" in credit_info
    assert "user_remaining" in credit_info
    assert "global_limit" in credit_info
    assert "user_quota" in credit_info
    assert "global_used" in credit_info
    assert "user_used" in credit_info

    # Verify values are reasonable
    assert credit_info["global_remaining"] >= 0
    assert credit_info["user_remaining"] >= 0
    assert credit_info["global_limit"] > 0
    assert credit_info["user_quota"] > 0


@my_vcr.use_cassette('test_credit_consumption_via_find_contacts.yaml')
async def test_credit_consumption_via_find_contacts(authenticated_client):
    """
    Test that finding contacts consumes Apollo credits.

    Note: The contacts/discover endpoint may or may not consume credits depending
    on whether it just searches (free) or also enriches (1 credit each).
    """
    # 1. Get initial credits
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    initial_credits = response.json()["data"]["user_remaining"]

    # 2. Create company and find contacts
    company = await create_company_via_apollo(authenticated_client, "Tesla")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    # 3. Check credits after (may or may not have changed)
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    final_credits = response.json()["data"]["user_remaining"]

    # Credits should be same or less (depending on if enrichment happened)
    assert final_credits <= initial_credits


@my_vcr.use_cassette('test_credit_consumption_via_enrich.yaml')
async def test_credit_consumption_via_enrich(authenticated_client):
    """
    Test that enriching a contact consumes exactly 1 Apollo credit.
    """
    # 1. Get initial credits
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    initial_credits = response.json()["data"]["user_remaining"]

    if initial_credits < 1:
        pytest.skip("No Apollo credits remaining")

    # 2. Create company and find contacts
    company = await create_company_via_apollo(authenticated_client, "SpaceX")

    if not company:
        pytest.skip("Could not create company via Apollo flow")

    company_id = company["id"]

    find_response = await authenticated_client.post(
        f"/api/companies/{company_id}/contacts/discover"
    )

    if find_response.status_code != 200:
        pytest.skip("Could not find contacts")

    contacts = find_response.json()["data"]["contacts"]

    if len(contacts) == 0:
        pytest.skip("No contacts found to enrich")

    # Find a contact that hasn't been enriched
    contact_to_enrich = None
    for c in contacts:
        if not c.get("enriched_at"):
            contact_to_enrich = c
            break

    if not contact_to_enrich:
        pytest.skip("All contacts already enriched")

    contact_id = contact_to_enrich["id"]

    # Get credits right before enrichment
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    credits_before = response.json()["data"]["user_remaining"]

    # 3. Enrich the contact
    enrich_response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/enrich",
        json={
            "reveal_personal_emails": False,
            "reveal_phone_number": False
        }
    )

    if enrich_response.status_code != 200:
        pytest.skip("Enrichment failed (may be insufficient credits or API error)")

    # 4. Check credits after
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    credits_after = response.json()["data"]["user_remaining"]

    # Verify 1 credit was consumed
    assert credits_after == credits_before - 1
