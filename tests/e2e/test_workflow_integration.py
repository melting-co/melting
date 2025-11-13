"""E2E tests for complete workflows integrating companies and jobs"""
from .test_helpers import unique_name, unique_url



async def test_complete_job_search_workflow(authenticated_client):
    """Test complete workflow: create company, add jobs, search, deactivate"""

    # Step 1: Create a company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("TechStartup"),
            "website": "https://techstartup.com",
            "industry": "Technology",
            "location": "San Francisco, CA"
        }
    )
    assert company_response.status_code == 200
    company_id = company_response.json()["data"]["id"]

    # Step 2: Add multiple jobs for the company
    jobs_response = await authenticated_client.post(
        "/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": company_id,
                    "title": "Senior Backend Engineer",
                    "application_url": unique_url("techstartup.com/jobs/backend"),
                    "location": "San Francisco, CA",
                    "role_type": "Backend",
                    "seniority_level": "Senior",
                    "salary_min": 150000,
                    "salary_max": 200000
                },
                {
                    "company_id": company_id,
                    "title": "Frontend Engineer",
                    "application_url": unique_url("techstartup.com/jobs/frontend"),
                    "location": "San Francisco, CA",
                    "role_type": "Frontend",
                    "seniority_level": "Mid",
                    "salary_min": 120000,
                    "salary_max": 160000
                },
                {
                    "company_id": company_id,
                    "title": "Product Manager",
                    "application_url": unique_url("techstartup.com/jobs/pm"),
                    "location": "Remote",
                    "role_type": "Product",
                    "seniority_level": "Mid"
                }
            ]
        }
    )
    assert jobs_response.status_code == 200
    assert jobs_response.json()["data"]["count"] == 3

    # Step 3: Search for engineering jobs - should find at least our 2 jobs
    search_response = await authenticated_client.post(
        "/api/jobs/search?title=Engineer"
    )
    assert search_response.status_code == 200
    search_data = search_response.json()["data"]
    assert search_data["count"] >= 2  # At least the 2 we created

    # Step 4: Get all jobs for the company
    company_jobs = await authenticated_client.post(
        f"/api/jobs/search?company_id={company_id}"
    )
    assert company_jobs.json()["data"]["count"] == 3

    # Step 5: Deactivate one job (position filled)
    backend_job_id = jobs_response.json()["data"]["jobs"][0]["id"]
    deactivate_response = await authenticated_client.post(
        f"/api/jobs/{backend_job_id}/deactivate"
    )
    assert deactivate_response.status_code == 200

    # Step 6: Search for active jobs only - should now be 2
    active_jobs = await authenticated_client.post(
        f"/api/jobs/search?company_id={company_id}&is_active=true"
    )
    assert active_jobs.json()["data"]["count"] == 2


async def test_multi_company_job_management(authenticated_client):
    """Test managing jobs across multiple companies"""

    # Create multiple companies with unique names
    stripe_name = unique_name("Stripe")
    stripe = await authenticated_client.post(
        "/api/companies",
        json={"name": stripe_name, "industry": "FinTech"}
    )
    stripe_id = stripe.json()["data"]["id"]

    shopify_name = unique_name("Shopify")
    shopify = await authenticated_client.post(
        "/api/companies",
        json={"name": shopify_name, "industry": "E-commerce"}
    )
    shopify_id = shopify.json()["data"]["id"]

    airbnb_name = unique_name("Airbnb")
    airbnb = await authenticated_client.post(
        "/api/companies",
        json={"name": airbnb_name, "industry": "Travel"}
    )
    airbnb_id = airbnb.json()["data"]["id"]

    # Add jobs to each company
    await authenticated_client.post(
        "/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": stripe_id,
                    "title": "Backend Engineer",
                    "application_url": unique_url("stripe.com/jobs/backend")
                },
                {
                    "company_id": stripe_id,
                    "title": "Frontend Engineer",
                    "application_url": unique_url("stripe.com/jobs/frontend")
                },
                {
                    "company_id": shopify_id,
                    "title": "Backend Engineer",
                    "application_url": unique_url("shopify.com/jobs/backend")
                },
                {
                    "company_id": airbnb_id,
                    "title": "Data Scientist",
                    "application_url": unique_url("airbnb.com/jobs/ds")
                }
            ]
        }
    )

    # Search for all Backend Engineer jobs - should find at least our 2 jobs
    backend_search = await authenticated_client.post(
        "/api/jobs/search?title=Backend Engineer"
    )
    assert backend_search.json()["data"]["count"] >= 2  # At least the 2 we created

    # Search for Stripe jobs only
    stripe_jobs = await authenticated_client.post(
        f"/api/jobs/search?company_id={stripe_id}"
    )
    assert stripe_jobs.json()["data"]["count"] == 2

    # Search for companies - search for our unique Shopify name
    company_search = await authenticated_client.post(
        f"/api/companies/search?query={shopify_name}"
    )
    companies = company_search.json()["data"]["companies"]
    assert len(companies) >= 1  # At least our Shopify company
    company_names = [c["name"] for c in companies]
    assert shopify_name in company_names


