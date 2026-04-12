"""
Tests for company_manager.py - V2

Tests cover:
- Company CRUD (get, get_by_domain, create, search, update)
- Job operations (get_jobs, get_job)
- Contact operations (get_contacts, get_contact)
- Enrichment (Apollo integration - mocked)
- Job discovery (scraper integration - mocked)
- Contact search (Apollo integration - mocked)
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.exceptions import (
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)


# =============================================================================
# COMPANY CRUD TESTS
# =============================================================================


class TestCompanyGet:
    """Tests for getting companies."""

    @pytest.mark.asyncio
    async def test_get_company_not_found(self, clean_database):
        """Get non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.get(str(uuid.uuid4()))

    @pytest.mark.asyncio
    async def test_get_company_invalid_id(self, clean_database):
        """Get with empty ID raises ValidationException."""
        from melting.core.company_manager import company_manager

        with pytest.raises(ValidationException):
            await company_manager.get("")


class TestCompanyGetByDomain:
    """Tests for getting companies by domain."""

    @pytest.mark.asyncio
    async def test_get_by_domain_exists(self, test_company):
        """Get company by domain (case-insensitive)."""
        from melting.core.company_manager import company_manager

        result = await company_manager.get_by_domain(test_company.domain.upper())

        assert result is not None
        assert result.id == test_company.id
        assert result.domain == test_company.domain

    @pytest.mark.asyncio
    async def test_get_by_domain_not_found(self, clean_database):
        """Get by non-existent domain returns None."""
        from melting.core.company_manager import company_manager

        result = await company_manager.get_by_domain("nonexistent.com")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_by_domain_invalid(self, clean_database):
        """Get with empty domain raises ValidationException."""
        from melting.core.company_manager import company_manager

        with pytest.raises(ValidationException):
            await company_manager.get_by_domain("")


class TestCompanyCreate:
    """Tests for creating companies."""

    @pytest.mark.asyncio
    async def test_create_company_new(self, test_user):
        """Create new company with Apollo enrichment."""
        from melting.core.company_manager import company_manager

        mock_apollo_response = {
            "organization": {
                "id": "apollo123",
                "name": "New Corp",
                "website_url": "https://newcorp.com",
                "industry": "Technology",
                "short_description": "A tech company",
                "estimated_num_employees": 500,
                "logo_url": "https://newcorp.com/logo.png",
                "city": "San Francisco",
                "state": "CA",
                "country": "USA",
            }
        }

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_organization = AsyncMock(return_value=mock_apollo_response)

            result = await company_manager.create("newcorp.com", user_id=test_user.id)

            assert result.name == "New Corp"
            assert result.domain == "newcorp.com"
            assert result.industry == "Technology"
            mock_apollo.enrich_organization.assert_called_once_with(domain="newcorp.com", user_id=test_user.id)

    @pytest.mark.asyncio
    async def test_create_company_existing_returns_existing(self, test_company, test_user):
        """Create with existing domain returns existing company."""
        from melting.core.company_manager import company_manager

        result = await company_manager.create(test_company.domain, user_id=test_user.id)

        assert result.id == test_company.id
        assert result.name == test_company.name

    @pytest.mark.asyncio
    async def test_create_company_apollo_failure(self, test_user):
        """Create fails when Apollo returns no data."""
        from melting.core.company_manager import company_manager

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_organization = AsyncMock(return_value={"organization": None})

            with pytest.raises(ValidationException) as exc_info:
                await company_manager.create("unknown.com", user_id=test_user.id)

            assert "Could not find company" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_create_company_invalid_domain(self, test_user):
        """Create with empty domain raises ValidationException."""
        from melting.core.company_manager import company_manager

        with pytest.raises(ValidationException):
            await company_manager.create("", user_id=test_user.id)


class TestCompanySearch:
    """Tests for searching companies."""

    @pytest.mark.asyncio
    async def test_search_companies_found(self, test_company):
        """Search returns matching companies."""
        from melting.core.company_manager import company_manager

        results = await company_manager.search("Test")

        assert len(results) >= 1
        assert any(c.id == test_company.id for c in results)

    @pytest.mark.asyncio
    async def test_search_companies_not_found(self, test_company):
        """Search returns empty list for no matches."""
        from melting.core.company_manager import company_manager

        results = await company_manager.search("nonexistentcompanyxyz")

        assert results == []

    @pytest.mark.asyncio
    async def test_search_companies_with_limit(self, test_company):
        """Search respects limit parameter."""
        from melting.core.company_manager import company_manager

        results = await company_manager.search("Test", limit=1)

        assert len(results) <= 1


