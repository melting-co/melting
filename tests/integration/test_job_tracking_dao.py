"""
Tests for JobTrackingDAO - V2 Schema

Tests user job tracking and activity timeline operations.
V2 Design: Separate tracking table with activities timeline.
"""
import pytest
from datetime import datetime, timezone, timedelta

from melting.core.dao.job_tracking_dao import job_tracking_dao


class TestJobTrackingCRUD:
    """Tests for basic job tracking CRUD operations."""

    @pytest.mark.asyncio
    async def test_track_job(self, test_user, test_job):
        """Test adding job to user's tracking."""
        tracking = await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
            notes="Looks interesting",
        )

        assert tracking is not None
        assert tracking.user_id == test_user.id
        assert tracking.job_id == test_job.id
        assert tracking.status == "saved"
        assert tracking.notes == "Looks interesting"
        assert tracking.created_at is not None

    @pytest.mark.asyncio
    async def test_track_job_upsert(self, test_user, test_job):
        """Test tracking same job twice updates via upsert."""
        # First track
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # Track again with different status
        tracking = await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
            notes="Applied today",
        )

        assert tracking.status == "applied"
        assert tracking.notes == "Applied today"

    @pytest.mark.asyncio
    async def test_untrack_job(self, test_user, test_job):
        """Test removing job from user's tracking."""
        # Track first
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        # Untrack
        result = await job_tracking_dao.untrack_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert result is True

        # Verify untracked
        tracking = await job_tracking_dao.get_tracked_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )
        assert tracking is None

    @pytest.mark.asyncio
    async def test_untrack_job_not_found(self, test_user):
        """Test untracking non-tracked job returns False."""
        result = await job_tracking_dao.untrack_job(
            user_id=test_user.id,
            job_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_update_tracking(self, test_user, test_job):
        """Test updating tracking fields."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # Update to applied
        tracking = await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
            applied_at=datetime.now(timezone.utc),
            notes="Applied via company website",
        )

        assert tracking is not None
        assert tracking.status == "applied"
        assert tracking.applied_at is not None

    @pytest.mark.asyncio
    async def test_update_tracking_with_offer(self, test_user, test_job):
        """Test updating tracking with offer JSONB."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="interviewing",
        )

        offer_data = {
            "base_salary": 180000,
            "bonus": 20000,
            "equity": "0.1%",
            "start_date": "2025-03-01",
        }

        tracking = await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="offer",
            offer=offer_data,
        )

        assert tracking.status == "offer"
        assert tracking.offer["base_salary"] == 180000
        assert tracking.offer["equity"] == "0.1%"


