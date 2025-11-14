"""Module tests for CompaniesDAO"""
import pytest
from melting.core.dao import companies_dao


@pytest.mark.asyncio
async def test_create_company(clean_database):
    """Test creating a company"""
    data = {
        "name": "Test Company",
        "website": "https://testcompany.com",
        "career_page_url": "https://testcompany.com/careers",
        "description": "A test company",
        "industry": "Technology"
    }

    company = await companies_dao.create(data)

    assert company.name == "Test Company"
    assert company.website == "https://testcompany.com"
    assert company.industry == "Technology"
    assert company.id is not None


@pytest.mark.asyncio
async def test_get_company_by_id(clean_database):
    """Test getting company by ID"""
    # Create company
    data = {"name": "Test Company", "website": "https://test.com"}
    created = await companies_dao.create(data)

    # Fetch by ID
    company = await companies_dao.get_by_id(created.id)

    assert company is not None
    assert company.id == created.id
    assert company.name == "Test Company"


@pytest.mark.asyncio
async def test_get_company_by_name(clean_database):
    """Test getting company by name"""
    data = {"name": "Unique Company", "website": "https://unique.com"}
    await companies_dao.create(data)

    company = await companies_dao.get_by_name("Unique Company")

    assert company is not None
    assert company.name == "Unique Company"


@pytest.mark.asyncio
async def test_search_companies(clean_database):
    """Test searching companies"""
    # Create multiple companies
    await companies_dao.create({"name": "Apple Inc", "website": "https://apple.com"})
    await companies_dao.create({"name": "Google LLC", "website": "https://google.com"})
    await companies_dao.create({"name": "Appian Corp", "website": "https://appian.com"})

    # Search for "app"
    results = await companies_dao.search("app")

    assert len(results) == 2  # Apple and Appian
    names = [c.name for c in results]
    assert "Apple Inc" in names
    assert "Appian Corp" in names


@pytest.mark.asyncio
async def test_list_all_companies(clean_database):
    """Test listing all companies with pagination"""
    # Create multiple companies
    await companies_dao.create({"name": "Company A"})
    await companies_dao.create({"name": "Company B"})
    await companies_dao.create({"name": "Company C"})

    # List all
    all_companies = await companies_dao.list_all(limit=10, offset=0)
    assert len(all_companies) == 3

    # Test pagination
    page1 = await companies_dao.list_all(limit=2, offset=0)
    assert len(page1) == 2

    page2 = await companies_dao.list_all(limit=2, offset=2)
    assert len(page2) == 1


@pytest.mark.asyncio
async def test_update_company(clean_database):
    """Test updating a company"""
    # Create company
    data = {"name": "Original Name", "website": "https://original.com"}
    company = await companies_dao.create(data)

    # Update
    updated = await companies_dao.update(company.id, {
        "name": "Updated Name",
        "industry": "Tech"
    })

    assert updated.name == "Updated Name"
    assert updated.industry == "Tech"
    assert updated.website == "https://original.com"  # Unchanged


@pytest.mark.asyncio
async def test_update_job_board_urls(clean_database):
    """Test updating job board URLs for a company"""
    # Create company
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })

    # Update job board URLs
    job_board_urls = {
        "greenhouse": "https://job-boards.greenhouse.io/testcompany",
        "lever": "https://jobs.lever.co/testcompany",
        "ashby": "https://jobs.ashbyhq.com/testcompany",
        "careers_page": "https://test.com/careers"
    }
    await companies_dao.update_job_board_urls(company.id, job_board_urls)

    # Fetch company and verify URLs
    updated_company = await companies_dao.get_by_id(company.id)
    assert updated_company.job_board_urls is not None
    assert updated_company.job_board_urls["greenhouse"] == "https://job-boards.greenhouse.io/testcompany"
    assert updated_company.job_board_urls["lever"] == "https://jobs.lever.co/testcompany"
    assert updated_company.job_board_urls["ashby"] == "https://jobs.ashbyhq.com/testcompany"
    assert updated_company.job_board_urls["careers_page"] == "https://test.com/careers"


@pytest.mark.asyncio
async def test_update_partial_job_board_urls(clean_database):
    """Test updating with partial job board URLs (only Greenhouse)"""
    # Create company
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })

    # Update with only Greenhouse URL
    job_board_urls = {
        "greenhouse": "https://job-boards.greenhouse.io/testcompany"
    }
    await companies_dao.update_job_board_urls(company.id, job_board_urls)

    # Fetch company and verify
    updated_company = await companies_dao.get_by_id(company.id)
    assert updated_company.job_board_urls is not None
    assert updated_company.job_board_urls["greenhouse"] == "https://job-boards.greenhouse.io/testcompany"
    assert "lever" not in updated_company.job_board_urls
    assert "ashby" not in updated_company.job_board_urls
