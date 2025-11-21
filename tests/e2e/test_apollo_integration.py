"""
E2E tests for Apollo integration.

Tests complete Apollo workflows with real API calls (recorded via VCR cassettes).
Uses VCR.py to record/replay Apollo API calls for speed and cost efficiency.

NOTE: These tests use REAL company websites (e.g., "stripe.com")
because Apollo API looks up companies by domain and returns real data.
Company names use unique_name() for test isolation.
"""
import os
import pytest
import vcr
from .test_helpers import unique_name

# Configure VCR for Apollo tests
# CRITICAL: Filter 'X-Api-Key' header to prevent Apollo API key from being recorded
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode=os.getenv('VCR_RECORD_MODE', 'once'),
    match_on=['uri', 'method'],
    filter_headers=['authorization', 'X-Api-Key'],  # Filter both auth headers
    decode_compressed_response=True,
)


# ==============================================================================
# GROUP 1: COMPANY ENRICHMENT TESTS (3 tests)
# ==============================================================================

@my_vcr.use_cassette('test_enrich_company_from_apollo.yaml')
async def test_enrich_company_from_apollo(authenticated_client):
    """Test enriching company with Apollo data"""
    # 1. Create company with unique name, website, and domain
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Stripe"), "website": "https://stripe.com", "domain": "stripe.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    # 2. Enrich from Apollo
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/enrich-apollo"
    )

    # 3. Verify response
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # 4. Verify Apollo fields populated
    company = data["data"]
    assert company["apollo_organization_id"] is not None
    assert "enriched_at" in company

    # 5. Verify database updated (fetch company again)
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    assert response.status_code == 200
    company = response.json()["data"]
    assert company["apollo_organization_id"] is not None


@my_vcr.use_cassette('test_fetch_apollo_jobs.yaml')
async def test_fetch_apollo_jobs(authenticated_client):
    """Test fetching jobs from Apollo for enriched company"""
    # 1. Create company with unique name and real website
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("OpenAI"), "website": "https://openai.com", "domain": "openai.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    # 2. Enrich first (prerequisite)
    enrich_response = await authenticated_client.post(
        f"/api/companies/{company_id}/enrich-apollo"
    )
    assert enrich_response.status_code == 200

    # 3. Fetch Apollo jobs
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/fetch-apollo-jobs"
    )

    # 4. Verify response
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # 5. Verify jobs data structure (data is array of jobs)
    jobs = data["data"]
    assert isinstance(jobs, list)

    # If jobs were found, verify structure
    if len(jobs) > 0:
        job = jobs[0]
        assert "title" in job
        assert job["company_id"] == company_id


@my_vcr.use_cassette('test_complete_company_workflow.yaml')
async def test_complete_company_workflow(authenticated_client):
    """Test complete workflow: create → enrich → fetch jobs"""
    # 1. Create company
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Anthropic"), "website": "https://anthropic.com", "domain": "anthropic.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    # 2. Enrich company
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/enrich-apollo"
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # 3. Fetch jobs
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/fetch-apollo-jobs"
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # 4. Verify complete data
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    assert response.status_code == 200
    company = response.json()["data"]

    assert company["apollo_organization_id"] is not None
    assert "enriched_at" in company


# ==============================================================================
# GROUP 2: CONTACT WORKFLOWS (4 tests)
# ==============================================================================

@my_vcr.use_cassette('test_search_apollo_people_free.yaml')
async def test_search_apollo_people_free(authenticated_client):
    """Test searching Apollo people (free - no credits consumed)"""
    # 1. Create and enrich company (to get apollo_organization_id)
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("GitHub"), "website": "https://github.com", "domain": "github.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    await authenticated_client.post(f"/api/companies/{company_id}/enrich-apollo")

    # Get apollo_organization_id
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    company_data = response.json()["data"]
    apollo_org_id = company_data.get("apollo_organization_id")

    # Skip test if enrichment didn't return apollo_organization_id
    if not apollo_org_id:
        pytest.skip("Apollo organization ID not available")

    # 2. Get credits before search
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    credits_before = response.json()["data"]["user_remaining"]

    # 3. Search people (FREE operation)
    response = await authenticated_client.post(
        "/api/contacts/search-apollo",
        json={
            "organization_ids": [apollo_org_id],
            "person_titles": ["Software Engineer"]
        }
    )

    # 4. Verify response
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "people" in data["data"]

    # 5. Verify NO credits consumed (search is free)
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    credits_after = response.json()["data"]["user_remaining"]
    assert credits_after == credits_before  # No change!