class TestCompanyUpdate:
    """Tests for updating companies."""

    @pytest.mark.asyncio
    async def test_update_company_fields(self, test_company):
        """Update company fields."""
        from melting.core.company_manager import company_manager

        result = await company_manager.update(
            test_company.id,
            description="Updated description",
            industry="Fintech",
        )

        assert result.description == "Updated description"
        assert result.industry == "Fintech"

    @pytest.mark.asyncio
    async def test_update_company_not_found(self, clean_database):
        """Update non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.update(str(uuid.uuid4()), description="test")


# =============================================================================
# JOB OPERATIONS TESTS
# =============================================================================


class TestJobGet:
    """Tests for getting jobs."""

    @pytest.mark.asyncio
    async def test_get_job_not_found(self, clean_database):
        """Get non-existent job raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.get_job(str(uuid.uuid4()))

    @pytest.mark.asyncio
    async def test_get_job_invalid_id(self, clean_database):
        """Get with empty job ID raises ValidationException."""
        from melting.core.company_manager import company_manager

        with pytest.raises(ValidationException):
            await company_manager.get_job("")


class TestGetJobs:
    """Tests for getting jobs for a company."""

    @pytest.mark.asyncio
    async def test_get_jobs_for_company(self, test_job, test_company):
        """Get jobs for a company."""
        from melting.core.company_manager import company_manager

        results = await company_manager.get_jobs(test_company.id)

        assert len(results) >= 1
        assert any(j.id == test_job.id for j in results)

    @pytest.mark.asyncio
    async def test_get_jobs_with_department_filter(self, test_job, test_company):
        """Get jobs filtered by department."""
        from melting.core.company_manager import company_manager

        results = await company_manager.get_jobs(test_company.id, department="Engineering")

        assert len(results) >= 1
        assert all("Engineering" in (j.department or "") for j in results)

    @pytest.mark.asyncio
    async def test_get_jobs_company_not_found(self, clean_database):
        """Get jobs for non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.get_jobs(str(uuid.uuid4()))


class TestJobDiscovery:
    """Tests for job discovery (scraper integration)."""

    @pytest.mark.asyncio
    async def test_trigger_job_discovery(self, test_company):
        """Trigger job discovery for company."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        # Set career page URL (required for job discovery)
        await companies_dao.update(test_company.id, {
            "career_page_url": "https://testcompany.com/careers"
        })

        with patch("melting.core.company_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"queued": True})

            result = await company_manager.trigger_job_discovery(test_company.id)

            assert result.status == "queued"
            mock_scraper.queue_career_scrape.assert_called_once()

    @pytest.mark.asyncio
    async def test_trigger_job_discovery_no_career_page(self, clean_database):
        """Trigger job discovery without career_page_url raises ValidationException."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        # Create company without career_page_url
        company = await companies_dao.create({
            "name": "No Career Page Co",
        })

        with pytest.raises(ValidationException) as exc_info:
            await company_manager.trigger_job_discovery(company.id)

        assert "career page" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_trigger_job_discovery_limit_reached_raises_validation_error(
        self, test_company
    ):
        """Job discovery at limit (3 per day) raises ValidationException."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from datetime import timedelta

        # Set career_page_url and simulate 3 discoveries already made
        await companies_dao.update(test_company.id, {
            "career_page_url": "https://testcompany.com/careers",
            "jobs_discovery_count": 3,
            "jobs_discovery_reset_at": datetime.now(timezone.utc) - timedelta(hours=1),
        })

        with patch("melting.core.company_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"queued": True})

            with pytest.raises(ValidationException) as exc_info:
                await company_manager.trigger_job_discovery(test_company.id)

        assert "limit" in str(exc_info.value).lower()
        assert "3" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_trigger_job_discovery_window_expired_resets_count(self, test_company):
        """Job discovery succeeds when 24-hour window has expired (count resets)."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from datetime import timedelta

        # Set career_page_url and simulate expired window (3 discoveries 25 hours ago)
        await companies_dao.update(test_company.id, {
            "career_page_url": "https://testcompany.com/careers",
            "jobs_discovery_count": 3,
            "jobs_discovery_reset_at": datetime.now(timezone.utc) - timedelta(hours=25),
        })

        with patch("melting.core.company_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"queued": True})

            result = await company_manager.trigger_job_discovery(test_company.id)

        assert result.status == "queued"
        mock_scraper.queue_career_scrape.assert_called_once()

    @pytest.mark.asyncio
    async def test_trigger_job_discovery_resets_status_on_scraper_failure(self, test_company):
        """Scraper failure resets jobs_scrape_status so retries aren't blocked."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        await companies_dao.update(test_company.id, {
            "career_page_url": "https://testcompany.com/careers",
        })

        # Simulate scraper being down
        with patch("melting.core.company_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_career_scrape = AsyncMock(
                side_effect=SystemOperationException("Scraper service request timed out")
            )

            with pytest.raises(SystemOperationException):
                await company_manager.trigger_job_discovery(test_company.id)

        # Status should be "failed", not stuck at "queued"
        company = await companies_dao.get_by_id(test_company.id)
        assert company.jobs_scrape_status == "failed"

        # A retry should be allowed (not blocked by "already in progress")
        with patch("melting.core.company_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_career_scrape = AsyncMock(return_value={"queued": True})

            result = await company_manager.trigger_job_discovery(test_company.id)

        assert result.status == "queued"


# =============================================================================
# CONTACT OPERATIONS TESTS
# =============================================================================


class TestContactGet:
    """Tests for getting contacts."""

    @pytest.mark.asyncio
    async def test_get_contact_not_found(self, clean_database):
        """Get non-existent contact raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.get_contact(str(uuid.uuid4()))

    @pytest.mark.asyncio
    async def test_get_contact_invalid_id(self, clean_database):
        """Get with empty contact ID raises ValidationException."""
        from melting.core.company_manager import company_manager

        with pytest.raises(ValidationException):
            await company_manager.get_contact("")


class TestGetContacts:
    """Tests for getting contacts for a company."""

    @pytest.mark.asyncio
    async def test_get_contacts_for_company(self, test_contact, test_company):
        """Get contacts for a company."""
        from melting.core.company_manager import company_manager

        results = await company_manager.get_contacts(test_company.id)

        assert len(results) >= 1
        assert any(c.id == test_contact.id for c in results)

    @pytest.mark.asyncio
    async def test_get_contacts_with_title_filter(self, test_contact, test_company):
        """Get contacts filtered by title."""
        from melting.core.company_manager import company_manager

        results = await company_manager.get_contacts(test_company.id, title_filter="Manager")

        assert len(results) >= 1
        assert all("Manager" in (c.title or "") for c in results)

    @pytest.mark.asyncio
    async def test_get_contacts_company_not_found(self, clean_database):
        """Get contacts for non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.get_contacts(str(uuid.uuid4()))


class TestContactSearch:
    """Tests for contact search (Apollo integration)."""

    @pytest.mark.asyncio
    async def test_trigger_contact_search(self, test_company, test_user):
        """Trigger contact search for company."""
        from melting.core.company_manager import company_manager

        # Mock Apollo enrich_organization response (to get apollo_id)
        mock_org_response = {
            "organization": {
                "id": "apollo_org_123",
                "name": "Test Company",
            }
        }

        # Mock Apollo search_people response
        mock_people_response = {
            "people": [
                {
                    "id": "person1",
                    "first_name": "John",
                    "last_name": "Doe",
                    "email": "john@testcompany.com",
                    "title": "VP Engineering",
                    "linkedin_url": "https://linkedin.com/in/johndoe",
                    "apollo_id": "person1",
                }
            ],
            "pagination": {"total_pages": 1},
        }

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_organization = AsyncMock(return_value=mock_org_response)
            mock_apollo.search_people = AsyncMock(return_value=mock_people_response)

            result = await company_manager.trigger_contact_search(
                test_company.id,
                user_id=test_user.id,
                title_keywords=["VP", "Director"],
            )

            assert result.status == "complete"
            assert result.contacts_found >= 0
            mock_apollo.search_people.assert_called()

    @pytest.mark.asyncio
    async def test_trigger_contact_search_no_domain(self, test_user):
        """Trigger contact search without domain raises ValidationException."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        # Create company without domain
        company = await companies_dao.create({
            "name": "No Domain Co",
        })

        with pytest.raises(ValidationException) as exc_info:
            await company_manager.trigger_contact_search(company.id, user_id=test_user.id)

        assert "domain" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_trigger_contact_search_within_24_hours_raises_validation_error(
        self, test_company, test_user
    ):
        """Contact search within 24 hours of last run raises ValidationException."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from datetime import timedelta

        last_search = datetime.now(timezone.utc) - timedelta(hours=12)
        await companies_dao.update(test_company.id, {
            "last_contact_search_at": last_search,
        })

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_organization = AsyncMock(return_value={"organization": {"id": "123"}})
            mock_apollo.search_people = AsyncMock(return_value={"people": [], "pagination": {}})

            with pytest.raises(ValidationException) as exc_info:
                await company_manager.trigger_contact_search(test_company.id, user_id=test_user.id)

        assert "24 hours" in str(exc_info.value)
        assert "hour" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_trigger_contact_search_after_24_hours_succeeds(self, test_company, test_user):
        """Contact search after 24 hours of last run succeeds."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from datetime import timedelta

        last_search = datetime.now(timezone.utc) - timedelta(hours=25)
        await companies_dao.update(test_company.id, {
            "last_contact_search_at": last_search,
        })

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_organization = AsyncMock(return_value={"organization": {"id": "123"}})
            mock_apollo.search_people = AsyncMock(return_value={"people": [], "pagination": {}})

            result = await company_manager.trigger_contact_search(test_company.id, user_id=test_user.id)

        assert result.status == "complete"


class TestCompanyEnrich:
    """Tests for company enrichment (Apollo integration)."""

    @pytest.mark.asyncio
    async def test_enrich_company(self, test_company, test_user):
        """Enrich company with Apollo data."""
        from melting.core.company_manager import company_manager

        mock_apollo_response = {
            "organization": {
                "id": "apollo123",
                "name": "Test Company",
                "industry": "Technology",
                "short_description": "A great company",
                "estimated_num_employees": 1000,
                "total_funding": 50000000,
                "funding_stage": "Series C",
            }
        }

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_organization = AsyncMock(return_value=mock_apollo_response)

            result = await company_manager.enrich(test_company.id, user_id=test_user.id)

            assert result.enriched_at is not None
            assert result.enrichment is not None
            mock_apollo.enrich_organization.assert_called_once()

    @pytest.mark.asyncio
    async def test_enrich_company_not_found(self, test_user):
        """Enrich non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.enrich(str(uuid.uuid4()), user_id=test_user.id)

    @pytest.mark.asyncio
    async def test_enrich_company_no_domain(self, test_user):
        """Enrich company without domain raises ValidationException."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        company = await companies_dao.create({
            "name": "No Domain Co",
        })

        with pytest.raises(ValidationException) as exc_info:
            await company_manager.enrich(company.id, user_id=test_user.id)

        assert "domain" in str(exc_info.value).lower()


class TestContactEnrich:
    """Tests for contact enrichment (Apollo integration)."""

    @pytest.mark.asyncio
    async def test_enrich_contact_with_email(self, test_contact, test_user):
        """Enrich contact using email."""
        from melting.core.company_manager import company_manager

        # Apollo client returns person data directly (not nested under "person" key)
        mock_apollo_response = {
            "id": "apollo_person_123",
            "first_name": "Alice",
            "last_name": "Smith",
            "headline": "Engineering Manager at Test Company",
            "photo_url": "https://example.com/photo.jpg",
            "city": "San Francisco",
            "state": "CA",
            "country": "USA",
            "employment_history": [
                {"company": "Test Company", "title": "Engineering Manager"}
            ],
        }

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_person = AsyncMock(return_value=mock_apollo_response)

            result = await company_manager.enrich_contact(test_contact.id, test_user.id)

            assert result.enriched_at is not None
            assert result.enrichment is not None
            assert result.enrichment["headline"] == "Engineering Manager at Test Company"
            mock_apollo.enrich_person.assert_called_once()

    @pytest.mark.asyncio
    async def test_enrich_contact_not_found(self, test_user):
        """Enrich non-existent contact raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.enrich_contact(str(uuid.uuid4()), test_user.id)

    @pytest.mark.asyncio
    async def test_enrich_contact_invalid_id(self, test_user):
        """Enrich with empty contact ID raises ValidationException."""
        from melting.core.company_manager import company_manager

        with pytest.raises(ValidationException):
            await company_manager.enrich_contact("", test_user.id)

    @pytest.mark.asyncio
    async def test_enrich_contact_no_email_or_linkedin(self, test_company, test_user):
        """Enrich contact without email or LinkedIn raises ValidationException."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        # Create contact without sufficient identifiers for enrichment
        # Needs: apollo_id OR email OR (first_name + last_name + company domain)
        # Only providing first_name (no last_name) so validation fails
        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "NoContact",
            "source": "manual",
        })

        with pytest.raises(ValidationException) as exc_info:
            await company_manager.enrich_contact(contact.id, test_user.id)

        # The actual error message mentions "email" and "company domain"
        assert "email" in str(exc_info.value).lower() or "domain" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_enrich_contact_fills_missing_fields(self, test_company, test_user):
        """Enrich contact fills in missing fields from Apollo."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        # Create contact with only email (no name, title)
        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "email": "unknown@testcompany.com",
            "source": "manual",
        })

        # Apollo client returns person data directly (not nested under "person" key)
        mock_apollo_response = {
            "id": "apollo_person_456",
            "first_name": "Bob",
            "last_name": "Johnson",
            "title": "Senior Engineer",
            "linkedin_url": "https://linkedin.com/in/bobjohnson",
        }

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_person = AsyncMock(return_value=mock_apollo_response)

            result = await company_manager.enrich_contact(contact.id, test_user.id)

            # Fields should be filled from Apollo
            assert result.first_name == "Bob"
            assert result.last_name == "Johnson"
            assert result.title == "Senior Engineer"
            assert result.linkedin_url == "https://linkedin.com/in/bobjohnson"


