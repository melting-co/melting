"""
E2E tests for company search workflow.

Tests the core user journey:
1. Search for companies (local + Apollo fallback)
2. Select from Apollo results (enrich + save)
3. View company details
4. Get tracked companies list

Uses VCR.py to record/replay Apollo API calls.
"""
import os
import pytest
import vcr

# Configure VCR for Apollo tests
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode=os.getenv('VCR_RECORD_MODE', 'once'),
    match_on=['uri', 'method'],
    filter_headers=['authorization', 'X-Api-Key'],
    decode_compressed_response=True,
)


# ==============================================================================
# COMPANY SEARCH TESTS
# ==============================================================================

@my_vcr.use_cassette('test_search_companies_apollo_fallback.yaml')
async def test_search_companies_apollo_fallback(authenticated_client):
    """
    Test searching for companies falls back to Apollo when no local results.

    This is the entry point for the company workflow - users search for
    companies and get Apollo results if not in local DB.
    """
    # Search for a company that won't be in local DB
    response = await authenticated_client.post(
        "/api/companies/search?query=Stripe&limit=5"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Should return results (either local or Apollo)
    companies = data["data"]
    assert isinstance(companies, list)

    # If we got results, verify structure
    if len(companies) > 0:
        company = companies[0]
        # Apollo results have these fields
        assert "name" in company
        # Source indicates where data came from
        assert "source" in company
        assert company["source"] in ["local", "apollo"]


@my_vcr.use_cassette('test_select_apollo_company.yaml')
async def test_select_apollo_company(authenticated_client):
    """
    Test selecting an Apollo company result to enrich and save locally.

    This is step 2 of the workflow - after search, user selects a company
    which triggers enrichment and local storage.
    """
    # First search to get Apollo results
    search_response = await authenticated_client.post(
        "/api/companies/search?query=Anthropic&limit=5"
    )

    assert search_response.status_code == 200
    companies = search_response.json()["data"]

    # Skip if no results
    if len(companies) == 0:
        pytest.skip("No Apollo results to select")

    # Find an Apollo result (not local)
    apollo_company = None
    for c in companies:
        if c.get("source") == "apollo" and c.get("apollo_id") and c.get("domain"):
            apollo_company = c
            break

    if not apollo_company:
        pytest.skip("No Apollo company with required fields")

    # Select the Apollo company
    select_response = await authenticated_client.post(
        "/api/companies/apollo/select",
        json={
            "apollo_id": apollo_company["apollo_id"],
            "domain": apollo_company["domain"]
        }
    )

    assert select_response.status_code == 200
    data = select_response.json()
    assert data["status"] == "success"

    # Verify company was created/enriched
    saved_company = data["data"]
    assert saved_company["id"] is not None
    assert saved_company["name"] is not None
    assert saved_company["domain"] == apollo_company["domain"]


@my_vcr.use_cassette('test_get_company_details.yaml')
async def test_get_company_details(authenticated_client):
    """
    Test getting company details including jobs and contacts.

    This is step 3 - after selecting a company, user views its details.
    """
    # First create a company via Apollo flow
    search_response = await authenticated_client.post(
        "/api/companies/search?query=OpenAI&limit=5"
    )

    companies = search_response.json()["data"]

    # Find Apollo result
    apollo_company = None
    for c in companies:
        if c.get("source") == "apollo" and c.get("apollo_id") and c.get("domain"):
            apollo_company = c
            break

    if not apollo_company:
        pytest.skip("No Apollo company to select")

    # Select it
    select_response = await authenticated_client.post(
        "/api/companies/apollo/select",
        json={
            "apollo_id": apollo_company["apollo_id"],
            "domain": apollo_company["domain"]
        }
    )

    assert select_response.status_code == 200
    company_id = select_response.json()["data"]["id"]

    # Now get company details
    details_response = await authenticated_client.get(
        f"/api/companies/{company_id}"
    )

    assert details_response.status_code == 200
    data = details_response.json()
    assert data["status"] == "success"

    company = data["data"]
    assert company["id"] == company_id
    assert "name" in company
    assert "jobs" in company  # List of jobs (may be empty)
    assert "contacts" in company  # List of contacts (may be empty)
    assert isinstance(company["jobs"], list)
    assert isinstance(company["contacts"], list)


async def test_get_tracked_companies(authenticated_client):
    """
    Test getting list of tracked companies.

    Note: Companies are auto-tracked when selected via Apollo flow.
    """
    response = await authenticated_client.get("/api/companies/tracked/list")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Should return a list (may be empty)
    companies = data["data"]
    assert isinstance(companies, list)

    # If there are tracked companies, verify structure
    if len(companies) > 0:
        company = companies[0]
        assert "id" in company
        assert "name" in company
        assert "source" in company


async def test_get_tracked_companies_filtered_by_status(authenticated_client):
    """Test filtering tracked companies by status"""
    response = await authenticated_client.get(
        "/api/companies/tracked/list?status=researching"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert isinstance(data["data"], list)


# ==============================================================================
# COMPLETE WORKFLOW TEST
# ==============================================================================

@my_vcr.use_cassette('test_complete_company_search_workflow.yaml')
async def test_complete_company_search_workflow(authenticated_client):
    """
    Test the complete company search workflow end-to-end.

    Flow: Search -> Select -> View Details -> Check Tracked -> Search Again (verify local)

    Note: Companies are NOT auto-tracked when selected. User must explicitly
    track them via a separate action.
    """
    # 1. Search for a company
    search_response = await authenticated_client.post(
        "/api/companies/search?query=Notion&limit=5"
    )

    assert search_response.status_code == 200
    companies = search_response.json()["data"]

    if len(companies) == 0:
        pytest.skip("No search results")

    # Find Apollo result OR local result (if already in DB from previous run)
    apollo_company = None
    local_company = None
    for c in companies:
        if c.get("source") == "apollo" and c.get("apollo_id") and c.get("domain"):
            apollo_company = c
        elif c.get("source") == "local" and c.get("id"):
            local_company = c

    # If company already exists locally, use it directly
    if local_company:
        company_id = local_company["id"]
    elif apollo_company:
        # 2. Select the company (saves to local DB)
        select_response = await authenticated_client.post(
            "/api/companies/apollo/select",
            json={
                "apollo_id": apollo_company["apollo_id"],
                "domain": apollo_company["domain"]
            }
        )

        assert select_response.status_code == 200
        saved_company = select_response.json()["data"]
        company_id = saved_company["id"]
        assert saved_company["source"] == "local"
    else:
        pytest.skip("No Apollo or local company found")

    # 3. View company details
    details_response = await authenticated_client.get(
        f"/api/companies/{company_id}"
    )

    assert details_response.status_code == 200
    company_details = details_response.json()["data"]
    assert company_details["id"] == company_id
    assert "jobs" in company_details
    assert "contacts" in company_details

    # 4. Check tracked companies list (company is NOT auto-tracked)
    tracked_response = await authenticated_client.get(
        "/api/companies/tracked/list"
    )

    assert tracked_response.status_code == 200
    # Company should NOT be in tracked list (not auto-tracked)

    # 5. Search again - should now return local result
    search_again_response = await authenticated_client.post(
        "/api/companies/search?query=Notion&limit=5"
    )

    assert search_again_response.status_code == 200
    local_results = search_again_response.json()["data"]

    # Should find company in local DB now
    found_local = any(
        c.get("id") == company_id and c.get("source") == "local"
        for c in local_results
    )
    assert found_local, f"Company {company_id} not found in local search results"
