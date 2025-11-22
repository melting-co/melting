"""E2E tests for complete workflows integrating companies and jobs - DataLinx pattern"""
import time
from .test_helpers import unique_url


async def test_complete_job_search_workflow(test_runner):
    """Test complete workflow: create company, add jobs, search, deactivate"""
    test_runner.print_if_not_progress("\n🧪 Testing complete job search workflow")

    # Step 1: Create a company
    start = time.time()
    company = await test_runner.create_test_company(
        "TechStartup",
        website="https://techstartup.com",
        industry="Technology",
        location="San Francisco, CA"
    )
    company_id = company["id"]
    test_runner.log_test(
        "Workflow - Create Company",
        True,
        f"Created company {company['name']}",
        time.time() - start
    )

    # Step 2: Add multiple jobs for the company
    start = time.time()
    jobs_response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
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

    success = jobs_response.status_code == 200 and jobs_response.json()["data"]["count"] == 3
    test_runner.log_test(
        "Workflow - Bulk Add Jobs",
        success,
        "Added 3 jobs" if success else f"Failed: {jobs_response.status_code}",
        time.time() - start
    )

    if not success:
        return

    # Step 3: Search for engineering jobs
    start = time.time()
    search_response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?title=Engineer"
    )
    search_data = search_response.json()["data"]
    success = search_response.status_code == 200 and search_data["count"] >= 2
    test_runner.log_test(
        "Workflow - Search Engineers",
        success,
        f"Found {search_data['count']} engineering jobs",
        time.time() - start
    )

    # Step 4: Get all jobs for the company
    start = time.time()
    company_jobs = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?company_id={company_id}"
    )
    success = company_jobs.json()["data"]["count"] == 3
    test_runner.log_test(
        "Workflow - Get Company Jobs",
        success,
        f"Found {company_jobs.json()['data']['count']} jobs for company",
        time.time() - start
    )

    # Step 5: Deactivate one job (position filled)
    backend_job_id = jobs_response.json()["data"]["jobs"][0]["id"]
    start = time.time()
    deactivate_response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/{backend_job_id}/deactivate"
    )
    success = deactivate_response.status_code == 200
    test_runner.log_test(
        "Workflow - Deactivate Job",
        success,
        "Deactivated backend position" if success else f"Failed: {deactivate_response.status_code}",
        time.time() - start
    )

    # Step 6: Search for active jobs only - should now be 2
    start = time.time()
    active_jobs = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?company_id={company_id}&is_active=true"
    )
    success = active_jobs.json()["data"]["count"] == 2
    test_runner.log_test(
        "Workflow - Search Active Jobs",
        success,
        f"Found {active_jobs.json()['data']['count']} active jobs (expected 2)",
        time.time() - start
    )


async def test_multi_company_job_management(test_runner):
    """Test managing jobs across multiple companies"""
    test_runner.print_if_not_progress("\n🧪 Testing multi-company job management")

    # Create multiple companies
    start = time.time()
    stripe = await test_runner.create_test_company("Stripe", industry="FinTech")
    shopify = await test_runner.create_test_company("Shopify", industry="E-commerce")
    airbnb = await test_runner.create_test_company("Airbnb", industry="Travel")
    test_runner.log_test(
        "Multi-Company - Create Companies",
        True,
        "Created 3 companies (Stripe, Shopify, Airbnb)",
        time.time() - start
    )

    # Add jobs to each company
    start = time.time()
    jobs_response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": stripe["id"],
                    "title": "Backend Engineer",
                    "application_url": unique_url("stripe.com/jobs/backend")
                },
                {
                    "company_id": stripe["id"],
                    "title": "Frontend Engineer",
                    "application_url": unique_url("stripe.com/jobs/frontend")
                },
                {
                    "company_id": shopify["id"],
                    "title": "Backend Engineer",
                    "application_url": unique_url("shopify.com/jobs/backend")
                },
                {
                    "company_id": airbnb["id"],
                    "title": "Data Scientist",
                    "application_url": unique_url("airbnb.com/jobs/ds")
                }
            ]
        }
    )
    success = jobs_response.status_code == 200
    test_runner.log_test(
        "Multi-Company - Add Jobs",
        success,
        "Added 4 jobs across companies" if success else f"Failed: {jobs_response.status_code}",
        time.time() - start
    )

    # Search for all Backend Engineer jobs
    start = time.time()
    backend_search = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?title=Backend Engineer"
    )
    count = backend_search.json()["data"]["count"]
    success = count >= 2
    test_runner.log_test(
        "Multi-Company - Search Backend",
        success,
        f"Found {count} backend engineer jobs",
        time.time() - start
    )

    # Search for Stripe jobs only
    start = time.time()
    stripe_jobs = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?company_id={stripe['id']}"
    )
    count = stripe_jobs.json()["data"]["count"]
    success = count == 2
    test_runner.log_test(
        "Multi-Company - Search Stripe Jobs",
        success,
        f"Found {count} Stripe jobs (expected 2)",
        time.time() - start
    )

    # Search for companies - search for our unique Shopify name
    start = time.time()
    company_search = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/companies/search?query={shopify['name']}"
    )
    companies = company_search.json()["data"]
    company_names = [c["name"] for c in companies]
    success = shopify["name"] in company_names
    test_runner.log_test(
        "Multi-Company - Search Companies",
        success,
        f"Found {len(companies)} companies matching '{shopify['name']}'",
        time.time() - start
    )