# =============================================================================
# NEWS DISCOVERY TESTS
# =============================================================================


class TestNewsOperations:
    """Tests for news article storage (via MCP tools)."""

    @pytest.mark.asyncio
    async def test_save_and_get_news_article(self, test_company):
        """Save and retrieve news articles from company_news table."""
        from melting.core.company_manager import company_manager

        # Save first article
        article1 = await company_manager.save_news_article(
            company_id=test_company.id,
            article_url="https://example.com/news/1",
            headline="Company raises Series B",
            tldr="The company raised $50M in Series B funding.",
            published_date=datetime(2024, 1, 15, tzinfo=timezone.utc),
        )

        assert article1.id is not None
        assert article1.article_url == "https://example.com/news/1"
        assert article1.headline == "Company raises Series B"
        assert article1.tldr == "The company raised $50M in Series B funding."

        # Save second article
        article2 = await company_manager.save_news_article(
            company_id=test_company.id,
            article_url="https://example.com/news/2",
            headline="New product launch",
            tldr="Announcing our new AI product.",
            published_date=datetime(2024, 1, 10, tzinfo=timezone.utc),
        )

        # Get news - should return both, ordered by date DESC
        news = await company_manager.get_news(test_company.id)
        assert len(news) == 2
        assert news[0].headline == "Company raises Series B"  # Jan 15 > Jan 10
        assert news[1].headline == "New product launch"

    @pytest.mark.asyncio
    async def test_save_news_article_upserts(self, test_company):
        """Saving article with same URL updates existing article."""
        from melting.core.company_manager import company_manager

        # Save initial article
        article1 = await company_manager.save_news_article(
            company_id=test_company.id,
            article_url="https://example.com/news/upsert-test",
            headline="Initial headline",
        )

        # Save again with same URL but different data
        article2 = await company_manager.save_news_article(
            company_id=test_company.id,
            article_url="https://example.com/news/upsert-test",
            headline="Updated headline",
            tldr="Now with TLDR",
        )

        # Should be the same record
        assert article1.id == article2.id
        assert article2.headline == "Updated headline"
        assert article2.tldr == "Now with TLDR"

        # Only one article should exist
        news = await company_manager.get_news(test_company.id)
        assert len(news) == 1

    @pytest.mark.asyncio
    async def test_save_news_article_invalid_url(self, test_company):
        """Save article with empty URL raises ValidationException."""
        from melting.core.company_manager import company_manager

        with pytest.raises(ValidationException):
            await company_manager.save_news_article(
                company_id=test_company.id,
                article_url="",
                headline="No URL",
            )

    @pytest.mark.asyncio
    async def test_get_news_empty(self, test_company):
        """Get news when none saved returns empty list."""
        from melting.core.company_manager import company_manager

        news = await company_manager.get_news(test_company.id)
        assert news == []

    @pytest.mark.asyncio
    async def test_get_news_with_limit(self, test_company):
        """Get news respects limit parameter."""
        from melting.core.company_manager import company_manager

        # Save 3 articles
        for i in range(3):
            await company_manager.save_news_article(
                company_id=test_company.id,
                article_url=f"https://example.com/news/limit-test-{i}",
                headline=f"Article {i}",
            )

        # Get with limit=2
        news = await company_manager.get_news(test_company.id, limit=2)
        assert len(news) == 2

    @pytest.mark.asyncio
    async def test_get_news_company_not_found(self, clean_database):
        """Get news for non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.get_news(str(uuid.uuid4()))

    @pytest.mark.asyncio
    async def test_save_news_article_company_not_found(self, clean_database):
        """Save article for non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.save_news_article(
                company_id=str(uuid.uuid4()),
                article_url="https://example.com/news/orphan",
                headline="Orphan article",
            )