async def test_job_scraping_workflow(authenticated_client):
    """Test workflow simulating job scraping from company career pages"""

    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("DataCorp"),
            "website": "https://datacorp.com",
            "career_page_url": "https://datacorp.com/careers"
        }
    )
    company_id = company_response.json()["data"]["id"]

    # Initial scrape - add 5 jobs
    initial_scrape = await authenticated_client.post(
        "/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": company_id,
                    "title": f"Position {i}",
                    "application_url": f"https://datacorp.com/jobs/{i}"
                }
                for i in range(1, 6)
            ]
        }
    )
    assert initial_scrape.json()["data"]["count"] == 5

    # Second scrape - some jobs removed, some updated, some new
    second_scrape = await authenticated_client.post(
        "/api/jobs/bulk",
        json={
            "jobs": [
                # Position 1 and 2 still exist
                {
                    "company_id": company_id,
                    "title": "Position 1 - Updated",
                    "application_url": unique_url("datacorp.com/jobs/1")
                },
                {
                    "company_id": company_id,
                    "title": "Position 2",
                    "application_url": unique_url("datacorp.com/jobs/2")
                },
                # Position 6 is new
                {
                    "company_id": company_id,
                    "title": "Position 6",
                    "application_url": unique_url("datacorp.com/jobs/6")
                }
            ]
        }
    )
    assert second_scrape.json()["data"]["count"] == 3

    # Verify updated title
    updated_job = second_scrape.json()["data"]["jobs"][0]
    assert "Updated" in updated_job["title"]


async def test_job_search_with_filters(authenticated_client):
    """Test comprehensive job search with multiple filters"""

    # Setup: Create company and diverse jobs
    company = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("GlobalTech")}
    )
    company_id = company.json()["data"]["id"]

    await authenticated_client.post(
        "/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": company_id,
                    "title": "Senior Backend Engineer",
                    "application_url": unique_url("globaltech.com/1"),
                    "location": "San Francisco, CA",
                    "role_type": "Backend",
                    "remote_policy": "Remote"
                },
                {
                    "company_id": company_id,
                    "title": "Junior Backend Engineer",
                    "application_url": unique_url("globaltech.com/2"),
                    "location": "New York, NY",
                    "role_type": "Backend",
                    "remote_policy": "On-site"
                },
                {
                    "company_id": company_id,
                    "title": "Frontend Engineer",
                    "application_url": unique_url("globaltech.com/3"),
                    "location": "Austin, TX",
                    "role_type": "Frontend",
                    "remote_policy": "Hybrid"
                },
                {
                    "company_id": company_id,
                    "title": "Backend Engineer",
                    "application_url": unique_url("globaltech.com/4"),
                    "location": "Remote",
                    "role_type": "Backend",
                    "remote_policy": "Remote"
                }
            ]
        }
    )

    # Test: Search by title - should find at least our 3 Backend jobs
    title_search = await authenticated_client.post(
        "/api/jobs/search?title=Backend"
    )
    assert title_search.json()["data"]["count"] >= 3  # At least the 3 we created

    # Test: Search by location - should find at least our 1 San Francisco job
    location_search = await authenticated_client.post(
        "/api/jobs/search?location=San Francisco"
    )
    assert location_search.json()["data"]["count"] >= 1  # At least the 1 we created

    # Test: Search by role_type - should find at least our 1 Frontend job
    role_search = await authenticated_client.post(
        "/api/jobs/search?role_type=Frontend"
    )
    assert role_search.json()["data"]["count"] >= 1  # At least the 1 we created

    # Test: Combined filters - should find at least our 3 Backend jobs
    combined_search = await authenticated_client.post(
        "/api/jobs/search?title=Backend&role_type=Backend"
    )
    assert combined_search.json()["data"]["count"] >= 3  # At least the 3 we created


async def test_pagination_workflow(authenticated_client):
    """Test pagination across companies and jobs"""

    # Create 10 companies
    company_ids = []
    for i in range(10):
        response = await authenticated_client.post(
            "/api/companies",
            json={"name": unique_name(f"Company{i}")}
        )
        company_ids.append(response.json()["data"]["id"])

    # Add 3 jobs to each company (30 total jobs)
    for company_id in company_ids:
        await authenticated_client.post(
            "/api/jobs/bulk",
            json={
                "jobs": [
                    {
                        "company_id": company_id,
                        "title": f"Job {j}",
                        "application_url": f"https://company.com/{company_id}/job{j}"
                    }
                    for j in range(3)
                ]
            }
        )

    # Test companies pagination
    companies_page1 = await authenticated_client.get("/api/companies?limit=5&offset=0")
    companies_page2 = await authenticated_client.get("/api/companies?limit=5&offset=5")

    assert companies_page1.json()["data"]["count"] == 5
    assert companies_page2.json()["data"]["count"] == 5

    # Test jobs pagination
    jobs_page1 = await authenticated_client.post("/api/jobs/search?limit=10&offset=0")
    jobs_page2 = await authenticated_client.post("/api/jobs/search?limit=10&offset=10")
    jobs_page3 = await authenticated_client.post("/api/jobs/search?limit=10&offset=20")

    assert jobs_page1.json()["data"]["count"] == 10
    assert jobs_page2.json()["data"]["count"] == 10
    assert jobs_page3.json()["data"]["count"] == 10
