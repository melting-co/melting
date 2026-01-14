"""
Tests for AdminDAO - V2 Schema

Tests application management and admin queries.
V2 Design: Platform stats computed from existing tables.
"""
import pytest

from melting_v2.core.dao.admin_dao import admin_dao


class TestApplicationOperations:
    """Tests for onboarding application CRUD."""

    @pytest.mark.asyncio
    async def test_create_application(self, clean_database):
        """Create new application in waitlist."""
        app = await admin_dao.create_application(
            email="applicant@example.com",
            name="John Doe",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="employed",
            linkedin_url="https://linkedin.com/in/johndoe",
            referral_source="twitter",
            additional_info="Looking for SWE roles",
            ip_address="192.168.1.1",
        )

        assert app is not None
        assert app.email == "applicant@example.com"
        assert app.name == "John Doe"
        assert app.status == "pending"
        assert app.job_search_stage == "actively_interviewing"

    @pytest.mark.asyncio
    async def test_get_application(self, clean_database):
        """Fetch application by UUID."""
        created = await admin_dao.create_application(
            email="test@example.com",
            name="Test User",
            job_search_stage="just_exploring",
            urgency="within_3_months",
            current_status="unemployed",
        )

        app = await admin_dao.get_application(created.id)

        assert app is not None
        assert app.id == created.id
        assert app.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_get_application_not_found(self, clean_database):
        """Non-existent application returns None."""
        app = await admin_dao.get_application("00000000-0000-0000-0000-000000000000")
        assert app is None

    @pytest.mark.asyncio
    async def test_get_application_by_email(self, clean_database):
        """Fetch application by email (case-insensitive)."""
        await admin_dao.create_application(
            email="Test@Example.COM",
            name="Test User",
            job_search_stage="just_exploring",
            urgency="just_exploring",
            current_status="employed",
        )

        app = await admin_dao.get_application_by_email("test@example.com")

        assert app is not None
        assert app.name == "Test User"

    @pytest.mark.asyncio
    async def test_get_applications(self, clean_database):
        """Fetch applications with optional status filter."""
        await admin_dao.create_application(
            email="pending1@test.com",
            name="Pending One",
            job_search_stage="just_exploring",
            urgency="just_exploring",
            current_status="employed",
        )
        await admin_dao.create_application(
            email="pending2@test.com",
            name="Pending Two",
            job_search_stage="just_exploring",
            urgency="within_3_months",
            current_status="employed",
        )

        # Get all
        all_apps = await admin_dao.get_applications()
        assert len(all_apps) == 2

        # Filter by status
        pending_apps = await admin_dao.get_applications(status="pending")
        assert len(pending_apps) == 2

    @pytest.mark.asyncio
    async def test_get_applications_count(self, clean_database):
        """Count applications with optional status filter."""
        await admin_dao.create_application(
            email="app1@test.com",
            name="App One",
            job_search_stage="just_exploring",
            urgency="just_exploring",
            current_status="employed",
        )
        await admin_dao.create_application(
            email="app2@test.com",
            name="App Two",
            job_search_stage="just_exploring",
            urgency="just_exploring",
            current_status="employed",
        )

        count = await admin_dao.get_applications_count()
        assert count == 2

        pending_count = await admin_dao.get_applications_count(status="pending")
        assert pending_count == 2

    @pytest.mark.asyncio
    async def test_update_application(self, test_user):
        """Update application status and admin notes."""
        app = await admin_dao.create_application(
            email="update@test.com",
            name="Update Test",
            job_search_stage="just_exploring",
            urgency="just_exploring",
            current_status="employed",
        )

        updated = await admin_dao.update_application(
            application_id=app.id,
            status="approved",
            admin_notes="Great candidate",
            reviewed_by=test_user.id,
        )

        assert updated.status == "approved"
        assert updated.admin_notes == "Great candidate"
        assert updated.reviewed_at is not None

    @pytest.mark.asyncio
    async def test_exists_by_email(self, clean_database):
        """Check if application exists by email."""
        # Before creation
        exists = await admin_dao.exists_by_email("new@test.com")
        assert exists is False

        # After creation
        await admin_dao.create_application(
            email="NEW@TEST.COM",
            name="New User",
            job_search_stage="just_exploring",
            urgency="just_exploring",
            current_status="employed",
        )

        exists = await admin_dao.exists_by_email("new@test.com")
        assert exists is True


