"""Module tests for CompanyManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.company.company_manager import CompanyManager
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


def create_mock_company(
    company_id: str = "company-123",
    name: str = "Acme Corp",
    domain: str = "acme.com",
    website: str = "https://acme.com",
    career_page_url: str = "https://acme.com/careers",
    industry: str = "Technology",
    enriched_at: datetime = None,
    apollo_organization_id: str = None,
    job_board_urls: dict = None,
    scrape_started_at: datetime = None,
    contacts_search_started_at: datetime = None,
) -> MagicMock:
    """Create a mock Company object for testing"""
    company = MagicMock()
    company.id = company_id
    company.name = name
    company.domain = domain
    company.website = website
    company.career_page_url = career_page_url
    company.industry = industry
    company.enriched_at = enriched_at
    company.apollo_organization_id = apollo_organization_id
    company.job_board_urls = job_board_urls
    company.scrape_started_at = scrape_started_at
    company.contacts_search_started_at = contacts_search_started_at
    company.model_dump = MagicMock(return_value={
        "id": company_id,
        "name": name,
        "domain": domain,
        "website": website,
        "career_page_url": career_page_url,
        "industry": industry,
        "enriched_at": enriched_at,
        "apollo_organization_id": apollo_organization_id,
        "job_board_urls": job_board_urls,
        "scrape_started_at": scrape_started_at,
        "contacts_search_started_at": contacts_search_started_at,
    })
    return company


class TestCompanyManagerGet:
    """Test get() functionality"""

    @pytest.mark.asyncio
    async def test_get_success(self):
        """Test getting company by ID"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.get("company-123")

            assert result["id"] == "company-123"
            assert result["name"] == "Acme Corp"
            mock_dao.get_by_id.assert_called_once_with("company-123")

    @pytest.mark.asyncio
    async def test_get_not_found(self):
        """Test getting non-existent company raises ResourceNotFoundException"""
        manager = CompanyManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Company not found"):
                await manager.get("nonexistent")

    @pytest.mark.asyncio
    async def test_get_empty_id(self):
        """Test getting with empty ID raises ValidationException"""
        manager = CompanyManager()

        with pytest.raises(ValidationException, match="Company ID is required"):
            await manager.get("")

        with pytest.raises(ValidationException, match="Company ID is required"):
            await manager.get("   ")


class TestCompanyManagerGetByDomain:
    """Test get_by_domain() functionality"""

    @pytest.mark.asyncio
    async def test_get_by_domain_success(self):
        """Test getting company by domain"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_domain = AsyncMock(return_value=mock_company)

            result = await manager.get_by_domain("acme.com")

            assert result["domain"] == "acme.com"
            mock_dao.get_by_domain.assert_called_once_with("acme.com")

    @pytest.mark.asyncio
    async def test_get_by_domain_not_found(self):
        """Test getting non-existent domain returns None"""
        manager = CompanyManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_domain = AsyncMock(return_value=None)

            result = await manager.get_by_domain("unknown.com")

            assert result is None

    @pytest.mark.asyncio
    async def test_get_by_domain_empty(self):
        """Test getting with empty domain raises ValidationException"""
        manager = CompanyManager()

        with pytest.raises(ValidationException, match="Domain is required"):
            await manager.get_by_domain("")


class TestCompanyManagerCreate:
    """Test create() functionality"""

    @pytest.mark.asyncio
    async def test_create_success(self):
        """Test creating a new company"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_name = AsyncMock(return_value=None)
            mock_dao.create = AsyncMock(return_value=mock_company)

            result = await manager.create(
                name="Acme Corp",
                website="https://acme.com",
                career_page_url="https://acme.com/careers",
            )

            assert result["name"] == "Acme Corp"
            mock_dao.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_duplicate_name(self):
        """Test creating company with duplicate name raises ValidationException"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_name = AsyncMock(return_value=mock_company)

            with pytest.raises(ValidationException, match="already exists"):
                await manager.create(name="Acme Corp")

    @pytest.mark.asyncio
    async def test_create_empty_name(self):
        """Test creating with empty name raises ValidationException"""
        manager = CompanyManager()

        with pytest.raises(ValidationException, match="Company name is required"):
            await manager.create(name="")


class TestCompanyManagerSearch:
    """Test search() functionality"""

    @pytest.mark.asyncio
    async def test_search_local_success(self):
        """Test searching companies locally"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.search = AsyncMock(return_value=[mock_company])

            result = await manager.search("Acme", limit=10)

            assert len(result) == 1
            assert result[0]["source"] == "local"

    @pytest.mark.asyncio
    async def test_search_empty_query(self):
        """Test searching with empty query raises ValidationException"""
        manager = CompanyManager()

        with pytest.raises(ValidationException, match="Search query is required"):
            await manager.search("")

    @pytest.mark.asyncio
    async def test_search_no_results_without_apollo(self):
        """Test searching with no results and no Apollo returns empty list"""
        manager = CompanyManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.search = AsyncMock(return_value=[])

            result = await manager.search("Unknown Company", include_apollo=False)

            assert result == []


