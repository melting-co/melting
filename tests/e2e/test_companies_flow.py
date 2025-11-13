"""E2E tests for companies API endpoints"""
from .test_helpers import unique_name


async def test_create_company(authenticated_client):
    """Test creating a new company"""
    company_name = unique_name("Stripe")
    response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": company_name,
            "website": "https://stripe.com",
            "career_page_url": "https://stripe.com/jobs",
            "description": "Payment processing platform",
            "industry": "FinTech",
            "company_size": "1000-5000",
            "location": "San Francisco, CA"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["name"] == company_name
    assert data["data"]["website"] == "https://stripe.com"
    assert data["data"]["industry"] == "FinTech"
    assert "id" in data["data"]
    assert "created_at" in data["data"]


async def test_create_company_minimal(authenticated_client):
    """Test creating company with only required fields"""
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("MinimalCo")}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "name" in data["data"]
    assert data["data"]["website"] is None


async def test_create_duplicate_company(authenticated_client):
    """Test creating duplicate company should fail"""
    # Create first company
    dup_name = unique_name("DuplicateCo")
    await authenticated_client.post(
        "/api/companies",
        json={"name": dup_name}
    )

    # Try to create duplicate
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": dup_name}
    )
    assert response.status_code == 400
    data = response.json()
    assert data["status"] == "failed"


async def test_get_company_by_id(authenticated_client):
    """Test retrieving company by ID"""
    # Create company
    company_name = unique_name("GetCo")
    create_response = await authenticated_client.post(
        "/api/companies",
        json={"name": company_name, "website": "https://getco.com"}
    )
    company_id = create_response.json()["data"]["id"]

    # Get company
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["id"] == company_id
    assert data["data"]["name"] == company_name


async def test_get_nonexistent_company(authenticated_client):
    """Test getting non-existent company returns 404"""
    response = await authenticated_client.get(
        "/api/companies/00000000-0000-0000-0000-000000000000"
    )
    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_search_companies(authenticated_client):
    """Test searching companies by name"""
    # Use unique search term to avoid finding other test companies
    search_term = unique_name("SearchTest")

    # Create test companies with unique search term
    stripe_name = f"{search_term}_Stripe"
    shopify_name = f"{search_term}_Shopify"
    await authenticated_client.post("/api/companies", json={"name": stripe_name})
    await authenticated_client.post("/api/companies", json={"name": shopify_name})
    await authenticated_client.post("/api/companies", json={"name": f"{search_term.replace('Test', 'Corp')}_Microsoft"})

    # Search for companies with our unique search term
    response = await authenticated_client.post(
        f"/api/companies/search?query={search_term}&limit=100"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] >= 2  # At least our 2 companies
    company_names = [c["name"] for c in data["data"]["companies"]]
    assert stripe_name in company_names
    assert shopify_name in company_names


async def test_search_companies_case_insensitive(authenticated_client):
    """Test search is case-insensitive"""
    unique_term = unique_name("CaseSensitive")
    company_name = f"Test{unique_term}Corp"
    await authenticated_client.post("/api/companies", json={"name": company_name})

    # Search with lowercase
    response = await authenticated_client.post(
        f"/api/companies/search?query={unique_term.lower()}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["count"] >= 1
    # Verify our company is in results
    company_names = [c["name"] for c in data["data"]["companies"]]
    assert company_name in company_names


async def test_list_companies(authenticated_client):
    """Test listing all companies with pagination"""
    # List companies (may include companies from other tests)
    response = await authenticated_client.get("/api/companies?limit=10&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["limit"] == 10
    assert data["data"]["offset"] == 0
    assert isinstance(data["data"]["companies"], list)


async def test_list_companies_pagination(authenticated_client):
    """Test pagination works correctly"""
    base_name = unique_name("PageCo")
    # Create 5 companies with unique base name
    for i in range(5):
        await authenticated_client.post(
            "/api/companies",
            json={"name": f"{base_name}_{i}"}
        )

    # Get first page
    page1 = await authenticated_client.get("/api/companies?limit=2&offset=0")
    page1_data = page1.json()["data"]

    # Get second page
    page2 = await authenticated_client.get("/api/companies?limit=2&offset=2")
    page2_data = page2.json()["data"]

    # Verify no overlap between pages
    page1_ids = {c["id"] for c in page1_data["companies"]}
    page2_ids = {c["id"] for c in page2_data["companies"]}
    assert len(page1_ids & page2_ids) == 0


async def test_company_with_scraper_config(authenticated_client):
    """Test that scraper_config JSONB field is handled correctly"""
    # Create company (scraper_config should default to {})
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("ScraperCo")}
    )
    assert response.status_code == 200
    data = response.json()
    # scraper_config should be an empty dict
    assert data["data"]["scraper_config"] == {}