class TestJobTrackingQueries:
    """Tests for tracking query operations."""

    @pytest.mark.asyncio
    async def test_get_tracked_job(self, test_user, test_job):
        """Test getting single tracking record."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        tracking = await job_tracking_dao.get_tracked_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert tracking is not None
        assert tracking.status == "applied"

    @pytest.mark.asyncio
    async def test_get_tracked_job_not_found(self, test_user):
        """Test getting non-existent tracking returns None."""
        tracking = await job_tracking_dao.get_tracked_job(
            user_id=test_user.id,
            job_id="00000000-0000-0000-0000-000000000000",
        )

        assert tracking is None

    @pytest.mark.asyncio
    async def test_is_tracking_job(self, test_user, test_job):
        """Test checking if user is tracking job."""
        # Before tracking
        is_tracking = await job_tracking_dao.is_tracking_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )
        assert is_tracking is False

        # After tracking
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        is_tracking = await job_tracking_dao.is_tracking_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )
        assert is_tracking is True

    @pytest.mark.asyncio
    async def test_get_tracked_jobs(self, test_user, test_company):
        """Test getting all tracked jobs with details."""
        from melting.core.dao.companies_dao import companies_dao

        # Create multiple jobs
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Frontend Engineer",
            "application_url": "https://jobs.test.com/fe",
        })
        job2 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Backend Engineer",
            "application_url": "https://jobs.test.com/be",
        })

        # Track them
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job1.id,
            status="saved",
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job2.id,
            status="applied",
        )

        # Get all tracked
        jobs = await job_tracking_dao.get_tracked_jobs(
            user_id=test_user.id,
        )

        assert len(jobs) == 2
        # Verify job details are joined
        titles = [j["title"] for j in jobs]
        assert "Frontend Engineer" in titles
        assert "Backend Engineer" in titles
        # Verify company name is joined
        assert all(j["company_name"] == test_company.name for j in jobs)

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_with_status_filter(self, test_user, test_company):
        """Test filtering tracked jobs by status."""
        from melting.core.dao.companies_dao import companies_dao

        # Create jobs
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 1",
            "application_url": "https://jobs.test.com/1",
        })
        job2 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 2",
            "application_url": "https://jobs.test.com/2",
        })

        # Track with different statuses
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id, status="applied"
        )

        # Filter by applied
        applied_jobs = await job_tracking_dao.get_tracked_jobs(
            user_id=test_user.id,
            status="applied",
        )

        assert len(applied_jobs) == 1
        assert applied_jobs[0]["status"] == "applied"

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_count_by_status(self, test_user, test_company):
        """Test getting count grouped by status."""
        from melting.core.dao.companies_dao import companies_dao

        # Create jobs
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 1",
            "application_url": "https://jobs.test.com/1",
        })
        job2 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 2",
            "application_url": "https://jobs.test.com/2",
        })
        job3 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 3",
            "application_url": "https://jobs.test.com/3",
        })

        # Track with different statuses
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id, status="applied"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job3.id, status="applied"
        )

        counts = await job_tracking_dao.get_tracked_jobs_count_by_status(
            user_id=test_user.id,
        )

        assert counts["saved"] == 1
        assert counts["applied"] == 2

    @pytest.mark.asyncio
    async def test_get_jobs_by_company(self, test_user, test_company):
        """Test getting tracked jobs for specific company."""
        from melting.core.dao.companies_dao import companies_dao

        # Create another company and job
        other_company = await companies_dao.create({
            "name": "Other Company",
            "domain": "other.com",
        })
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Target Job",
            "application_url": "https://jobs.test.com/target",
        })
        job2 = await companies_dao.create_job({
            "company_id": other_company.id,
            "title": "Other Job",
            "application_url": "https://jobs.other.com/job",
        })

        # Track both
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id, status="applied"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id, status="applied"
        )

        # Get jobs for target company only
        jobs = await job_tracking_dao.get_jobs_by_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(jobs) == 1
        assert jobs[0]["title"] == "Target Job"

    @pytest.mark.asyncio
    async def test_get_upcoming_interviews(self, test_user, test_company):
        """Test getting jobs with upcoming interviews."""
        from melting.core.dao.companies_dao import companies_dao

        # Create jobs
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Interview Soon",
            "application_url": "https://jobs.test.com/1",
        })
        job2 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Interview Later",
            "application_url": "https://jobs.test.com/2",
        })
        job3 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "No Interview",
            "application_url": "https://jobs.test.com/3",
        })

        # Track with interview dates
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id, status="interviewing"
        )
        await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=job1.id,
            interview_date=datetime.now(timezone.utc) + timedelta(days=2),
        )

        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id, status="interviewing"
        )
        await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=job2.id,
            interview_date=datetime.now(timezone.utc) + timedelta(days=14),  # More than 7 days
        )

        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job3.id, status="applied"
        )

        # Get upcoming interviews (within 7 days)
        upcoming = await job_tracking_dao.get_upcoming_interviews(
            user_id=test_user.id,
            days_ahead=7,
        )

        assert len(upcoming) == 1
        assert upcoming[0]["title"] == "Interview Soon"


class TestJobActivities:
    """Tests for job activity timeline operations."""

    @pytest.mark.asyncio
    async def test_create_activity(self, test_user, test_job):
        """Test creating job activity."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        activity = await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="application_submitted",
            title="Applied via company website",
            notes="Submitted resume and cover letter",
        )

        assert activity is not None
        assert activity.activity_type == "application_submitted"
        assert activity.title == "Applied via company website"
        assert activity.occurred_at is not None

    @pytest.mark.asyncio
    async def test_create_activity_with_metadata(self, test_user, test_job):
        """Test creating activity with metadata JSONB."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="interviewing",
        )

        metadata = {
            "interviewer": "Alice Smith",
            "interview_type": "technical",
            "duration_minutes": 60,
        }

        activity = await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="interview_scheduled",
            title="Technical interview with Alice",
            metadata=metadata,
        )

        assert activity.metadata["interviewer"] == "Alice Smith"
        assert activity.metadata["duration_minutes"] == 60

    @pytest.mark.asyncio
    async def test_get_activities(self, test_user, test_job):
        """Test getting activity timeline for a job."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        # Create multiple activities
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="application_submitted",
            title="Applied",
        )
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="recruiter_response",
            title="Recruiter reached out",
        )
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="interview_scheduled",
            title="Phone screen scheduled",
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert len(activities) == 3
        # Should be in reverse chronological order
        assert activities[0].activity_type == "interview_scheduled"

    @pytest.mark.asyncio
    async def test_get_activities_for_company(self, test_user, test_company):
        """Test getting activities across all jobs at a company."""
        from melting.core.dao.companies_dao import companies_dao

        # Create two jobs
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job A",
            "application_url": "https://jobs.test.com/a",
        })
        job2 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job B",
            "application_url": "https://jobs.test.com/b",
        })

        # Track and add activities
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id, status="applied"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id, status="applied"
        )

        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=job1.id,
            activity_type="application_submitted",
            title="Applied to Job A",
        )
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=job2.id,
            activity_type="application_submitted",
            title="Applied to Job B",
        )

        activities = await job_tracking_dao.get_activities_for_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(activities) == 2
        # Should include job title
        assert any(a["job_title"] == "Job A" for a in activities)
        assert any(a["job_title"] == "Job B" for a in activities)

    @pytest.mark.asyncio
    async def test_get_recent_activities(self, test_user, test_company):
        """Test getting recent activities across all jobs."""
        from melting.core.dao.companies_dao import companies_dao

        # Create jobs at different companies
        other_company = await companies_dao.create({
            "name": "Other Company",
            "domain": "other.com",
        })
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job A",
            "application_url": "https://jobs.test.com/a",
        })
        job2 = await companies_dao.create_job({
            "company_id": other_company.id,
            "title": "Job B",
            "application_url": "https://jobs.other.com/b",
        })

        # Track and add activities
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id
        )

        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=job1.id,
            activity_type="note_added",
            title="Added note for Job A",
        )
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=job2.id,
            activity_type="status_changed",
            title="Changed status for Job B",
        )

        activities = await job_tracking_dao.get_recent_activities(
            user_id=test_user.id,
            limit=10,
        )

        assert len(activities) == 2
        # Should include company name
        company_names = [a["company_name"] for a in activities]
        assert test_company.name in company_names
        assert "Other Company" in company_names

    @pytest.mark.asyncio
    async def test_get_activities_by_type(self, test_user, test_company):
        """Test filtering activities by type."""
        from melting.core.dao.companies_dao import companies_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Test Job",
            "application_url": "https://jobs.test.com/test",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job.id
        )

        # Add different activity types
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=job.id,
            activity_type="interview_completed",
            title="Phone screen completed",
        )
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=job.id,
            activity_type="interview_completed",
            title="Technical completed",
        )
        await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=job.id,
            activity_type="note_added",
            title="Added a note",
        )

        interviews = await job_tracking_dao.get_activities_by_type(
            user_id=test_user.id,
            activity_type="interview_completed",
        )

        assert len(interviews) == 2
        assert all(a["activity_type"] == "interview_completed" for a in interviews)