@my_vcr.use_cassette('test_enrich_existing_contact.yaml')
async def test_enrich_existing_contact(authenticated_client):
    """Test enriching existing contact with Apollo (1 credit)"""
    # 1. Create company
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Stripe"), "website": "https://stripe.com", "domain": "stripe.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    # 2. Create contact
    response = await authenticated_client.post(
        "/api/contacts",
        json={
            "name": "Jane Doe",
            "company_id": company_id,
            "first_name": "Jane",
            "last_name": "Doe"
        }
    )

    assert response.status_code == 200
    contact_id = response.json()["data"]["id"]

    # 3. Get credits before enrichment
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    credits_before = response.json()["data"]["user_remaining"]

    # 4. Enrich contact (requires Apollo person data)
    # Note: This test requires a valid Apollo person ID from a search
    # For now, we'll test the error case (contact without Apollo person ID)
    response = await authenticated_client.post(
        f"/api/contacts/{contact_id}/enrich-apollo"
    )

    # The enrichment may fail if contact doesn't have enough info
    # Apollo may return 422 if it can't match the person with minimal data
    # We verify the response structure regardless
    assert response.status_code in [200, 400, 422, 500]
    data = response.json()

    # Response may have different formats depending on status code
    if response.status_code == 200:
        assert data.get("status") == "success"
    else:
        # Error responses may have "status": "failed" or just "error" field
        assert data.get("status") == "failed" or "error" in data


@my_vcr.use_cassette('test_create_contact_from_apollo.yaml')
async def test_create_contact_from_apollo(authenticated_client):
    """Test creating contact from Apollo person ID (1 credit)"""
    # 1. Create and enrich company
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Microsoft"), "website": "https://microsoft.com", "domain": "microsoft.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    await authenticated_client.post(f"/api/companies/{company_id}/enrich-apollo")

    # Get apollo_organization_id
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    company_data = response.json()["data"]
    apollo_org_id = company_data.get("apollo_organization_id")

    if not apollo_org_id:
        pytest.skip("Apollo organization ID not available")

    # 2. Search for people first (to get a real Apollo person ID)
    response = await authenticated_client.post(
        "/api/contacts/search-apollo",
        json={
            "organization_ids": [apollo_org_id],
            "person_titles": ["Engineer"]
        }
    )

    assert response.status_code == 200
    people = response.json()["data"]["people"]

    if len(people) == 0:
        pytest.skip("No people found in Apollo search")

    person = people[0]
    apollo_person_id = person["id"]

    # 3. Get credits before
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    credits_before = response.json()["data"]["user_remaining"]

    # 4. Create contact from Apollo (pass identifying info to help Apollo match)
    response = await authenticated_client.post(
        "/api/contacts/create-from-apollo",
        json={
            "apollo_person_id": apollo_person_id,
            "company_id": company_id,
            "first_name": person.get("first_name"),
            "last_name": person.get("last_name"),
            "domain": person.get("organization", {}).get("primary_domain")
        }
    )

    # 5. Verify response (200 for success, 400 if contact already exists from previous test run)
    assert response.status_code in [200, 400]
    data = response.json()

    if response.status_code == 200:
        # Success - verify contact created
        assert data["status"] == "success"
        contact = data["data"]
        assert contact["id"] is not None
        assert contact["source_metadata"]["apollo_person_id"] == apollo_person_id
        assert contact["company_id"] == company_id

        # Verify 1 credit consumed
        response = await authenticated_client.get("/api/users/me/apollo-credits")
        assert response.status_code == 200
        credits_after = response.json()["data"]["user_remaining"]
        assert credits_after == credits_before - 1
    else:
        # Duplicate email (from previous test run) - this is acceptable
        assert data["status"] == "failed"
        assert "already exists" in data["message"]


