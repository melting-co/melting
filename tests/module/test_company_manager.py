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
    job_board_url: str = None,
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
    company.job_board_url = job_board_url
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
        "job_board_url": job_board_url,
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
        mock_apollo_response = {
            "organization": {
                "id": "apollo-123",
                "name": "Acme Corp",
                "website_url": "https://acme.com",
                "industry": "Technology",
            }
        }

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao, \
             patch("melting.connectors.apollo_client.apollo_client") as mock_apollo:
            mock_dao.get_by_domain = AsyncMock(return_value=None)
            mock_dao.create = AsyncMock(return_value=mock_company)
            mock_apollo.enrich_organization = AsyncMock(return_value=mock_apollo_response)

            result = await manager.create("acme.com")

            assert result["name"] == "Acme Corp"
            mock_dao.get_by_domain.assert_called_once_with("acme.com")
            mock_apollo.enrich_organization.assert_called_once_with(domain="acme.com")
            mock_dao.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_duplicate_domain(self):
        """Test creating company with duplicate domain returns existing"""
        manager = CompanyManager()
        mock_company = create_mock_company()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_domain = AsyncMock(return_value=mock_company)

            result = await manager.create("acme.com")
            assert result["name"] == "Acme Corp"

    @pytest.mark.asyncio
    async def test_create_empty_domain(self):
        """Test creating with empty domain raises ValidationException"""
        manager = CompanyManager()

        with pytest.raises(ValidationException, match="Company domain is required"):
            await manager.create("")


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
    """Test get_jobs functionality (fetches from DB cache only)"""

    @pytest.mark.asyncio
    async def test_get_jobs_from_cache(self):
        """Test getting jobs from cache when jobs exist"""
        manager = CompanyManager()

        # get_active_by_company_with_tracking returns dicts with tracking info
        mock_job_dict = {
            "id": "job-123",
            "title": "Software Engineer",
            "company_id": "company-123",
            "scraped_at": datetime.now(),
            "is_tracked": False,
            "tracking_status": None,
        }

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=[mock_job_dict])

            result = await manager.get_jobs(
                user_id="user-123",
                company_id="company-123",
            )

            assert result["count"] == 1
            assert len(result["jobs"]) == 1

    @pytest.mark.asyncio
    async def test_get_jobs_empty_cache(self):
        """Test getting jobs when cache is empty returns empty list"""
        manager = CompanyManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=[])

            result = await manager.get_jobs(
                user_id="user-123",
                company_id="company-123",
            )

            assert result["count"] == 0
            assert result["jobs"] == []

    @pytest.mark.asyncio
    async def test_get_jobs_with_role_filter(self):
        """Test getting jobs with role filter"""
        manager = CompanyManager()

        mock_jobs = [
            {"id": "job-1", "title": "Software Engineer"},
            {"id": "job-2", "title": "Product Manager"},
            {"id": "job-3", "title": "Senior Engineer"},
        ]

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=mock_jobs)

            result = await manager.get_jobs(
                user_id="user-123",
                company_id="company-123",
                role_filter="engineer",
            )

            # Should only return jobs with "engineer" in title
            assert result["count"] == 2
            assert all("Engineer" in j["title"] for j in result["jobs"])