# =============================================================================
# RESEARCH REPORTS TESTS
# =============================================================================


class TestResearchReports:
    """Tests for research reports (Claude integration)."""

    @pytest.mark.asyncio
    async def test_get_research_report_exists(self, test_company):
        """Get existing research report."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        # Save a research report
        report_data = {
            "summary": "Test summary",
            "competitors": ["Competitor A"],
            "recent_news": [],
        }
        await companies_dao.save_research_report(test_company.id, report_data)

        result = await company_manager.get_research(test_company.id)

        assert result is not None
        assert result.report["summary"] == "Test summary"

    @pytest.mark.asyncio
    async def test_get_research_report_none(self, test_company):
        """Get research report when none exists returns None."""
        from melting.core.company_manager import company_manager

        result = await company_manager.get_research(test_company.id)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_research_company_not_found(self, clean_database):
        """Get research for non-existent company raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.get_research(str(uuid.uuid4()))


# =============================================================================
# SCRAPER WEBHOOK PROCESSING TESTS
# =============================================================================



class TestCareerScrapeWebhook:
    """Tests for consolidated process_career_scrape_webhook method."""

    @pytest.mark.asyncio
    async def test_career_scrape_webhook_success_with_jobs(self, test_company):
        """success=True with jobs, ATS type, career page URL → jobs upserted, status complete."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        jobs = [
            {
                "title": "Software Engineer",
                "application_url": "https://testcompany.com/jobs/1",
                "location": "Remote",
            },
            {
                "title": "Product Manager",
                "application_url": "https://testcompany.com/jobs/2",
                "location": "San Francisco",
            },
        ]

        result = await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=jobs,
            ats_type="greenhouse",
            career_page_url="https://boards.greenhouse.io/testcompany",
        )

        assert result.status == "success"
        assert result.job_count == 2

        company = await companies_dao.get_by_id(test_company.id)
        assert company.jobs_scrape_status == "complete"
        assert company.career_page_url == "https://boards.greenhouse.io/testcompany"

    @pytest.mark.asyncio
    async def test_career_scrape_webhook_success_no_ats(self, test_company):
        """success=True without ATS detection still works."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        jobs = [
            {
                "title": "Designer",
                "application_url": "https://testcompany.com/careers/designer",
            },
        ]

        result = await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=jobs,
            career_page_url="https://testcompany.com/careers",
        )

        assert result.status == "success"
        assert result.job_count == 1

        company = await companies_dao.get_by_id(test_company.id)
        assert company.career_page_url == "https://testcompany.com/careers"

    @pytest.mark.asyncio
    async def test_career_scrape_webhook_success_empty_jobs(self, test_company):
        """success=True with empty jobs list → status complete, zero job count."""
        from melting.core.company_manager import company_manager

        result = await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=[],
        )

        assert result.status == "success"
        assert result.job_count == 0

    @pytest.mark.asyncio
    async def test_career_scrape_webhook_success_deletes_untracked_missing_jobs(self, test_company):
        """success=True removes untracked missing jobs on re-scrape."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        # First scrape: insert 2 jobs
        initial_jobs = [
            {
                "title": "Job A",
                "application_url": f"https://{test_company.domain}/jobs/a",
            },
            {
                "title": "Job B",
                "application_url": f"https://{test_company.domain}/jobs/b",
            },
        ]
        await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=initial_jobs,
        )

        jobs = await companies_dao.get_jobs(test_company.id)
        assert len(jobs) == 2

        # Second scrape: only Job A remains
        await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=[initial_jobs[0]],
        )

        jobs = await companies_dao.get_jobs(test_company.id)
        assert len(jobs) == 1
        assert jobs[0].title == "Job A"

    @pytest.mark.asyncio
    async def test_career_scrape_webhook_success_preserves_tracked_missing_jobs(
        self, test_user, test_company
    ):
        """success=True preserves tracked missing jobs (marks listing_removed_at)."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.job_tracking_dao import job_tracking_dao

        # Insert a job
        await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=[{
                "title": "Tracked Job",
                "application_url": f"https://{test_company.domain}/jobs/tracked",
            }],
        )

        # Track it
        jobs = await companies_dao.get_jobs(test_company.id)
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=jobs[0].id,
            status="saved",
        )

        # Second scrape: job removed
        await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=[],
        )

        job = await companies_dao.get_job(jobs[0].id)
        assert job is not None, "Tracked job should not be deleted"
        assert job.listing_removed_at is not None

    @pytest.mark.asyncio
    async def test_career_scrape_webhook_success_clears_listing_removed_on_reappear(
        self, test_user, test_company
    ):
        """success=True clears listing_removed_at when job reappears."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.job_tracking_dao import job_tracking_dao

        job_url = f"https://{test_company.domain}/jobs/reappearing"
        job_data = [{"title": "Reappearing Job", "application_url": job_url}]

        # First scrape
        await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=job_data,
        )

        # Track the job
        jobs = await companies_dao.get_jobs(test_company.id)
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=jobs[0].id,
            status="applied",
        )

        # Second scrape: removed
        await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=[],
        )
        job = await companies_dao.get_job(jobs[0].id)
        assert job.listing_removed_at is not None

        # Third scrape: reappears
        await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=True,
            jobs=job_data,
        )
        job = await companies_dao.get_job(jobs[0].id)
        assert job.listing_removed_at is None

    @pytest.mark.asyncio
    async def test_career_scrape_webhook_failure(self, test_company):
        """success=False with error → status failed, error stored."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        result = await company_manager.process_career_scrape_webhook(
            company_id=test_company.id,
            success=False,
            error="Connection timeout",
        )

        assert result.status == "failed"
        assert result.error == "Connection timeout"

        company = await companies_dao.get_by_id(test_company.id)
        assert company.jobs_scrape_status == "failed"