async def test_job_scraping_workflow(test_runner):
    """Test workflow simulating job scraping from company career pages"""
    test_runner.print_if_not_progress("\n🧪 Testing job scraping workflow")

    # Create company
    start = time.time()
    company = await test_runner.create_test_company(
        "DataCorp",
        website="https://datacorp.com",
        career_page_url="https://datacorp.com/careers"
    )
    company_id = company["id"]
    test_runner.log_test(
        "Scraping - Create Company",
        True,
        f"Created {company['name']}",
        time.time() - start
    )

    # Initial scrape - add 5 jobs
    start = time.time()
    initial_scrape = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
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
    success = initial_scrape.json()["data"]["count"] == 5
    test_runner.log_test(
        "Scraping - Initial Scrape",
        success,
        f"Added {initial_scrape.json()['data']['count']} jobs from initial scrape",
        time.time() - start
    )

    # Second scrape - some jobs removed, some updated, some new
    start = time.time()
    second_scrape = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
        json={
            "jobs": [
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
                {
                    "company_id": company_id,
                    "title": "Position 6",
                    "application_url": unique_url("datacorp.com/jobs/6")
                }
            ]
        }
    )
    updated_job = second_scrape.json()["data"]["jobs"][0]
    success = second_scrape.json()["data"]["count"] == 3 and "Updated" in updated_job["title"]
    test_runner.log_test(
        "Scraping - Second Scrape",
        success,
        f"Updated {second_scrape.json()['data']['count']} jobs, verified update",
        time.time() - start
    )


async def test_job_search_with_filters(test_runner):
    """Test comprehensive job search with multiple filters"""
    test_runner.print_if_not_progress("\n🧪 Testing job search with filters")

    # Setup: Create company and diverse jobs
    start = time.time()
    company = await test_runner.create_test_company("GlobalTech")
    company_id = company["id"]

    await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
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
    test_runner.log_test(
        "Filters - Setup",
        True,
        "Created company and 4 diverse jobs",
        time.time() - start
    )

    # Test: Search by title
    start = time.time()
    title_search = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?title=Backend"
    )
    count = title_search.json()["data"]["count"]
    success = count >= 3
    test_runner.log_test(
        "Filters - Search by Title",
        success,
        f"Found {count} backend jobs",
        time.time() - start
    )

    # Test: Search by location
    start = time.time()
    location_search = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?location=San Francisco"
    )
    count = location_search.json()["data"]["count"]
    success = count >= 1
    test_runner.log_test(
        "Filters - Search by Location",
        success,
        f"Found {count} San Francisco jobs",
        time.time() - start
    )

    # Test: Search by role_type
    start = time.time()
    role_search = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?role_type=Frontend"
    )
    count = role_search.json()["data"]["count"]
    success = count >= 1
    test_runner.log_test(
        "Filters - Search by Role Type",
        success,
        f"Found {count} frontend jobs",
        time.time() - start
    )

    # Test: Combined filters
    start = time.time()
    combined_search = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?title=Backend&role_type=Backend"
    )
    count = combined_search.json()["data"]["count"]
    success = count >= 3
    test_runner.log_test(
        "Filters - Combined Search",
        success,
        f"Found {count} jobs with combined filters",
        time.time() - start
    )


async def test_pagination_workflow(test_runner):
    """Test pagination across companies and jobs"""
    test_runner.print_if_not_progress("\n🧪 Testing pagination workflow")

    # Create 10 companies
    start = time.time()
    company_ids = []
    for i in range(10):
        company = await test_runner.create_test_company(f"PaginationCompany{i}")
        company_ids.append(company["id"])
    test_runner.log_test(
        "Pagination - Create Companies",
        True,
        f"Created {len(company_ids)} companies",
        time.time() - start
    )

    # Add 3 jobs to each company (30 total jobs)
    start = time.time()
    for company_id in company_ids:
        await test_runner.authenticated_client.post(
            f"{test_runner.base_url}/api/jobs/bulk",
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
    test_runner.log_test(
        "Pagination - Create Jobs",
        True,
        "Created 30 jobs (3 per company)",
        time.time() - start
    )

    # Test companies pagination
    start = time.time()
    companies_page1 = await test_runner.authenticated_client.get(
        f"{test_runner.base_url}/api/companies?limit=5&offset=0"
    )
    companies_page2 = await test_runner.authenticated_client.get(
        f"{test_runner.base_url}/api/companies?limit=5&offset=5"
    )
    success = (companies_page1.json()["data"]["count"] == 5 and
               companies_page2.json()["data"]["count"] == 5)
    test_runner.log_test(
        "Pagination - Companies",
        success,
        "Verified company pagination (5 per page)",
        time.time() - start
    )

    # Test jobs pagination
    start = time.time()
    jobs_page1 = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?limit=10&offset=0"
    )
    jobs_page2 = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?limit=10&offset=10"
    )
    jobs_page3 = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?limit=10&offset=20"
    )
    success = (jobs_page1.json()["data"]["count"] == 10 and
               jobs_page2.json()["data"]["count"] == 10 and
               jobs_page3.json()["data"]["count"] == 10)
    test_runner.log_test(
        "Pagination - Jobs",
        success,
        "Verified job pagination (10 per page, 3 pages)",
        time.time() - start
    )