class TestCompanyManagerGetContacts:
    """Test get_contacts functionality (fetches from DB cache only)"""

    @pytest.mark.asyncio
    async def test_get_contacts_from_cache(self):
        """Test getting contacts from cache when contacts exist"""
        manager = CompanyManager()
        mock_contacts = [
            {"id": "contact-1", "first_name": "John", "last_name": "Doe", "title": "Engineer", "created_at": datetime.now()},
            {"id": "contact-2", "first_name": "Jane", "last_name": "Smith", "title": "Recruiter", "created_at": datetime.now()},
        ]

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:
            mock_contacts_dao.get_by_company = AsyncMock(return_value=mock_contacts)
            mock_contacts_dao.get_user_contacts = AsyncMock(return_value=[])

            result = await manager.get_contacts(
                user_id="user-123",
                company_id="company-123",
            )

            assert result["count"] == 2
            assert len(result["contacts"]) == 2

    @pytest.mark.asyncio
    async def test_get_contacts_empty_cache(self):
        """Test getting contacts when cache is empty returns empty list"""
        manager = CompanyManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:
            mock_contacts_dao.get_by_company = AsyncMock(return_value=[])
            mock_contacts_dao.get_user_contacts = AsyncMock(return_value=[])

            result = await manager.get_contacts(
                user_id="user-123",
                company_id="company-123",
            )

            assert result["count"] == 0
            assert result["contacts"] == []

    @pytest.mark.asyncio
    async def test_get_contacts_with_title_filter(self):
        """Test getting contacts with title filter"""
        manager = CompanyManager()
        mock_contacts = [
            {"id": "contact-1", "first_name": "John", "last_name": "Doe", "title": "Software Engineer"},
            {"id": "contact-2", "first_name": "Jane", "last_name": "Smith", "title": "Recruiter"},
            {"id": "contact-3", "first_name": "Bob", "last_name": "Jones", "title": "Senior Engineer"},
        ]

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:
            mock_contacts_dao.get_by_company = AsyncMock(return_value=mock_contacts)
            mock_contacts_dao.get_user_contacts = AsyncMock(return_value=[])

            result = await manager.get_contacts(
                user_id="user-123",
                company_id="company-123",
                title_filter="engineer",
            )

            # Should only return contacts with "engineer" in title
            assert result["count"] == 2
            assert all("Engineer" in c["title"] for c in result["contacts"])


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


class TestCompanyManagerFindJobsFreshness:
    """Test find_jobs freshness_days parameter"""

    @pytest.mark.asyncio
    async def test_find_jobs_with_freshness_skips_discovery_when_fresh(self):
        """Test that find_jobs skips discovery when last_job_scrape_at is recent"""
        from datetime import timedelta, timezone

        manager = CompanyManager()

        # Company with recent scrape (1 hour ago)
        last_scrape = datetime.now(timezone.utc) - timedelta(hours=1)
        mock_company = create_mock_company()
        mock_company.last_job_scrape_at = last_scrape
        mock_company.job_scrape_status = "completed"
        mock_company.is_scrape_in_progress = MagicMock(return_value=False)

        mock_job_dict = {
            "id": "job-123",
            "title": "Software Engineer",
            "company_id": "company-123",
        }

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(
                return_value=[mock_job_dict]
            )

            result = await manager.find_jobs(
                user_id="user-123",
                company_id="company-123",
                freshness_days=1,  # Consider fresh if scraped within 1 day
            )

            assert result["discovery_status"] == "cached"
            assert result["count"] == 1
            assert "hours ago" in result["message"]
            # Should NOT have called _discover_jobs since data is fresh
            mock_companies_dao.update.assert_not_called()

    @pytest.mark.asyncio
    async def test_find_jobs_triggers_discovery_when_stale(self):
        """Test that find_jobs triggers discovery when last_job_scrape_at is too old"""
        from datetime import timedelta, timezone

        manager = CompanyManager()

        # Company with old scrape (3 days ago)
        last_scrape = datetime.now(timezone.utc) - timedelta(days=3)
        mock_company = create_mock_company(domain="acme.com")
        mock_company.last_job_scrape_at = last_scrape
        mock_company.job_scrape_status = "completed"
        mock_company.is_scrape_in_progress = MagicMock(return_value=False)

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.connectors.scraper_client.scraper_client") as mock_scraper, \
             patch("melting.core.dao.api_usage_dao.api_usage_dao") as mock_usage_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_companies_dao.update = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=[])
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"job_id": "scrape-123"})
            mock_usage_dao.record_usage = AsyncMock()

            result = await manager.find_jobs(
                user_id="user-123",
                company_id="company-123",
                freshness_days=1,  # Consider stale if older than 1 day
            )

            assert result["discovery_status"] == "pending"
            # Should have called scraper to queue discovery
            mock_scraper.queue_career_scrape.assert_called_once()

    @pytest.mark.asyncio
    async def test_find_jobs_no_freshness_check_without_param(self):
        """Test that find_jobs always triggers discovery when freshness_days not provided"""
        from datetime import timedelta, timezone

        manager = CompanyManager()

        # Company with very recent scrape (1 minute ago)
        last_scrape = datetime.now(timezone.utc) - timedelta(minutes=1)
        mock_company = create_mock_company(domain="acme.com")
        mock_company.last_job_scrape_at = last_scrape
        mock_company.job_scrape_status = "completed"
        mock_company.is_scrape_in_progress = MagicMock(return_value=False)

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.connectors.scraper_client.scraper_client") as mock_scraper, \
             patch("melting.core.dao.api_usage_dao.api_usage_dao") as mock_usage_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_companies_dao.update = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=[])
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"job_id": "scrape-123"})
            mock_usage_dao.record_usage = AsyncMock()

            result = await manager.find_jobs(
                user_id="user-123",
                company_id="company-123",
                # freshness_days not provided - should trigger discovery
            )

            assert result["discovery_status"] == "pending"
            # Should have called scraper even though data is recent
            mock_scraper.queue_career_scrape.assert_called_once()