class TestJobTrackingWorkflows:
    """Tests for common job tracking workflows."""

    @pytest.mark.asyncio
    async def test_job_application_workflow(self, test_user, test_job):
        """Test typical job application workflow."""
        # 1. Save job
        tracking = await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )
        assert tracking.status == "saved"

        # 2. Apply
        tracking = await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
            applied_at=datetime.now(timezone.utc),
        )
        assert tracking.status == "applied"
        assert tracking.applied_at is not None

        # 3. Interview scheduled
        interview_date = datetime.now(timezone.utc) + timedelta(days=3)
        tracking = await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="interviewing",
            interview_date=interview_date,
        )
        assert tracking.status == "interviewing"
        assert tracking.interview_date is not None

        # 4. Receive offer
        offer = {"base_salary": 175000, "start_date": "2025-04-01"}
        tracking = await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="offer",
            offer=offer,
        )
        assert tracking.status == "offer"
        assert tracking.offer["base_salary"] == 175000

    @pytest.mark.asyncio
    async def test_job_rejection_workflow(self, test_user, test_job):
        """Verify status updates and activity logging when application is rejected."""
        # Apply
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        # Rejected
        tracking = await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="rejected",
            notes="Received rejection email",
        )

        assert tracking.status == "rejected"

        # Log activity
        activity = await job_tracking_dao.create_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="rejection_received",
            title="Received rejection email",
            notes="Company decided to go with another candidate",
        )

        assert activity.activity_type == "rejection_received"

    @pytest.mark.asyncio
    async def test_withdraw_application(self, test_user, test_job):
        """Test withdrawing from job application."""
        # Applied
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="interviewing",
        )

        # Withdraw
        tracking = await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="withdrawn",
            notes="Accepted another offer",
        )

        assert tracking.status == "withdrawn"


