"""
Tests for CompaniesDAO - V2 Schema

Tests company, job, and contact entity CRUD operations.
V2 Design: No user tracking methods (those are in separate tracking DAOs).
"""
import pytest
from datetime import datetime, timezone

from melting.core.dao.companies_dao import companies_dao
from melting.core.models.companies import Company
from melting.core.models.contacts import Contact
from melting.core.models.jobs import Job


class TestCompanyOperations:
    """Tests for company CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_company(self, clean_database):
        """Test creating a new company."""
        company = await companies_dao.create({
            "name": "Test Company",
            "domain": "testco.com",
            "website": "https://testco.com",
            "industry": "Technology",
            "company_size": "51-200",
            "location": "San Francisco, CA",
        })

        assert company is not None
        assert company.name == "Test Company"
        assert company.domain == "testco.com"
        assert company.industry == "Technology"
        assert company.id is not None

    @pytest.mark.asyncio
    async def test_get_by_id(self, test_company):
        """Test fetching company by ID."""
        company = await companies_dao.get_by_id(test_company.id)

        assert company is not None
        assert company.id == test_company.id
        assert company.name == test_company.name

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, clean_database):
        """Test fetching non-existent company returns None."""
        company = await companies_dao.get_by_id("00000000-0000-0000-0000-000000000000")
        assert company is None

    @pytest.mark.asyncio
    async def test_get_by_domain(self, test_company):
        """Test fetching company by domain (case-insensitive)."""
        company = await companies_dao.get_by_domain(test_company.domain.upper())

        assert company is not None
        assert company.id == test_company.id

    @pytest.mark.asyncio
    async def test_get_by_name(self, test_company):
        """Test fetching company by name (case-insensitive)."""
        company = await companies_dao.get_by_name(test_company.name.upper())

        assert company is not None
        assert company.id == test_company.id

    @pytest.mark.asyncio
    async def test_update_company(self, test_company):
        """Test updating company fields."""
        updated = await companies_dao.update(test_company.id, {
            "description": "A great company",
            "industry": "SaaS",
        })

        assert updated is not None
        assert updated.description == "A great company"
        assert updated.industry == "SaaS"

    @pytest.mark.asyncio
    async def test_update_company_enrichment_jsonb(self, test_company):
        """Test updating company enrichment JSONB field."""
        enrichment_data = {
            "revenue": 10000000,
            "funding_stage": "Series B",
            "technologies": ["Python", "React", "PostgreSQL"],
        }

        updated = await companies_dao.update(test_company.id, {
            "enrichment": enrichment_data,
            "apollo_id": "apollo_123",
            "enriched_at": datetime.now(timezone.utc),
        })

        assert updated is not None
        assert updated.enrichment["revenue"] == 10000000
        assert updated.enrichment["funding_stage"] == "Series B"
        assert "Python" in updated.enrichment["technologies"]

    @pytest.mark.asyncio
    async def test_search_companies(self, clean_database):
        """Test searching companies by name."""
        # Create multiple companies
        await companies_dao.create({"name": "Acme Corp", "domain": "acme.com"})
        await companies_dao.create({"name": "Acme Labs", "domain": "acmelabs.com"})
        await companies_dao.create({"name": "Other Company", "domain": "other.com"})

        results = await companies_dao.search("Acme", limit=10)

        assert len(results) == 2
        assert all("Acme" in c.name for c in results)


class TestJobOperations:
    """Tests for job CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_job(self, test_company):
        """Test creating a new job."""
        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Backend Engineer",
            "location": "Remote",
            "department": "Engineering",
            "seniority": "senior",
            "remote_policy": "remote",
            "salary_min": 150000,
            "salary_max": 200000,
            "application_url": "https://jobs.test.com/backend",
            "source": "greenhouse",
        })

        assert job is not None
        assert job.title == "Backend Engineer"
        assert job.salary_min == 150000
        assert job.is_active is True

    @pytest.mark.asyncio
    async def test_get_job(self, test_job):
        """Test fetching job by ID."""
        job = await companies_dao.get_job(test_job.id)

        assert job is not None
        assert job.id == test_job.id
        assert job.title == test_job.title

    @pytest.mark.asyncio
    async def test_get_jobs(self, test_company):
        """Test fetching jobs for a company."""
        # Create multiple jobs
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Frontend Engineer",
            "application_url": "https://jobs.test.com/frontend",
        })
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Backend Engineer",
            "application_url": "https://jobs.test.com/backend",
        })

        jobs = await companies_dao.get_jobs(test_company.id)

        assert len(jobs) == 2

    @pytest.mark.asyncio
    async def test_get_jobs_with_department_filter(self, test_company):
        """Test filtering jobs by department."""
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Sales Rep",
            "department": "Sales",
            "application_url": "https://jobs.test.com/sales",
        })
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Engineer",
            "department": "Engineering",
            "application_url": "https://jobs.test.com/eng",
        })

        eng_jobs = await companies_dao.get_jobs(test_company.id, department="Engineering")
        assert len(eng_jobs) == 1
        assert eng_jobs[0].department == "Engineering"

    @pytest.mark.asyncio
    async def test_get_job_by_url(self, test_company):
        """Test fetching job by application URL (unique constraint)."""
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Engineer",
            "application_url": "https://jobs.test.com/unique",
        })

        job = await companies_dao.get_job_by_url(
            test_company.id,
            "https://jobs.test.com/unique"
        )

        assert job is not None
        assert job.title == "Engineer"

    @pytest.mark.asyncio
    async def test_update_job(self, test_job):
        """Test updating job fields."""
        updated = await companies_dao.update_job(test_job.id, {
            "salary_min": 160000,
            "salary_max": 220000,
        })

        assert updated is not None
        assert updated.salary_min == 160000
        assert updated.salary_max == 220000

    @pytest.mark.asyncio
    async def test_update_job_enrichment_jsonb(self, test_job):
        """Test updating job enrichment JSONB field."""
        enrichment_data = {
            "description": "Build amazing features",
            "requirements": ["Python", "FastAPI", "PostgreSQL"],
            "benefits": ["Health insurance", "401k"],
        }

        updated = await companies_dao.update_job(test_job.id, {
            "enrichment": enrichment_data,
            "enrichment_status": "complete",
            "enriched_at": datetime.now(timezone.utc),
        })

        assert updated is not None
        assert updated.enrichment["description"] == "Build amazing features"
        assert "Python" in updated.enrichment["requirements"]

    @pytest.mark.asyncio
    async def test_bulk_upsert_jobs(self, test_company):
        """Test bulk upserting jobs from scraper."""
        jobs_data = [
            {
                "company_id": test_company.id,
                "title": "Job 1",
                "application_url": "https://jobs.test.com/1",
                "source": "greenhouse",
            },
            {
                "company_id": test_company.id,
                "title": "Job 2",
                "application_url": "https://jobs.test.com/2",
                "source": "greenhouse",
            },
        ]

        count = await companies_dao.bulk_upsert_jobs(jobs_data)
        assert count == 2

        # Verify jobs exist
        jobs = await companies_dao.get_jobs(test_company.id)
        assert len(jobs) == 2

    @pytest.mark.asyncio
    async def test_process_removed_listings_deletes_untracked(self, test_company):
        """Test that untracked jobs are deleted when removed from career page."""
        # Create jobs (not tracked by any user)
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 1",
            "application_url": "https://jobs.test.com/1",
        })
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 2",
            "application_url": "https://jobs.test.com/2",
        })

        # Process removed listings - only job 1 still on career page
        result = await companies_dao.process_removed_listings(
            test_company.id,
            ["https://jobs.test.com/1"]  # Only keep job 1
        )

        # Job 2 should be deleted (not tracked by any user)
        assert result["deleted"] == 1
        assert result["marked_removed"] == 0

        # Verify only job 1 remains
        jobs = await companies_dao.get_jobs(test_company.id)
        assert len(jobs) == 1
        assert jobs[0].application_url == "https://jobs.test.com/1"

    @pytest.mark.asyncio
    async def test_search_jobs_by_title(self, test_company):
        """Test searching jobs by title keywords."""
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Senior Software Engineer",
            "application_url": "https://jobs.test.com/sse",
        })
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Product Manager",
            "application_url": "https://jobs.test.com/pm",
        })
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Staff Engineer",
            "application_url": "https://jobs.test.com/staff",
        })

        results = await companies_dao.search_jobs_by_title(
            test_company.id,
            keywords=["Engineer", "Software"]
        )

        assert len(results) == 2
        assert all("Engineer" in j.title for j in results)