class TestCompanyManagerHelpers:
    """Test helper methods"""

    def test_is_stale_with_none(self):
        """Test _is_stale returns True for None timestamp"""
        manager = CompanyManager()
        assert manager._is_stale(None) is True

    def test_is_stale_fresh_timestamp(self):
        """Test _is_stale returns False for fresh timestamp"""
        manager = CompanyManager()
        fresh = datetime.now()
        assert manager._is_stale(fresh, days=7) is False


class TestCompanyManagerContactEnrichment:
    """Test contact enrichment functionality"""

    @pytest.mark.asyncio
    async def test_enrich_contact_success(self):
        """Test enriching a contact with Apollo data"""
        manager = CompanyManager()
        mock_contact = {"id": "contact-123", "first_name": "John", "last_name": "Doe"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.connectors.apollo_client.apollo_client") as mock_apollo:

            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_companies_dao.get_by_id = AsyncMock(return_value=MagicMock(domain="company.com"))
            mock_apollo.enrich_person = AsyncMock(return_value={
                "email": "john@company.com",
                "phone_numbers": ["+1234567890"],
                "title": "Senior Recruiter",
            })
            mock_contacts_dao.update_contact = AsyncMock(return_value={
                "id": "contact-123",
                "email": "john@company.com",
            })

            result = await manager.enrich_contact("contact-123", "user-123")

            assert result["email"] == "john@company.com"

    @pytest.mark.asyncio
    async def test_enrich_contact_not_found(self):
        """Test enriching non-existent contact raises ResourceNotFoundException"""
        manager = CompanyManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact not found"):
                await manager.enrich_contact("nonexistent", "user-123")

    @pytest.mark.asyncio
    async def test_enrich_contact_empty_id(self):
        """Test enriching with empty contact ID raises ValidationException"""
        manager = CompanyManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.enrich_contact("", "user-123")


class TestCompanyManagerEnrichContactsBatch:
    """Test batch contact enrichment functionality"""

    @pytest.mark.asyncio
    async def test_enrich_contacts_batch_success(self):
        """Test enriching multiple contacts"""
        manager = CompanyManager()
        mock_contact = {"id": "contact-123", "first_name": "John", "last_name": "Doe", "enriched_at": None}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.connectors.apollo_client.apollo_client") as mock_apollo:

            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_companies_dao.get_by_id = AsyncMock(return_value=MagicMock(domain="company.com"))
            mock_apollo.enrich_person = AsyncMock(return_value={
                "email": "john@company.com",
            })
            mock_contacts_dao.update_contact = AsyncMock(return_value=mock_contact)

            result = await manager.enrich_contacts_batch(
                user_id="user-123",
                contact_ids=["contact-123"],
            )

            assert result["status"] == "success"
            assert result["credits_used"] == 1

    @pytest.mark.asyncio
    async def test_enrich_contacts_batch_no_contacts(self):
        """Test enriching with no contacts raises ValidationException"""
        manager = CompanyManager()

        with pytest.raises(ValidationException, match="must be provided"):
            await manager.enrich_contacts_batch(user_id="user-123")

    @pytest.mark.asyncio
    async def test_enrich_contacts_batch_too_many(self):
        """Test enriching too many contacts raises ValidationException"""
        manager = CompanyManager()
        contact_ids = [f"contact-{i}" for i in range(20)]

        with pytest.raises(ValidationException, match="Maximum"):
            await manager.enrich_contacts_batch(
                user_id="user-123",
                contact_ids=contact_ids,
            )


class TestCompanyManagerGetJobs:
    """Test get_jobs functionality"""

    @pytest.mark.asyncio
    async def test_get_jobs_from_cache(self):
        """Test getting jobs from cache when fresh jobs exist"""
        manager = CompanyManager()
        mock_company = create_mock_company()
        mock_job = MagicMock()
        mock_job.model_dump = MagicMock(return_value={
            "id": "job-123",
            "title": "Software Engineer",
            "company_id": "company-123",
        })
        mock_job.scraped_at = datetime.now()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.search = AsyncMock(return_value=[mock_job])
            mock_jobs_dao.get_user_jobs = AsyncMock(return_value=[])

            result = await manager.get_jobs(
                user_id="user-123",
                company_id="company-123",
                refresh=False,
            )

            assert result["source"] == "cache"
            assert result["count"] == 1
            assert len(result["jobs"]) == 1

    @pytest.mark.asyncio
    async def test_get_jobs_empty_cache_no_refresh(self):
        """Test getting jobs when cache is empty and refresh=False"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.search = AsyncMock(return_value=[])

            result = await manager.get_jobs(
                user_id="user-123",
                company_id="company-123",
                refresh=False,
            )

            assert result["source"] == "cache"
            assert result["count"] == 0
            assert result["message"] == "No jobs found in database"

    @pytest.mark.asyncio
    async def test_get_jobs_company_not_found(self):
        """Test getting jobs for non-existent company raises ResourceNotFoundException"""
        manager = CompanyManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Company not found"):
                await manager.get_jobs(
                    user_id="user-123",
                    company_id="nonexistent",
                )


class TestCompanyManagerGetContacts:
    """Test get_contacts functionality"""

    @pytest.mark.asyncio
    async def test_get_contacts_from_cache(self):
        """Test getting contacts from cache when fresh contacts exist"""
        manager = CompanyManager()
        mock_company = create_mock_company()
        mock_contacts = [
            {"id": "contact-1", "first_name": "John", "last_name": "Doe", "created_at": datetime.now()},
            {"id": "contact-2", "first_name": "Jane", "last_name": "Smith", "created_at": datetime.now()},
        ]

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_contacts_dao.get_by_company = AsyncMock(return_value=mock_contacts)
            mock_contacts_dao.get_user_contacts = AsyncMock(return_value=[])

            result = await manager.get_contacts(
                user_id="user-123",
                company_id="company-123",
                refresh=False,
            )

            assert result["source"] == "cache"
            assert result["count"] == 2

    @pytest.mark.asyncio
    async def test_get_contacts_empty_cache_no_refresh(self):
        """Test getting contacts when cache is empty and refresh=False"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_contacts_dao.get_by_company = AsyncMock(return_value=[])

            result = await manager.get_contacts(
                user_id="user-123",
                company_id="company-123",
                refresh=False,
            )

            assert result["source"] == "cache"
            assert result["count"] == 0
            assert result["message"] == "No contacts found in database"

    @pytest.mark.asyncio
    async def test_get_contacts_company_not_found(self):
        """Test getting contacts for non-existent company raises ResourceNotFoundException"""
        manager = CompanyManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Company not found"):
                await manager.get_contacts(
                    user_id="user-123",
                    company_id="nonexistent",
                )


class TestCompanyManagerGetIntel:
    """Test get_intel functionality"""

    @pytest.mark.asyncio
    async def test_get_intel_returns_cached_enrichment(self):
        """Test getting intel returns cached enrichment when fresh"""
        manager = CompanyManager()
        mock_company = create_mock_company(enriched_at=datetime.now())

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.get_intel(
                user_id="user-123",
                company_id="company-123",
            )

            assert result["id"] == "company-123"
            assert result["name"] == "Acme Corp"

    @pytest.mark.asyncio
    async def test_get_intel_enriches_when_stale(self):
        """Test getting intel triggers enrichment when data is stale"""
        manager = CompanyManager()
        # No enriched_at means needs enrichment
        mock_company = create_mock_company(enriched_at=None)

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.connectors.apollo_client.apollo_client") as mock_apollo:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_apollo.enrich_organization = AsyncMock(return_value={
                "name": "Acme Corp",
                "industry": "Technology",
                "employee_count": 500,
            })
            mock_companies_dao.update = AsyncMock(return_value=mock_company)

            result = await manager.get_intel(
                user_id="user-123",
                company_id="company-123",
            )

            # Should have called Apollo for enrichment
            mock_apollo.enrich_organization.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_intel_company_not_found(self):
        """Test getting intel for non-existent company raises ResourceNotFoundException"""
        manager = CompanyManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Company not found"):
                await manager.get_intel(
                    user_id="user-123",
                    company_id="nonexistent",
                )