class TestApplicationAutomation:
    """Tests for application automation methods (Phase 0)."""

    @pytest.mark.asyncio
    async def test_update_application_state_to_draft(self, test_user, test_job):
        """Test transitioning application state to draft."""
        # Track job first
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # Update to draft state
        tracking = await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="draft",
            form_url="https://boards.greenhouse.io/company/jobs/123",
        )

        assert tracking is not None
        assert tracking.application_state == "draft"
        assert tracking.form_url == "https://boards.greenhouse.io/company/jobs/123"
        assert tracking.application_error is None

    @pytest.mark.asyncio
    async def test_update_application_state_to_submitted(self, test_user, test_job):
        """Test transitioning application state to submitted."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # Set to draft first
        await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="draft",
        )

        # Transition to submitted
        tracking = await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="submitted",
        )

        assert tracking.application_state == "submitted"
        assert tracking.application_submitted_at is not None
        assert tracking.application_error is None

    @pytest.mark.asyncio
    async def test_update_application_state_to_failed(self, test_user, test_job):
        """Test transitioning application state to failed with error."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # Set to draft first
        await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="draft",
        )

        # Transition to failed
        tracking = await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="failed",
            error="Form submission timed out",
        )

        assert tracking.application_state == "failed"
        assert tracking.application_error == "Form submission timed out"

    @pytest.mark.asyncio
    async def test_update_application_state_retry_clears_error(self, test_user, test_job):
        """Test that retrying (failed -> draft) clears error."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # Set to failed with error
        await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="failed",
            error="Network error",
        )

        # Retry - go back to draft
        tracking = await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="draft",
        )

        assert tracking.application_state == "draft"
        assert tracking.application_error is None

    @pytest.mark.asyncio
    async def test_save_application_draft(self, test_user, test_job):
        """Test saving application draft data."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        draft_data = {
            "fill_values": {
                "first_name": "John",
                "last_name": "Doe",
                "email": "john@example.com",
            },
            "form_structure": {
                "inputs": [
                    {"selector": "#first_name", "type": "text", "context": "First Name*"},
                    {"selector": "#last_name", "type": "text", "context": "Last Name*"},
                ]
            },
            "created_at": "2026-02-01T10:00:00Z",
            "updated_at": "2026-02-01T10:00:00Z",
        }

        tracking = await job_tracking_dao.save_application_draft(
            job_id=test_job.id,
            user_id=test_user.id,
            draft_data=draft_data,
            form_url="https://boards.greenhouse.io/test/jobs/456",
        )

        assert tracking is not None
        assert tracking.application_state == "draft"  # Auto-set to draft
        assert tracking.form_url == "https://boards.greenhouse.io/test/jobs/456"
        assert tracking.application_draft is not None
        assert tracking.application_draft["fill_values"]["first_name"] == "John"

    @pytest.mark.asyncio
    async def test_save_application_draft_preserves_state(self, test_user, test_job):
        """Test that saving draft preserves existing state if already set."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # Set state to failed first
        await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="failed",
            error="Previous error",
        )

        # Save draft - should not change state from failed
        draft_data = {"fill_values": {"name": "Test"}, "form_structure": {}}
        tracking = await job_tracking_dao.save_application_draft(
            job_id=test_job.id,
            user_id=test_user.id,
            draft_data=draft_data,
        )

        # State should still be failed (COALESCE keeps existing)
        assert tracking.application_state == "failed"

    @pytest.mark.asyncio
    async def test_get_application_draft(self, test_user, test_job):
        """Test retrieving application draft."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        draft_data = {
            "fill_values": {"company": "Acme Corp"},
            "form_structure": {"inputs": []},
        }
        await job_tracking_dao.save_application_draft(
            job_id=test_job.id,
            user_id=test_user.id,
            draft_data=draft_data,
        )

        draft = await job_tracking_dao.get_application_draft(
            job_id=test_job.id,
            user_id=test_user.id,
        )

        assert draft is not None
        assert draft["fill_values"]["company"] == "Acme Corp"

    @pytest.mark.asyncio
    async def test_get_application_draft_not_found(self, test_user, test_job):
        """Test retrieving draft returns None if not saved."""
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        draft = await job_tracking_dao.get_application_draft(
            job_id=test_job.id,
            user_id=test_user.id,
        )

        assert draft is None

    @pytest.mark.asyncio
    async def test_get_jobs_by_application_state(self, test_user, test_company):
        """Test filtering jobs by application state."""
        from melting.core.dao.companies_dao import companies_dao

        # Create multiple jobs
        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Draft Job",
            "application_url": "https://jobs.test.com/draft",
        })
        job2 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Submitted Job",
            "application_url": "https://jobs.test.com/submitted",
        })
        job3 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "No State Job",
            "application_url": "https://jobs.test.com/nostate",
        })

        # Track all jobs
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job3.id, status="saved"
        )

        # Set application states
        await job_tracking_dao.update_application_state(
            job_id=job1.id, user_id=test_user.id, state="draft"
        )
        await job_tracking_dao.update_application_state(
            job_id=job2.id, user_id=test_user.id, state="submitted"
        )
        # job3 has no application state

        # Get draft jobs
        draft_jobs = await job_tracking_dao.get_jobs_by_application_state(
            user_id=test_user.id,
            state="draft",
        )

        assert len(draft_jobs) == 1
        assert draft_jobs[0]["title"] == "Draft Job"
        assert draft_jobs[0]["application_state"] == "draft"
        assert draft_jobs[0]["company_name"] == test_company.name

    @pytest.mark.asyncio
    async def test_get_draft_by_form_url(self, test_user, test_company):
        """Test looking up draft by form URL."""
        from melting.core.dao.companies_dao import companies_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Software Engineer",
            "application_url": "https://company.com/jobs/123",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="saved",
        )

        form_url = "https://boards.greenhouse.io/company/jobs/123#app"
        draft_data = {"fill_values": {"resume": "uploaded"}, "form_structure": {}}

        await job_tracking_dao.save_application_draft(
            job_id=job.id,
            user_id=test_user.id,
            draft_data=draft_data,
            form_url=form_url,
        )

        # Look up by form URL
        result = await job_tracking_dao.get_draft_by_form_url(
            user_id=test_user.id,
            form_url=form_url,
        )

        assert result is not None
        assert result["job_id"] == job.id
        assert result["job_title"] == "Software Engineer"
        assert result["company_name"] == test_company.name
        assert result["application_draft"]["fill_values"]["resume"] == "uploaded"

    @pytest.mark.asyncio
    async def test_get_draft_by_form_url_not_found(self, test_user):
        """Test form URL lookup returns None if not found."""
        result = await job_tracking_dao.get_draft_by_form_url(
            user_id=test_user.id,
            form_url="https://nonexistent.com/form",
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_get_draft_by_application_url(self, test_user, test_company):
        """Test looking up draft by application_url (from jobs table)."""
        from melting.core.dao.companies_dao import companies_dao

        application_url = "https://company.com/jobs/123/apply"
        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Software Engineer",
            "application_url": application_url,
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="saved",
        )

        # Save draft (form_url is different from application_url)
        draft_data = {
            "fields": [{"selector": "#name", "value": "Test"}],
            "filled_at": "2026-02-01T10:00:00",
        }
        await job_tracking_dao.save_application_draft(
            job_id=job.id,
            user_id=test_user.id,
            draft_data=draft_data,
            form_url="https://boards.greenhouse.io/company/jobs/123#app",  # Different URL
        )

        # Look up by application_url (not form_url)
        result = await job_tracking_dao.get_draft_by_form_url(
            user_id=test_user.id,
            form_url=application_url,  # Using application_url
        )

        assert result is not None
        assert result["job_id"] == job.id
        assert result["job_title"] == "Software Engineer"

    @pytest.mark.asyncio
    async def test_get_draft_by_form_url_only_returns_draft_state(self, test_user, test_company):
        """Test form URL lookup only returns drafts with state='draft'."""
        from melting.core.dao.companies_dao import companies_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Software Engineer",
            "application_url": "https://company.com/jobs/123",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="saved",
        )

        form_url = "https://boards.greenhouse.io/company/jobs/123#app"
        draft_data = {
            "fields": [{"selector": "#name", "value": "Test"}],
            "filled_at": "2026-02-01T10:00:00",
        }

        # Save draft and then mark as submitted
        await job_tracking_dao.save_application_draft(
            job_id=job.id,
            user_id=test_user.id,
            draft_data=draft_data,
            form_url=form_url,
        )
        await job_tracking_dao.update_application_state(
            job_id=job.id,
            user_id=test_user.id,
            state="submitted",
        )

        # Lookup should return None because state is 'submitted' not 'draft'
        result = await job_tracking_dao.get_draft_by_form_url(
            user_id=test_user.id,
            form_url=form_url,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_get_draft_by_form_url_requires_draft_data(self, test_user, test_company):
        """Test form URL lookup only returns records with application_draft IS NOT NULL."""
        from melting.core.dao.companies_dao import companies_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Software Engineer",
            "application_url": "https://company.com/jobs/123",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="saved",
        )

        form_url = "https://boards.greenhouse.io/company/jobs/123#app"

        # Set state to draft but don't save any draft data
        await job_tracking_dao.update_application_state(
            job_id=job.id,
            user_id=test_user.id,
            state="draft",
            form_url=form_url,
        )

        # Lookup should return None because application_draft is NULL
        result = await job_tracking_dao.get_draft_by_form_url(
            user_id=test_user.id,
            form_url=form_url,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_application_automation_workflow(self, test_user, test_job):
        """Test full application automation workflow."""
        # 1. Track job
        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="saved",
        )

        # 2. Extension discovers form URL and saves draft
        form_url = "https://boards.lever.co/test/apply"
        draft_data = {
            "fill_values": {"name": "Test User", "email": "test@example.com"},
            "form_structure": {"inputs": [{"selector": "#name"}, {"selector": "#email"}]},
        }
        tracking = await job_tracking_dao.save_application_draft(
            job_id=test_job.id,
            user_id=test_user.id,
            draft_data=draft_data,
            form_url=form_url,
        )
        assert tracking.application_state == "draft"
        assert tracking.form_url == form_url

        # 3. User navigates back to form - lookup by URL
        result = await job_tracking_dao.get_draft_by_form_url(
            user_id=test_user.id,
            form_url=form_url,
        )
        assert result is not None
        assert result["application_draft"]["fill_values"]["name"] == "Test User"

        # 4. Extension submits successfully
        tracking = await job_tracking_dao.update_application_state(
            job_id=test_job.id,
            user_id=test_user.id,
            state="submitted",
        )
        assert tracking.application_state == "submitted"
        assert tracking.application_submitted_at is not None