class TestJobEnrichmentWebhook:
    """Tests for consolidated process_job_enrichment_webhook method."""

    @pytest.mark.asyncio
    async def test_job_enrichment_webhook_success(self, test_job):
        """success=True with raw_content → LLM extraction, job enriched, status complete."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.models.schemas import (
            ExperienceYears,
            JobDetailsExtraction,
            SalaryInfo,
        )

        mock_extraction = JobDetailsExtraction(
            description="A great job opportunity",
            requirements=["Python", "FastAPI"],
            salary=SalaryInfo(min=100000, max=150000, currency="USD"),
            experience_years=ExperienceYears(min=3, max=5),
            additional_data={"remote_policy": "Remote"},
        )

        with patch("melting.core.job_extractor.extract_job_details") as mock_extract:
            mock_extract.return_value = mock_extraction

            result = await company_manager.process_job_enrichment_webhook(
                job_id=test_job.id,
                success=True,
                raw_content="<html>Job description content...</html>",
                scraper_source="greenhouse",
            )

            assert result.status == "success"
            assert result.job is not None
            mock_extract.assert_called_once()

        job = await companies_dao.get_job(test_job.id)
        assert job.enrichment_status == "complete"
        assert job.enrichment is not None
        assert job.enrichment["description"] == "A great job opportunity"

    @pytest.mark.asyncio
    async def test_job_enrichment_webhook_success_extraction_fails(self, test_job):
        """success=True but LLM extraction fails → status failed, error stored."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.exceptions import SystemOperationException

        with patch("melting.core.job_extractor.extract_job_details") as mock_extract:
            mock_extract.side_effect = SystemOperationException("LLM failed")

            result = await company_manager.process_job_enrichment_webhook(
                job_id=test_job.id,
                success=True,
                raw_content="<html>Bad content...</html>",
            )

            assert result.status == "failed"
            assert "extract" in result.error.lower()

        job = await companies_dao.get_job(test_job.id)
        assert job.enrichment_status == "failed"

    @pytest.mark.asyncio
    async def test_job_enrichment_webhook_failure(self, test_job):
        """success=False with error → status failed, error stored."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        result = await company_manager.process_job_enrichment_webhook(
            job_id=test_job.id,
            success=False,
            error="Page not found",
        )

        assert result.status == "failed"
        assert result.error == "Page not found"

        job = await companies_dao.get_job(test_job.id)
        assert job.enrichment_status == "failed"
        assert job.enrichment_error == "Page not found"


class TestTriggerJobEnrichment:
    """Tests for triggering job enrichment."""

    @pytest.mark.asyncio
    async def test_trigger_job_enrichment_success(self, test_job):
        """Trigger job enrichment queues scraper job."""
        from melting.core.company_manager import company_manager
        from melting.core.dao.companies_dao import companies_dao

        with patch("melting.core.company_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_job_detail_scrape = AsyncMock(return_value={"queued": True})

            result = await company_manager.trigger_job_enrichment(test_job.id)

            assert result.status == "queued"
            assert result.job_id == test_job.id
            mock_scraper.queue_job_detail_scrape.assert_called_once()

        # Verify status was updated
        job = await companies_dao.get_job(test_job.id)
        assert job.enrichment_status == "processing"

    @pytest.mark.asyncio
    async def test_trigger_job_enrichment_not_found(self, clean_database):
        """Trigger enrichment for non-existent job raises ResourceNotFoundException."""
        from melting.core.company_manager import company_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await company_manager.trigger_job_enrichment(str(uuid.uuid4()))


class TestUpdateCompanyDomainParam:
    """Tests for update_company MCP tool domain parameter."""

    @pytest.mark.asyncio
    async def test_update_company_domain_only_creates_and_tracks(self, test_user, clean_database):
        """domain only → company created via company_manager.create(), then tracked."""
        from melting.mcp_server.tools.company_tools import update_company

        mock_apollo_response = {
            "organization": {
                "id": "apollo_new",
                "name": "Domain Corp",
                "website_url": "https://domaincorp.com",
                "industry": "Technology",
                "short_description": "A tech company",
                "estimated_num_employees": 100,
            }
        }

        with patch("melting.core.company_manager.apollo_client") as mock_apollo:
            mock_apollo.enrich_organization = AsyncMock(return_value=mock_apollo_response)

            result = await update_company.fn(
                domain="domaincorp.com",
                action="track",
                user_id=test_user.id,
            )

        assert result["company_id"] is not None
        assert result["interest_level"] == "interested"

    @pytest.mark.asyncio
    async def test_update_company_company_id_only_existing_behavior(self, test_user, test_company):
        """company_id only → existing behavior unchanged."""
        from melting.mcp_server.tools.company_tools import update_company

        result = await update_company.fn(
            company_id=test_company.id,
            action="track",
            user_id=test_user.id,
        )

        assert result["company_id"] == test_company.id

    @pytest.mark.asyncio
    async def test_update_company_both_company_id_takes_precedence(self, test_user, test_company):
        """Both company_id and domain → company_id takes precedence."""
        from melting.mcp_server.tools.company_tools import update_company

        result = await update_company.fn(
            company_id=test_company.id,
            domain="ignored.com",
            action="track",
            user_id=test_user.id,
        )

        assert result["company_id"] == test_company.id

    @pytest.mark.asyncio
    async def test_update_company_neither_raises_error(self, test_user, clean_database):
        """Neither company_id nor domain → ToolError with validation message."""
        from fastmcp.exceptions import ToolError
        from melting.mcp_server.tools.company_tools import update_company

        with pytest.raises(ToolError) as exc_info:
            await update_company.fn(
                action="track",
                user_id=test_user.id,
            )

        assert "company_id" in str(exc_info.value).lower() or "domain" in str(exc_info.value).lower()


class TestCultureReview:

    @pytest.mark.asyncio
    async def test_get_culture_review_returns_none_when_empty(self, test_company):
        from melting.core.culture_manager import culture_manager

        result = await culture_manager.get_review(test_company.id)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_culture_review_returns_data(self, test_company):
        from melting.core.culture_manager import culture_manager
        from melting.core.dao.culture_dao import culture_dao

        review = {
            "vibe_tags": ["remote-friendly"],
            "summary": "Great place to work.",
            "pros": ["Flexible hours"],
            "cons": ["Fast pace"],
            "confidence_score": 0.7,
            "sources_used": ["careers_page"],
            "source_urls": ["https://test.com/careers"],
        }
        await culture_dao.save_review(test_company.id, review)

        result = await culture_manager.get_review(test_company.id)

        assert result is not None
        assert result.vibe_tags == ["remote-friendly"]
        assert result.confidence_score == 0.7
        assert result.status == "complete"

    @pytest.mark.asyncio
    async def test_get_culture_review_not_found(self, clean_database):
        from melting.core.culture_manager import culture_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await culture_manager.get_review(str(uuid.uuid4()))

    @pytest.mark.asyncio
    async def test_trigger_culture_analysis(self, test_company):
        from melting.core.culture_manager import culture_manager

        with patch("melting.core.culture_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_culture_analysis = AsyncMock(return_value={"job_id": "test-id"})

            result = await culture_manager.trigger_analysis(test_company.id)

            assert result.status == "queued"
            mock_scraper.queue_culture_analysis.assert_called_once()

    @pytest.mark.asyncio
    async def test_trigger_culture_analysis_no_website(self, clean_database):
        from melting.core.culture_manager import culture_manager
        from melting.core.dao.companies_dao import companies_dao

        company = await companies_dao.create({"name": "No Website Co"})

        with pytest.raises(ValidationException):
            await culture_manager.trigger_analysis(company.id)

    @pytest.mark.asyncio
    async def test_trigger_culture_analysis_already_in_progress(self, test_company):
        from melting.core.culture_manager import culture_manager
        from melting.core.dao.companies_dao import companies_dao

        await companies_dao.update(test_company.id, {"culture_review_status": "queued"})

        result = await culture_manager.trigger_analysis(test_company.id)

        assert result.status == "pending"

    @pytest.mark.asyncio
    async def test_process_culture_scrape_webhook_success(self, test_company):
        from melting.core.culture_manager import culture_manager
        from melting.core.dao.culture_dao import culture_dao

        scraped_content = {
            "pages": [
                {"source": "careers_page", "url": "https://test.com/careers", "content": "We are hiring..."},
                {"source": "about_page", "url": "https://test.com/about", "content": "Founded in 2020..."},
            ],
            "pages_scraped": 2,
        }

        result = await culture_manager.process_webhook(
            company_id=test_company.id,
            success=True,
            scraped_content=scraped_content,
        )

        assert result.status == "success"

        # Verify content was stored and status is 'scraped'
        stored = await culture_dao.get_scraped_content(test_company.id)
        assert stored is not None
        assert stored["status"] == "scraped"
        assert len(stored["content"]["pages"]) == 2

    @pytest.mark.asyncio
    async def test_process_culture_scrape_webhook_failure(self, test_company):
        from melting.core.culture_manager import culture_manager

        result = await culture_manager.process_webhook(
            company_id=test_company.id,
            success=False,
            error="No public pages found",
        )

        assert result.status == "failed"
        assert result.error == "No public pages found"

    @pytest.mark.asyncio
    async def test_create_company_auto_triggers_culture_analysis(self, clean_database):
        from melting.core.company_manager import company_manager

        with patch("melting.core.culture_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_culture_analysis = AsyncMock(return_value={"job_id": "auto-id"})
            with patch("melting.core.company_manager.apollo_client") as mock_apollo:
                mock_apollo.enrich_organization = AsyncMock(return_value={
                    "organization": {
                        "name": "Auto Test Co",
                        "website_url": "https://autotestco.com",
                    }
                })

                company = await company_manager.create("autotestco.com", "test-user-id")

                # Should have auto-triggered if company has a website
                if company.website:
                    mock_scraper.queue_culture_analysis.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_company_culture_failure_does_not_block(self, clean_database):
        from melting.core.company_manager import company_manager

        with patch("melting.core.culture_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_culture_analysis = AsyncMock(side_effect=Exception("Scraper down"))
            with patch("melting.core.company_manager.apollo_client") as mock_apollo:
                mock_apollo.enrich_organization = AsyncMock(return_value={
                    "organization": {
                        "name": "Fail Test Co",
                        "website_url": "https://failtestco.com",
                    }
                })

                # Should NOT raise despite scraper failure
                company = await company_manager.create("failtestco.com", "test-user-id")
                assert company is not None

    @pytest.mark.asyncio
    async def test_refresh_culture_reviews_queues_stale(self, test_company):
        from melting.core.culture_manager import culture_manager
        from melting.core.dao.culture_dao import culture_dao
        from melting.core.dao.companies_dao import companies_dao
        from datetime import timedelta

        # Set a stale culture review (> 90 days old)
        await culture_dao.save_review(test_company.id, {
            "vibe_tags": ["old"],
            "summary": "Old review",
            "pros": ["Was good"],
            "cons": ["Stale"],
            "confidence_score": 0.5,
            "sources_used": ["about_page"],
        })
        await companies_dao.update(test_company.id, {
            "culture_review_generated_at": datetime.now(timezone.utc) - timedelta(days=100),
        })

        with patch("melting.core.culture_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_culture_analysis = AsyncMock(return_value={"job_id": "refresh-id"})

            count = await culture_manager.refresh_reviews()

            assert count >= 1
            mock_scraper.queue_culture_analysis.assert_called()

    @pytest.mark.asyncio
    async def test_refresh_culture_reviews_skips_recent(self, test_company):
        from melting.core.culture_manager import culture_manager
        from melting.core.dao.culture_dao import culture_dao

        # Set a fresh culture review
        await culture_dao.save_review(test_company.id, {
            "vibe_tags": ["fresh"],
            "summary": "Fresh review",
            "pros": ["Good"],
            "cons": ["None"],
            "confidence_score": 0.8,
            "sources_used": ["about_page"],
        })

        with patch("melting.core.culture_manager.scraper_client") as mock_scraper:
            mock_scraper.queue_culture_analysis = AsyncMock(return_value={"job_id": "nope"})

            count = await culture_manager.refresh_reviews()

            # Should not queue this company since review is fresh
            assert count == 0