class TestCompanyManagerFindJobsWaitForCompletion:
    """Test find_jobs wait_for_completion parameter"""

    @pytest.mark.asyncio
    async def test_find_jobs_wait_for_completion_calls_wait_for_scrape(self):
        """Test that find_jobs with wait_for_completion=True waits for scrape to complete"""
        manager = CompanyManager()

        mock_company = create_mock_company(domain="acme.com")
        mock_company.job_scrape_status = "completed"
        mock_company.is_scrape_in_progress = MagicMock(return_value=False)

        mock_job_dict = {
            "id": "job-123",
            "title": "Software Engineer",
        }

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.connectors.scraper_client.scraper_client") as mock_scraper, \
             patch("melting.core.dao.api_usage_dao.api_usage_dao") as mock_usage_dao, \
             patch.object(manager, "_wait_for_scrape", new_callable=AsyncMock) as mock_wait:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_companies_dao.update = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=[])
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"job_id": "scrape-123"})
            mock_usage_dao.record_usage = AsyncMock()

            # _wait_for_scrape returns the final result
            mock_wait.return_value = {
                "jobs": [mock_job_dict],
                "count": 1,
                "discovery_status": "completed",
                "message": "Found 1 jobs after scrape",
            }

            result = await manager.find_jobs(
                user_id="user-123",
                company_id="company-123",
                wait_for_completion=True,
            )

            assert result["discovery_status"] == "completed"
            mock_wait.assert_called_once()

    @pytest.mark.asyncio
    async def test_find_jobs_without_wait_returns_immediately(self):
        """Test that find_jobs without wait_for_completion returns immediately after queueing"""
        manager = CompanyManager()

        mock_company = create_mock_company(domain="acme.com")
        mock_company.job_scrape_status = "completed"
        mock_company.is_scrape_in_progress = MagicMock(return_value=False)

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.connectors.scraper_client.scraper_client") as mock_scraper, \
             patch("melting.core.dao.api_usage_dao.api_usage_dao") as mock_usage_dao, \
             patch.object(manager, "_wait_for_scrape", new_callable=AsyncMock) as mock_wait:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_companies_dao.update = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=[])
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"job_id": "scrape-123"})
            mock_usage_dao.record_usage = AsyncMock()

            result = await manager.find_jobs(
                user_id="user-123",
                company_id="company-123",
                wait_for_completion=False,  # Default, but explicit
            )

            assert result["discovery_status"] == "pending"
            # _wait_for_scrape should NOT have been called
            mock_wait.assert_not_called()


