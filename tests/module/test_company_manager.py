"""Module tests for CompanyManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.companies import company_manager
from melting.core.dao.models import Company
from melting.core.exceptions import ValidationException, ResourceNotFoundException


@pytest.mark.asyncio
async def test_create_company():
    """Test creating a company via manager"""
    # Mock company that will be returned
    mock_company = Company(
        id="test-company-id",
        name="Test Corp",
        website="https://test.com",
        industry="Technology",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        # Setup mocks
        mock_dao.get_by_name = AsyncMock(return_value=None)  # No existing company
        mock_dao.create = AsyncMock(return_value=mock_company)

        # Call manager
        company = await company_manager.create_company(
            name="Test Corp",
            website="https://test.com",
            industry="Technology"
        )

        # Assertions
        assert company["name"] == "Test Corp"
        assert company["website"] == "https://test.com"
        assert company["id"] == "test-company-id"

        # Verify DAO was called correctly
        mock_dao.get_by_name.assert_called_once_with("Test Corp")
        mock_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_create_company_without_name():
    """Test that creating company without name fails"""
    # No mocks needed - validation happens before DAO access
    with pytest.raises(ValidationException, match="Company name is required"):
        await company_manager.create_company(name="", website="https://test.com")


@pytest.mark.asyncio
async def test_create_duplicate_company():
    """Test that duplicate company names are rejected"""
    # Mock existing company
    existing_company = Company(
        id="existing-id",
        name="Unique Corp",
        website="https://unique.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        # Mock get_by_name to return existing company
        mock_dao.get_by_name = AsyncMock(return_value=existing_company)

        # Attempt to create duplicate
        with pytest.raises(ValidationException, match="already exists"):
            await company_manager.create_company(
                name="Unique Corp",
                website="https://different.com"
            )

        # Verify DAO was called
        mock_dao.get_by_name.assert_called_once_with("Unique Corp")
        # create should NOT be called
        mock_dao.create.assert_not_called()


@pytest.mark.asyncio
async def test_search_companies():
    """Test searching companies"""
    # Mock search results
    mock_companies = [
        Company(id="id-1", name="Tech Startup", website="https://tech.com", created_at=datetime.now(), updated_at=datetime.now()),
        Company(id="id-2", name="Tech Giant", website="https://giant.com", created_at=datetime.now(), updated_at=datetime.now())
    ]

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.search = AsyncMock(return_value=mock_companies)

        results = await company_manager.search_companies("tech")

        assert len(results) == 2
        assert results[0]["name"] == "Tech Startup"
        assert results[1]["name"] == "Tech Giant"

        # Verify DAO was called
        mock_dao.search.assert_called_once_with("tech", limit=100)


@pytest.mark.asyncio
async def test_get_company():
    """Test getting company by ID"""
    # Mock company
    mock_company = Company(
        id="test-company-id",
        name="Test Corp",
        website="https://test.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=mock_company)

        company = await company_manager.get_company("test-company-id")

        assert company["name"] == "Test Corp"
        assert company["id"] == "test-company-id"

        # Verify DAO was called
        mock_dao.get_by_id.assert_called_once_with("test-company-id")


@pytest.mark.asyncio
async def test_list_companies():
    """Test listing companies"""
    # Mock company list
    mock_companies = [
        Company(id="id-a", name="Company A", created_at=datetime.now(), updated_at=datetime.now()),
        Company(id="id-b", name="Company B", created_at=datetime.now(), updated_at=datetime.now())
    ]

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.list_all = AsyncMock(return_value=mock_companies)

        companies = await company_manager.list_companies(limit=10, offset=0)

        assert len(companies) == 2
        assert companies[0]["name"] == "Company A"
        assert companies[1]["name"] == "Company B"

        # Verify DAO was called
        mock_dao.list_all.assert_called_once_with(limit=10, offset=0)


# ============================================
# APOLLO INTEGRATION TESTS
# ============================================

@pytest.mark.asyncio
async def test_enrich_from_apollo():
    """Test enriching company with Apollo data"""
    # Mock company
    mock_company = Company(
        id="test-company-id",
        name="Stripe",
        domain="stripe.com",
        website="https://stripe.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    # Mock Apollo response
    mock_apollo_data = {
        "organization": {
            "id": "apollo-org-123",
            "estimated_annual_revenue": "10B",
            "funding_stage": "IPO",
            "total_funding": "2.3B",
            "phone": "+1-555-0199",
            "technologies": ["Python", "React", "PostgreSQL"],
            "industry": "Financial Services",
            "estimated_num_employees": 8000,
            "city": "San Francisco",
            "state": "CA",
            "country": "USA"
        }
    }

    # Mock updated company as a MagicMock with model_dump() method
    from unittest.mock import MagicMock
    mock_updated = MagicMock()
    mock_updated.model_dump.return_value = {
        "id": "test-company-id",
        "name": "Stripe",
        "domain": "stripe.com",
        "website": "https://stripe.com",
        "apollo_organization_id": "apollo-org-123",
        "revenue": None,
        "funding_stage": "IPO",
        "funding_total": None,
        "phone": "+1-555-0199",
        "technologies": ["Python", "React", "PostgreSQL"],
        "industry": "Financial Services",
        "company_size": "8000",
        "location": "San Francisco, CA, USA",
        "enriched_at": datetime.now(),
        "job_board_urls": {},
        "scraper_config": {},
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.companies_dao') as mock_dao:
        with patch('melting.connectors.apollo_client.apollo_client') as mock_apollo:
            mock_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_apollo.enrich_organization = AsyncMock(return_value=mock_apollo_data)
            mock_dao.update = AsyncMock(return_value=mock_updated)

            # Call manager
            result = await company_manager.enrich_from_apollo(
                company_id="test-company-id",
                user_id="test-user-id"
            )

            # Assertions
            assert result["apollo_organization_id"] == "apollo-org-123"
            assert result["funding_stage"] == "IPO"
            assert result["technologies"] == ["Python", "React", "PostgreSQL"]
            assert result["location"] == "San Francisco, CA, USA"
            assert result["phone"] == "+1-555-0199"

            # Verify calls
            mock_dao.get_by_id.assert_called_once_with("test-company-id")
            mock_apollo.enrich_organization.assert_called_once_with(
                domain="stripe.com",
                user_id="test-user-id"
            )
            mock_dao.update.assert_called_once()


@pytest.mark.asyncio
async def test_enrich_from_apollo_company_not_found():
    """Test enriching non-existent company fails"""
    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Company not found"):
            await company_manager.enrich_from_apollo(
                company_id="nonexistent-id",
                user_id="test-user-id"
            )


@pytest.mark.asyncio
async def test_enrich_from_apollo_no_domain():
    """Test enriching company without domain fails"""
    mock_company = Company(
        id="test-company-id",
        name="Test Corp",
        domain=None,  # No domain
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="must have domain"):
            await company_manager.enrich_from_apollo(
                company_id="test-company-id",
                user_id="test-user-id"
            )


@pytest.mark.asyncio
async def test_enrich_from_apollo_empty_user_id():
    """Test enriching with empty user ID fails"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await company_manager.enrich_from_apollo(
            company_id="test-company-id",
            user_id=""
        )