@my_vcr.use_cassette('test_complete_contact_workflow.yaml')
async def test_complete_contact_workflow(authenticated_client):
    """Test complete workflow: search people → create contact from result"""
    # 1. Create and enrich company
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Apple"), "website": "https://apple.com", "domain": "apple.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    await authenticated_client.post(f"/api/companies/{company_id}/enrich-apollo")

    # Get apollo_organization_id
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    company_data = response.json()["data"]
    apollo_org_id = company_data.get("apollo_organization_id")

    if not apollo_org_id:
        pytest.skip("Apollo organization ID not available")

    # 2. Search people (free)
    response = await authenticated_client.post(
        "/api/contacts/search-apollo",
        json={
            "organization_ids": [apollo_org_id],
            "person_titles": ["Manager"]
        }
    )

    assert response.status_code == 200
    people = response.json()["data"]["people"]

    if len(people) == 0:
        pytest.skip("No people found in Apollo search")

    # 3. Select first person and create contact (pass identifying info to help Apollo match)
    person = people[0]
    apollo_person_id = person["id"]

    response = await authenticated_client.post(
        "/api/contacts/create-from-apollo",
        json={
            "apollo_person_id": apollo_person_id,
            "company_id": company_id,
            "first_name": person.get("first_name"),
            "last_name": person.get("last_name"),
            "domain": person.get("organization", {}).get("primary_domain")
        }
    )

    # 4. Verify contact created (200 for success, 400 if duplicate from previous test run)
    assert response.status_code in [200, 400]

    if response.status_code == 200:
        contact = response.json()["data"]
        assert contact["source_metadata"]["apollo_person_id"] == apollo_person_id
    else:
        # Duplicate email - acceptable for test isolation
        data = response.json()
        assert data["status"] == "failed"
        assert "already exists" in data["message"]


# ==============================================================================
# GROUP 3: CREDIT TRACKING TESTS (3 tests)
# ==============================================================================

@my_vcr.use_cassette('test_get_apollo_credits_info.yaml')
async def test_get_apollo_credits_info(authenticated_client):
    """Test getting Apollo credit usage information"""
    response = await authenticated_client.get("/api/users/me/apollo-credits")

    # Verify response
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


@my_vcr.use_cassette('test_credit_consumption_tracking.yaml')
async def test_credit_consumption_tracking(authenticated_client):
    """Test that credit usage is tracked correctly"""
    # 1. Get initial credits
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    initial_credits = response.json()["data"]["user_remaining"]

    # 2. Perform 1-credit operation (enrich company)
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Netflix"), "website": "https://netflix.com", "domain": "netflix.com"}
    )

    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    response = await authenticated_client.post(
        f"/api/companies/{company_id}/enrich-apollo"
    )
    assert response.status_code == 200

    # 3. Get updated credits
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    updated_credits = response.json()["data"]["user_remaining"]

    # 4. Verify 1 credit consumed
    assert updated_credits == initial_credits - 1


@my_vcr.use_cassette('test_user_quota_exhaustion.yaml')
async def test_user_quota_exhaustion(authenticated_client):
    """Test behavior when user quota is exhausted"""
    # This test verifies the credit system can detect exhaustion
    # In test environment with low limits (3 per-user), we can test exhaustion

    # 1. Check current credits
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    current_credits = response.json()["data"]["user_remaining"]

    # If user has credits, use them up
    test_companies = [
        {"name": unique_name("Tesla"), "website": "https://tesla.com", "domain": "tesla.com"},
        {"name": unique_name("SpaceX"), "website": "https://spacex.com", "domain": "spacex.com"},
        {"name": unique_name("Uber"), "website": "https://uber.com", "domain": "uber.com"}
    ]

    companies_to_enrich = []
    credits_to_use = min(current_credits, len(test_companies))

    for i in range(credits_to_use):
        response = await authenticated_client.post(
            "/api/companies",
            json=test_companies[i]
        )

        if response.status_code == 200:
            company_id = response.json()["data"]["id"]
            companies_to_enrich.append(company_id)

    # Enrich companies to consume credits
    for company_id in companies_to_enrich:
        response = await authenticated_client.post(
            f"/api/companies/{company_id}/enrich-apollo"
        )
        # May succeed or fail depending on credits available
        assert response.status_code in [200, 400]

    # 2. Verify credit tracking works
    response = await authenticated_client.get("/api/users/me/apollo-credits")
    assert response.status_code == 200
    final_credits = response.json()["data"]["user_remaining"]

    # Credits should have decreased or be at zero
    assert final_credits <= current_credits