class TestCompanyManagerWaitForScrape:
    """Test _wait_for_scrape polling behavior"""

    @pytest.mark.asyncio
    async def test_wait_for_scrape_returns_when_status_completed(self):
        """Test that _wait_for_scrape returns once status is completed"""
        manager = CompanyManager()

        mock_company = create_mock_company()
        mock_company.job_scrape_status = "completed"

        mock_job_dict = {
            "id": "job-123",
            "title": "Software Engineer",
        }

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(
                return_value=[mock_job_dict]
            )

            result = await manager._wait_for_scrape(
                user_id="user-123",
                company_id="company-123",
                max_wait=10,
                poll_interval=1,
            )

            assert result["discovery_status"] == "completed"
            assert result["count"] == 1
            # Should have only polled once since status was already completed
            assert mock_companies_dao.get_by_id.call_count == 1

    @pytest.mark.asyncio
    async def test_wait_for_scrape_polls_until_complete(self):
        """Test that _wait_for_scrape polls until status changes from processing"""
        import asyncio

        manager = CompanyManager()

        # First call: status is processing
        # Second call: status is completed
        mock_company_processing = create_mock_company()
        mock_company_processing.job_scrape_status = "processing"

        mock_company_completed = create_mock_company()
        mock_company_completed.job_scrape_status = "completed"

        mock_job_dict = {
            "id": "job-123",
            "title": "Software Engineer",
        }

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:

            # Return processing first, then completed
            mock_companies_dao.get_by_id = AsyncMock(
                side_effect=[mock_company_processing, mock_company_completed]
            )
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(
                return_value=[mock_job_dict]
            )

            result = await manager._wait_for_scrape(
                user_id="user-123",
                company_id="company-123",
                max_wait=10,
                poll_interval=1,
            )

            assert result["discovery_status"] == "completed"
            # Should have polled twice
            assert mock_companies_dao.get_by_id.call_count == 2
            # Should have slept once between polls
            mock_sleep.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_wait_for_scrape_timeout(self):
        """Test that _wait_for_scrape returns after timeout even if status still processing"""
        import time

        manager = CompanyManager()

        mock_company = create_mock_company()
        mock_company.job_scrape_status = "processing"  # Always processing

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("asyncio.sleep", new_callable=AsyncMock):

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(return_value=[])

            # Use very short max_wait for test
            result = await manager._wait_for_scrape(
                user_id="user-123",
                company_id="company-123",
                max_wait=0.1,  # Very short max_wait
                poll_interval=0.05,
            )

            # Should still return with completed status even on timeout
            assert result["discovery_status"] == "completed"

    @pytest.mark.asyncio
    async def test_wait_for_scrape_with_role_filter(self):
        """Test that _wait_for_scrape applies role filter to returned jobs"""
        manager = CompanyManager()

        mock_company = create_mock_company()
        mock_company.job_scrape_status = "completed"

        mock_jobs = [
            {"id": "job-1", "title": "Software Engineer"},
            {"id": "job-2", "title": "Product Manager"},
            {"id": "job-3", "title": "Senior Engineer"},
        ]

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.get_active_by_company_with_tracking = AsyncMock(
                return_value=mock_jobs
            )

            result = await manager._wait_for_scrape(
                user_id="user-123",
                company_id="company-123",
                role_filter="engineer",
            )

            assert result["count"] == 2
            assert all("Engineer" in j["title"] for j in result["jobs"])