@pytest.mark.asyncio
async def test_fetch_apollo_jobs():
    """Test fetching jobs from Apollo"""
    # Mock company
    mock_company = Company(
        id="test-company-id",
        name="Stripe",
        domain="stripe.com",
        apollo_organization_id="apollo-org-123",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    # Mock Apollo job postings
    mock_postings = [
        {
            "id": "job-1",
            "title": "Backend Engineer",
            "location": "San Francisco, CA",
            "description": "Build payment APIs",
            "url": "https://stripe.com/jobs/1",
            "posted_at": "2025-01-15"
        },
        {
            "id": "job-2",
            "title": "Frontend Engineer",
            "location": "Remote",
            "description": "Build dashboard UI",
            "url": "https://stripe.com/jobs/2",
            "posted_at": "2025-01-14"
        }
    ]

    # Mock created jobs
    mock_created_jobs = [
        {
            "id": "job-db-1",
            "company_id": "test-company-id",
            "title": "Backend Engineer",
            "location": "San Francisco, CA",
            "scraper_source": "apollo"
        },
        {
            "id": "job-db-2",
            "company_id": "test-company-id",
            "title": "Frontend Engineer",
            "location": "Remote",
            "scraper_source": "apollo"
        }
    ]

    with patch('melting.core.dao.companies_dao') as mock_dao:
        with patch('melting.connectors.apollo_client.apollo_client') as mock_apollo:
            with patch('melting.core.jobs.job_manager.job_manager') as mock_job_manager:
                mock_dao.get_by_id = AsyncMock(return_value=mock_company)
                mock_apollo.get_organization_job_postings = AsyncMock(return_value=mock_postings)
                mock_job_manager.create_or_update_job = AsyncMock(
                    side_effect=mock_created_jobs
                )

                # Call manager
                result = await company_manager.fetch_apollo_jobs(
                    company_id="test-company-id",
                    user_id="test-user-id"
                )

                # Assertions
                assert len(result) == 2
                assert result[0]["title"] == "Backend Engineer"
                assert result[1]["title"] == "Frontend Engineer"

                # Verify calls
                mock_dao.get_by_id.assert_called_once_with("test-company-id")
                mock_apollo.get_organization_job_postings.assert_called_once_with(
                    organization_id="apollo-org-123",
                    user_id="test-user-id"
                )
                assert mock_job_manager.create_or_update_job.call_count == 2


@pytest.mark.asyncio
async def test_fetch_apollo_jobs_not_enriched():
    """Test fetching jobs for company without Apollo org ID fails"""
    mock_company = Company(
        id="test-company-id",
        name="Test Corp",
        domain="test.com",
        apollo_organization_id=None,  # Not enriched yet
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="must be enriched with Apollo first"):
            await company_manager.fetch_apollo_jobs(
                company_id="test-company-id",
                user_id="test-user-id"
            )


@pytest.mark.asyncio
async def test_fetch_apollo_jobs_company_not_found():
    """Test fetching jobs for non-existent company fails"""
    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Company not found"):
            await company_manager.fetch_apollo_jobs(
                company_id="nonexistent-id",
                user_id="test-user-id"
            )