class TestContactOperations:
    """Tests for contact CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_contact(self, test_company):
        """Test creating a new contact."""
        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "last_name": "Jones",
            "email": "bob@testcompany.com",
            "title": "CTO",
            "department": "engineering",
            "seniority": "c_suite",
            "source": "apollo",
        })

        assert contact is not None
        assert contact.first_name == "Bob"
        assert contact.email == "bob@testcompany.com"
        assert contact.seniority == "c_suite"

    @pytest.mark.asyncio
    async def test_get_contact(self, test_contact):
        """Test fetching contact by ID."""
        contact = await companies_dao.get_contact(test_contact.id)

        assert contact is not None
        assert contact.id == test_contact.id
        assert contact.first_name == test_contact.first_name

    @pytest.mark.asyncio
    async def test_get_contacts(self, test_company):
        """Test fetching contacts for a company."""
        # Create multiple contacts
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "source": "apollo",
        })
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "email": "bob@test.com",
            "source": "apollo",
        })

        contacts = await companies_dao.get_contacts(test_company.id)

        assert len(contacts) == 2

    @pytest.mark.asyncio
    async def test_get_contacts_with_title_filter(self, test_company):
        """Test filtering contacts by title."""
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "title": "Engineering Manager",
            "source": "apollo",
        })
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "email": "bob@test.com",
            "title": "Sales Director",
            "source": "apollo",
        })

        eng_contacts = await companies_dao.get_contacts(
            test_company.id,
            title_filter="Engineering"
        )

        assert len(eng_contacts) == 1
        assert "Engineering" in eng_contacts[0].title

    @pytest.mark.asyncio
    async def test_get_contact_by_email(self, test_company):
        """Test fetching contact by email (unique per company)."""
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@unique.com",
            "source": "apollo",
        })

        contact = await companies_dao.get_contact_by_email(
            test_company.id,
            "ALICE@UNIQUE.COM"  # Case-insensitive
        )

        assert contact is not None
        assert contact.first_name == "Alice"

    @pytest.mark.asyncio
    async def test_update_contact(self, test_contact):
        """Test updating contact fields."""
        updated = await companies_dao.update_contact(test_contact.id, {
            "title": "VP of Engineering",
            "seniority": "vp",
        })

        assert updated is not None
        assert updated.title == "VP of Engineering"
        assert updated.seniority == "vp"

    @pytest.mark.asyncio
    async def test_update_contact_enrichment_jsonb(self, test_contact):
        """Test updating contact enrichment JSONB field."""
        enrichment_data = {
            "phone": "+1-555-123-4567",
            "linkedin_url": "https://linkedin.com/in/alice",
            "previous_companies": ["Google", "Meta"],
        }

        updated = await companies_dao.update_contact(test_contact.id, {
            "enrichment": enrichment_data,
            "apollo_id": "apollo_contact_123",
            "enriched_at": datetime.now(timezone.utc),
        })

        assert updated is not None
        assert updated.enrichment["phone"] == "+1-555-123-4567"

    @pytest.mark.asyncio
    async def test_bulk_upsert_contacts(self, test_company):
        """Test bulk upserting contacts from Apollo."""
        contacts_data = [
            {
                "company_id": test_company.id,
                "apollo_id": "apollo_alice_123",
                "first_name": "Alice",
                "email": "alice@test.com",
                "title": "Engineer",
                "source": "apollo",
            },
            {
                "company_id": test_company.id,
                "apollo_id": "apollo_bob_456",
                "first_name": "Bob",
                "email": "bob@test.com",
                "title": "Manager",
                "source": "apollo",
            },
            {
                "company_id": test_company.id,
                # No apollo_id - should be skipped
                "first_name": "NoApolloId",
                "email": "noapollo@test.com",
                "title": "Unknown",
                "source": "apollo",
            },
        ]

        count = await companies_dao.bulk_upsert_contacts(contacts_data)
        assert count == 2  # One skipped (no apollo_id)

        # Verify contacts exist
        contacts = await companies_dao.get_contacts(test_company.id)
        assert len(contacts) == 2

    @pytest.mark.asyncio
    async def test_search_contacts_by_title(self, test_company):
        """Test searching contacts by title keywords."""
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Alice",
            "email": "alice@test.com",
            "title": "Senior Software Engineer",
            "source": "apollo",
        })
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Bob",
            "email": "bob@test.com",
            "title": "Product Manager",
            "source": "apollo",
        })
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Carol",
            "email": "carol@test.com",
            "title": "Staff Engineer",
            "source": "apollo",
        })

        results = await companies_dao.search_contacts_by_title(
            test_company.id,
            keywords=["Engineer"]
        )

        assert len(results) == 2
        assert all("Engineer" in c.title for c in results)


class TestCompanyStatusMethods:
    """Tests for company status update methods."""

    @pytest.mark.asyncio
    async def test_set_jobs_scrape_status_processing(self, test_company):
        """Test setting jobs scrape status to processing."""
        await companies_dao.set_jobs_scrape_status(test_company.id, "processing")

        company = await companies_dao.get_by_id(test_company.id)
        assert company.jobs_scrape_status == "processing"

    @pytest.mark.asyncio
    async def test_set_jobs_scrape_status_complete(self, test_company):
        """Test setting jobs scrape status to complete updates timestamp."""
        await companies_dao.set_jobs_scrape_status(test_company.id, "complete")

        company = await companies_dao.get_by_id(test_company.id)
        assert company.jobs_scrape_status == "complete"
        assert company.last_jobs_scrape_at is not None

    @pytest.mark.asyncio
    async def test_set_jobs_scrape_status_failed(self, test_company):
        """Test setting jobs scrape status to failed with error."""
        await companies_dao.set_jobs_scrape_status(
            test_company.id,
            "failed",
            error="Connection timeout"
        )

        company = await companies_dao.get_by_id(test_company.id)
        assert company.jobs_scrape_status == "failed"
        assert company.jobs_scrape_error == "Connection timeout"

    @pytest.mark.asyncio
    async def test_set_contact_search_status(self, test_company):
        """Test setting contact search status."""
        await companies_dao.set_contact_search_status(test_company.id, "complete")

        company = await companies_dao.get_by_id(test_company.id)
        assert company.contact_search_status == "complete"
        assert company.last_contact_search_at is not None

    @pytest.mark.asyncio
    async def test_set_research_status_atomicity(self, test_company):
        """Test research status is set atomically (prevents race conditions)."""
        # Set to processing
        result = await companies_dao.set_research_status(test_company.id, "processing")
        assert result is True

        # Try to set again - should fail because already processing
        result = await companies_dao.set_research_status(test_company.id, "processing")
        assert result is False


class TestResearchReports:
    """Tests for research report operations."""

    @pytest.mark.asyncio
    async def test_save_research_report(self, test_company):
        """Test saving a research report."""
        report = {
            "executive_summary": "Test company is a tech startup",
            "key_facts": {
                "founded": 2020,
                "employees": 150,
            },
            "leadership": ["Alice CEO", "Bob CTO"],
        }

        result = await companies_dao.save_research_report(test_company.id, report)

        assert result is not None
        assert result.research_status == "complete"
        assert result.research_generated_at is not None

    @pytest.mark.asyncio
    async def test_get_research_report(self, test_company):
        """Test fetching a research report."""
        report = {"summary": "Test report"}
        await companies_dao.save_research_report(test_company.id, report)

        result = await companies_dao.get_research_report(test_company.id)

        assert result is not None
        assert result["report"]["summary"] == "Test report"
        assert result["status"] == "complete"