class TestCompanyManagerFindContactsFreshness:
    """Test find_contacts freshness_days parameter"""

    @pytest.mark.asyncio
    async def test_find_contacts_with_freshness_skips_discovery_when_fresh(self):
        """Test that find_contacts skips discovery when last_contacts_search_at is recent"""
        from datetime import timedelta, timezone

        manager = CompanyManager()

        # Company with recent contact search (1 day ago)
        last_search = datetime.now(timezone.utc) - timedelta(days=1)

        mock_contacts = [
            {"id": "contact-1", "first_name": "John", "last_name": "Doe", "title": "Recruiter"},
        ]

        with patch.object(manager, "get", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch.object(manager, "_with_user_contact_tracking", new_callable=AsyncMock) as mock_tracking:

            mock_get.return_value = {
                "id": "company-123",
                "name": "Acme Corp",
                "last_contacts_search_at": last_search,
            }
            mock_contacts_dao.get_by_company = AsyncMock(return_value=mock_contacts)
            mock_tracking.return_value = mock_contacts

            result = await manager.find_contacts(
                user_id="user-123",
                company_id="company-123",
                freshness_days=7,  # Consider fresh if searched within 7 days
            )

            assert result["discovery_status"] == "cached"
            assert result["count"] == 1
            assert "days ago" in result["message"]

    @pytest.mark.asyncio
    async def test_find_contacts_triggers_discovery_when_stale(self):
        """Test that find_contacts triggers discovery when last_contacts_search_at is too old"""
        from datetime import timedelta, timezone

        manager = CompanyManager()

        # Company with old contact search (10 days ago)
        last_search = datetime.now(timezone.utc) - timedelta(days=10)

        mock_contacts = [
            {"id": "contact-1", "first_name": "John", "last_name": "Doe", "title": "Recruiter"},
        ]

        with patch.object(manager, "get", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch.object(manager, "_discover_contacts", new_callable=AsyncMock) as mock_discover, \
             patch.object(manager, "_with_user_contact_tracking", new_callable=AsyncMock) as mock_tracking:

            mock_get.return_value = {
                "id": "company-123",
                "name": "Acme Corp",
                "apollo_organization_id": "apollo-123",
                "last_contacts_search_at": last_search,
                "contacts_search_started_at": None,
            }
            mock_companies_dao.update = AsyncMock()
            mock_contacts_dao.get_by_company = AsyncMock(return_value=mock_contacts)
            mock_discover.return_value = {
                "total_discovered": 5,
                "message": "Discovered 5 contacts from Apollo",
            }
            mock_tracking.return_value = mock_contacts

            result = await manager.find_contacts(
                user_id="user-123",
                company_id="company-123",
                freshness_days=7,  # Consider stale if older than 7 days
            )

            assert result["discovery_status"] == "triggered"
            # Should have called _discover_contacts
            mock_discover.assert_called_once()

    @pytest.mark.asyncio
    async def test_find_contacts_no_freshness_check_without_param(self):
        """Test that find_contacts always triggers discovery when freshness_days not provided"""
        from datetime import timedelta, timezone

        manager = CompanyManager()

        # Company with very recent contact search (1 minute ago)
        last_search = datetime.now(timezone.utc) - timedelta(minutes=1)

        mock_contacts = [
            {"id": "contact-1", "first_name": "John", "last_name": "Doe", "title": "Recruiter"},
        ]

        with patch.object(manager, "get", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch.object(manager, "_discover_contacts", new_callable=AsyncMock) as mock_discover, \
             patch.object(manager, "_with_user_contact_tracking", new_callable=AsyncMock) as mock_tracking:

            mock_get.return_value = {
                "id": "company-123",
                "name": "Acme Corp",
                "apollo_organization_id": "apollo-123",
                "last_contacts_search_at": last_search,
                "contacts_search_started_at": None,
            }
            mock_companies_dao.update = AsyncMock()
            mock_contacts_dao.get_by_company = AsyncMock(return_value=mock_contacts)
            mock_discover.return_value = {
                "total_discovered": 5,
                "message": "Discovered 5 contacts from Apollo",
            }
            mock_tracking.return_value = mock_contacts

            result = await manager.find_contacts(
                user_id="user-123",
                company_id="company-123",
                # freshness_days not provided - should trigger discovery
            )

            assert result["discovery_status"] == "triggered"
            # Should have called _discover_contacts even though data is recent
            mock_discover.assert_called_once()