class TestPlatformStats:
    """Tests for admin platform statistics."""

    @pytest.mark.asyncio
    async def test_get_platform_stats(self, test_user, test_company):
        """Get aggregated platform-wide statistics."""
        stats = await admin_dao.get_platform_stats()

        assert "total_users" in stats
        assert "total_companies" in stats
        assert "total_active_jobs" in stats
        assert "total_contacts" in stats
        assert stats["total_users"] >= 1  # At least test_user
        assert stats["total_companies"] >= 1  # At least test_company

    @pytest.mark.asyncio
    async def test_get_platform_stats_counts_correctly(self, test_user, test_company):
        """Verify stats counts are accurate."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Add more data
        await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Test Job",
            "application_url": "https://jobs.test.com/1",
        })
        await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Test",
            "email": "test@testcompany.com",
            "source": "apollo",
        })

        stats = await admin_dao.get_platform_stats()

        assert stats["total_active_jobs"] >= 1
        assert stats["total_contacts"] >= 1


class TestProblematicScrapes:
    """Tests for admin scrape failure queries."""

    @pytest.mark.asyncio
    async def test_get_problematic_scrapes(self, test_company):
        """Fetch companies with failed job scrapes."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Set scrape status to failed
        await companies_dao.set_jobs_scrape_status(
            test_company.id,
            "failed",
            error="Connection timeout",
        )

        failures = await admin_dao.get_problematic_scrapes()

        assert len(failures) == 1
        assert failures[0]["jobs_scrape_error"] == "Connection timeout"

    @pytest.mark.asyncio
    async def test_get_news_discovery_failures(self, test_company):
        """Fetch companies with failed news discovery."""
        from melting_v2.core.dao.companies_dao import companies_dao

        await companies_dao.update(test_company.id, {
            "news_status": "failed",
            "news_error": "No blog found",
        })

        failures = await admin_dao.get_news_discovery_failures()

        assert len(failures) == 1
        assert failures[0]["news_error"] == "No blog found"

    @pytest.mark.asyncio
    async def test_get_contact_search_failures(self, test_company):
        """Fetch companies with failed contact searches."""
        from melting_v2.core.dao.companies_dao import companies_dao

        await companies_dao.set_contact_search_status(
            test_company.id,
            "failed",
            error="Apollo rate limit exceeded",
        )

        failures = await admin_dao.get_contact_search_failures()

        assert len(failures) == 1
        assert failures[0]["contact_search_error"] == "Apollo rate limit exceeded"


class TestSourcingStats:
    """Tests for sourcing pipeline statistics."""

    @pytest.mark.asyncio
    async def test_get_sourcing_stats(self, test_user, test_company):
        """Get aggregated sourcing metrics over a period."""
        stats = await admin_dao.get_sourcing_stats(days=30)

        assert "companies_discovered" in stats
        assert "companies_enriched" in stats
        assert "jobs_discovered" in stats
        assert "contacts_discovered" in stats
        assert "scrape_failures" in stats
        assert "contact_search_failures" in stats

    @pytest.mark.asyncio
    async def test_get_sourcing_stats_counts_recent(self, clean_database):
        """Verify sourcing stats only count recent data."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Create fresh company (should be counted)
        await companies_dao.create({
            "name": "Recent Company",
            "domain": "recent.com",
        })

        stats = await admin_dao.get_sourcing_stats(days=7)

        assert stats["companies_discovered"] >= 1
