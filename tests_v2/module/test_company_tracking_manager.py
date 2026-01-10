"""
Tests for CompanyTrackingManager - V2

Tests user-company tracking operations at the manager layer.
V2 Design: Manager adds validation, logging, and aggregation on top of DAO.
"""
import pytest

from melting_v2.core.company_tracking_manager import company_tracking_manager
from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException


class TestCompanyTracking:
    """Tests for basic tracking operations."""

    @pytest.mark.asyncio
    async def test_track_company(self, test_user, test_company):
        """Test adding company to user's tracking."""
        result = await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
            notes="Found through job search",
        )

        assert result["user_id"] == test_user.id
        assert result["company_id"] == test_company.id
        assert result["interest_level"] == "interested"
        assert result["notes"] == "Found through job search"
        assert result["tracked_at"] is not None

    @pytest.mark.asyncio
    async def test_track_company_default_interest_level(self, test_user, test_company):
        """Test tracking company defaults to 'interested' level."""
        result = await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert result["interest_level"] == "interested"

    @pytest.mark.asyncio
    async def test_track_company_priority(self, test_user, test_company):
        """Test tracking company with priority level."""
        result = await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
        )

        assert result["interest_level"] == "priority"

    @pytest.mark.asyncio
    async def test_track_company_invalid_interest_level(self, test_user, test_company):
        """Test tracking with invalid interest level raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await company_tracking_manager.track_company(
                user_id=test_user.id,
                company_id=test_company.id,
                interest_level="invalid_level",
            )

        assert "Invalid interest level" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_track_company_not_found(self, test_user):
        """Test tracking non-existent company raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException) as exc_info:
            await company_tracking_manager.track_company(
                user_id=test_user.id,
                company_id="00000000-0000-0000-0000-000000000000",
            )

        assert "Company not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_track_company_idempotent(self, test_user, test_company):
        """Test tracking same company twice updates via upsert."""
        # First track
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        # Track again with different interest level
        result = await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
            notes="Updated to priority",
        )

        assert result["interest_level"] == "priority"
        assert result["notes"] == "Updated to priority"

    @pytest.mark.asyncio
    async def test_untrack_company(self, test_user, test_company):
        """Test removing company from user's tracking."""
        # Track first
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        # Untrack
        result = await company_tracking_manager.untrack_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert result is True

        # Verify untracked
        tracking = await company_tracking_manager.get_tracked_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )
        assert tracking is None

    @pytest.mark.asyncio
    async def test_untrack_company_not_found(self, test_user):
        """Test untracking non-tracked company returns False."""
        result = await company_tracking_manager.untrack_company(
            user_id=test_user.id,
            company_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is False


class TestInterestLevelUpdates:
    """Tests for interest level updates."""

    @pytest.mark.asyncio
    async def test_update_interest_level(self, test_user, test_company):
        """Test updating interest level."""
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        result = await company_tracking_manager.update_interest_level(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
        )

        assert result["interest_level"] == "priority"

    @pytest.mark.asyncio
    async def test_update_interest_level_to_paused(self, test_user, test_company):
        """Test pausing tracking on a company."""
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        result = await company_tracking_manager.update_interest_level(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="paused",
        )

        assert result["interest_level"] == "paused"

    @pytest.mark.asyncio
    async def test_update_interest_level_to_not_interested(self, test_user, test_company):
        """Test marking company as not interested."""
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        result = await company_tracking_manager.update_interest_level(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="not_interested",
        )

        assert result["interest_level"] == "not_interested"

    @pytest.mark.asyncio
    async def test_update_interest_level_invalid(self, test_user, test_company):
        """Test updating with invalid interest level raises ValidationException."""
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        with pytest.raises(ValidationException) as exc_info:
            await company_tracking_manager.update_interest_level(
                user_id=test_user.id,
                company_id=test_company.id,
                interest_level="invalid",
            )

        assert "Invalid interest level" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_update_interest_level_not_tracked(self, test_user, test_company):
        """Test updating interest level on non-tracked company raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await company_tracking_manager.update_interest_level(
                user_id=test_user.id,
                company_id=test_company.id,
                interest_level="priority",
            )

        assert "Company not tracked" in str(exc_info.value)


class TestNotesUpdates:
    """Tests for notes updates."""

    @pytest.mark.asyncio
    async def test_update_notes(self, test_user, test_company):
        """Test updating notes."""
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        result = await company_tracking_manager.update_notes(
            user_id=test_user.id,
            company_id=test_company.id,
            notes="Updated notes content",
        )

        assert result["notes"] == "Updated notes content"

    @pytest.mark.asyncio
    async def test_update_notes_not_tracked(self, test_user, test_company):
        """Test updating notes on non-tracked company raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await company_tracking_manager.update_notes(
                user_id=test_user.id,
                company_id=test_company.id,
                notes="Some notes",
            )

        assert "Company not tracked" in str(exc_info.value)


class TestCompanyQueries:
    """Tests for company tracking queries."""

    @pytest.mark.asyncio
    async def test_get_tracked_company(self, test_user, test_company):
        """Test getting single tracking record."""
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        result = await company_tracking_manager.get_tracked_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert result is not None
        assert result["interest_level"] == "interested"

    @pytest.mark.asyncio
    async def test_get_tracked_company_not_found(self, test_user):
        """Test getting non-existent tracking returns None."""
        result = await company_tracking_manager.get_tracked_company(
            user_id=test_user.id,
            company_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_get_tracked_companies(self, test_user, clean_database):
        """Test getting all tracked companies with details."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Create multiple companies
        company1 = await companies_dao.create({
            "name": "Company A",
            "domain": "companya.com",
            "industry": "Tech",
        })
        company2 = await companies_dao.create({
            "name": "Company B",
            "domain": "companyb.com",
            "industry": "Finance",
        })

        # Track them
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=company1.id,
            interest_level="interested",
        )
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=company2.id,
            interest_level="priority",
        )

        # Get all tracked
        companies = await company_tracking_manager.get_tracked_companies(
            user_id=test_user.id,
        )

        assert len(companies) == 2
        names = [c["name"] for c in companies]
        assert "Company A" in names
        assert "Company B" in names

    @pytest.mark.asyncio
    async def test_get_tracked_companies_with_filter(self, test_user, clean_database):
        """Test filtering tracked companies by interest level."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Create companies
        company1 = await companies_dao.create({"name": "Company A", "domain": "a.com"})
        company2 = await companies_dao.create({"name": "Company B", "domain": "b.com"})
        company3 = await companies_dao.create({"name": "Company C", "domain": "c.com"})

        # Track with different interest levels
        await company_tracking_manager.track_company(
            user_id=test_user.id, company_id=company1.id, interest_level="interested"
        )
        await company_tracking_manager.track_company(
            user_id=test_user.id, company_id=company2.id, interest_level="priority"
        )
        await company_tracking_manager.track_company(
            user_id=test_user.id, company_id=company3.id, interest_level="priority"
        )

        # Filter by priority
        priority_companies = await company_tracking_manager.get_tracked_companies(
            user_id=test_user.id,
            interest_level="priority",
        )

        assert len(priority_companies) == 2
        assert all(c["interest_level"] == "priority" for c in priority_companies)

    @pytest.mark.asyncio
    async def test_get_tracked_companies_invalid_filter(self, test_user):
        """Test filtering with invalid interest level raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await company_tracking_manager.get_tracked_companies(
                user_id=test_user.id,
                interest_level="invalid",
            )

        assert "Invalid interest level" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_tracking_counts(self, test_user, clean_database):
        """Test getting count by interest level."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Create companies
        company1 = await companies_dao.create({"name": "A", "domain": "a.com"})
        company2 = await companies_dao.create({"name": "B", "domain": "b.com"})
        company3 = await companies_dao.create({"name": "C", "domain": "c.com"})

        # Track with different levels
        await company_tracking_manager.track_company(
            user_id=test_user.id, company_id=company1.id, interest_level="interested"
        )
        await company_tracking_manager.track_company(
            user_id=test_user.id, company_id=company2.id, interest_level="priority"
        )
        await company_tracking_manager.track_company(
            user_id=test_user.id, company_id=company3.id, interest_level="priority"
        )

        counts = await company_tracking_manager.get_tracking_counts(
            user_id=test_user.id,
        )

        assert counts["interested"] == 1
        assert counts["priority"] == 2


class TestPursuitStatus:
    """Tests for pursuit status aggregation."""

    @pytest.mark.asyncio
    async def test_get_pursuit_status_no_jobs_or_contacts(self, test_user, test_company):
        """Test pursuit status with no jobs or contacts."""
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
            notes="Initial tracking",
        )

        status = await company_tracking_manager.get_pursuit_status(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert status["company_id"] == test_company.id
        assert status["interest_level"] == "interested"
        assert status["notes"] == "Initial tracking"
        assert status["jobs"]["total"] == 0
        assert status["jobs"]["by_status"] == {}
        assert status["contacts"]["total"] == 0
        assert status["contacts"]["enrolled"] == 0
        assert status["contacts"]["by_temperature"] == {}
        assert status["tracked_at"] is not None

    @pytest.mark.asyncio
    async def test_get_pursuit_status_with_jobs(self, test_user, test_company, test_job):
        """Test pursuit status with tracked jobs."""
        from melting_v2.core.dao.job_tracking_dao import job_tracking_dao

        # Track company
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
        )

        # Track job
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        status = await company_tracking_manager.get_pursuit_status(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert status["jobs"]["total"] == 1
        assert status["jobs"]["by_status"]["applied"] == 1

    @pytest.mark.asyncio
    async def test_get_pursuit_status_with_contacts(self, test_user, test_company, test_contact):
        """Test pursuit status with tracked contacts."""
        from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao

        # Track company
        await company_tracking_manager.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
        )

        # Track contact
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        status = await company_tracking_manager.get_pursuit_status(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert status["contacts"]["total"] == 1
        assert status["contacts"]["enrolled"] == 0
        assert "cold" in status["contacts"]["by_temperature"]

    @pytest.mark.asyncio
    async def test_get_pursuit_status_not_tracked(self, test_user, test_company):
        """Test pursuit status on non-tracked company raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await company_tracking_manager.get_pursuit_status(
                user_id=test_user.id,
                company_id=test_company.id,
            )

        assert "Company not tracked" in str(exc_info.value)


class TestCompanyTimeline:
    """Tests for unified company timeline."""

    @pytest.mark.asyncio
    async def test_get_company_timeline_empty(self, test_user, test_company):
        """Test timeline with no activities."""
        timeline = await company_tracking_manager.get_company_timeline(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert timeline == []

    @pytest.mark.asyncio
    async def test_get_company_timeline_with_job_activities(
        self, test_user, test_company, test_job
    ):
        """Test timeline includes job activities."""
        from melting_v2.core.dao.job_tracking_dao import job_tracking_dao

        # Track job and create activity
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="tracked",
            title="Job added to pipeline",
        )

        timeline = await company_tracking_manager.get_company_timeline(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(timeline) == 1
        assert timeline[0]["source"] == "job"
        assert timeline[0]["activity_type"] == "tracked"
        assert timeline[0]["title"] == "Job added to pipeline"

    @pytest.mark.asyncio
    async def test_get_company_timeline_with_contact_activities(
        self, test_user, test_company, test_contact
    ):
        """Test timeline includes contact activities."""
        from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao

        # Track contact and create activity
        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )
        await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="tracked",
            title="Contact added",
        )

        timeline = await company_tracking_manager.get_company_timeline(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(timeline) == 1
        assert timeline[0]["source"] == "contact"
        assert timeline[0]["activity_type"] == "tracked"

    @pytest.mark.asyncio
    async def test_get_company_timeline_merged_and_sorted(
        self, test_user, test_company, test_job, test_contact
    ):
        """Test timeline merges job and contact activities, sorted by occurred_at DESC."""
        from datetime import datetime, timezone, timedelta
        from melting_v2.core.dao.job_tracking_dao import job_tracking_dao
        from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao

        now = datetime.now(timezone.utc)

        # Track job and contact
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id)
        await contact_tracking_dao.track_contact(user_id=test_user.id, contact_id=test_contact.id)

        # Create job activity (older)
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="tracked",
            title="Job tracked",
            occurred_at=now - timedelta(hours=2),
        )

        # Create contact activity (newer)
        await contact_tracking_dao.create_activity(
            user_id=test_user.id,
            contact_id=test_contact.id,
            activity_type="tracked",
            title="Contact tracked",
            occurred_at=now - timedelta(hours=1),
        )

        # Create another job activity (newest)
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="status_change",
            title="Status updated",
            occurred_at=now,
        )

        timeline = await company_tracking_manager.get_company_timeline(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(timeline) == 3
        # Should be sorted newest first
        assert timeline[0]["title"] == "Status updated"
        assert timeline[0]["source"] == "job"
        assert timeline[1]["title"] == "Contact tracked"
        assert timeline[1]["source"] == "contact"
        assert timeline[2]["title"] == "Job tracked"
        assert timeline[2]["source"] == "job"

    @pytest.mark.asyncio
    async def test_get_company_timeline_respects_limit(
        self, test_user, test_company, test_job
    ):
        """Test timeline respects limit parameter."""
        from melting_v2.core.dao.job_tracking_dao import job_tracking_dao

        # Track job
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id)

        # Create multiple activities
        for i in range(5):
            await job_tracking_dao.create_activity(
                user_id=test_user.id,
                job_id=test_job.id,
                activity_type="note",
                title=f"Activity {i}",
            )

        timeline = await company_tracking_manager.get_company_timeline(
            user_id=test_user.id,
            company_id=test_company.id,
            limit=3,
        )

        assert len(timeline) == 3