class TestGetSavedJobsToApply:
    """Tests for get_saved_jobs_to_apply method."""

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_saved_jobs(self, test_user):
        """Returns empty list when user has no saved jobs."""
        result = await job_tracking_dao.get_saved_jobs_to_apply(
            user_id=test_user.id,
        )

        assert result == []

    @pytest.mark.asyncio
    async def test_returns_saved_jobs_without_application_state(self, test_user, test_company):
        """Returns saved jobs that have no application_state set."""
        from melting.core.dao.companies_dao import companies_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Software Engineer",
            "application_url": "https://example.com/apply",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="saved",
        )

        result = await job_tracking_dao.get_saved_jobs_to_apply(
            user_id=test_user.id,
        )

        assert len(result) == 1
        assert result[0]["job_id"] == job.id
        assert result[0]["title"] == "Software Engineer"
        assert result[0]["application_url"] == "https://example.com/apply"
        assert result[0]["company_id"] == test_company.id
        assert result[0]["company_name"] == test_company.name

    @pytest.mark.asyncio
    async def test_excludes_jobs_with_application_state_set(self, test_user, test_company):
        """Excludes jobs with application_state set (draft, submitted, failed)."""
        from melting.core.dao.companies_dao import companies_dao

        job_no_state = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "No State Job",
            "application_url": "https://example.com/apply1",
        })
        job_draft = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Draft Job",
            "application_url": "https://example.com/apply2",
        })
        job_submitted = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Submitted Job",
            "application_url": "https://example.com/apply3",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job_no_state.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job_draft.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job_submitted.id, status="saved"
        )

        await job_tracking_dao.update_application_state(
            job_id=job_draft.id, user_id=test_user.id, state="draft"
        )
        await job_tracking_dao.update_application_state(
            job_id=job_submitted.id, user_id=test_user.id, state="submitted"
        )

        result = await job_tracking_dao.get_saved_jobs_to_apply(
            user_id=test_user.id,
        )

        assert len(result) == 1
        assert result[0]["title"] == "No State Job"

    @pytest.mark.asyncio
    async def test_excludes_jobs_with_status_other_than_saved(self, test_user, test_company):
        """Excludes jobs with status other than 'saved'."""
        from melting.core.dao.companies_dao import companies_dao

        job_saved = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Saved Job",
            "application_url": "https://example.com/apply1",
        })
        job_applied = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Applied Job",
            "application_url": "https://example.com/apply2",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job_saved.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job_applied.id, status="applied"
        )

        result = await job_tracking_dao.get_saved_jobs_to_apply(
            user_id=test_user.id,
        )

        assert len(result) == 1
        assert result[0]["title"] == "Saved Job"

    @pytest.mark.asyncio
    async def test_respects_limit_parameter(self, test_user, test_company):
        """Respects limit parameter."""
        from melting.core.dao.companies_dao import companies_dao

        for i in range(5):
            job = await companies_dao.create_job({
                "company_id": test_company.id,
                "title": f"Job {i}",
                "application_url": f"https://example.com/apply{i}",
            })
            await job_tracking_dao.track_job(
                user_id=test_user.id, job_id=job.id, status="saved"
            )

        result = await job_tracking_dao.get_saved_jobs_to_apply(
            user_id=test_user.id,
            limit=2,
        )

        assert len(result) == 2
