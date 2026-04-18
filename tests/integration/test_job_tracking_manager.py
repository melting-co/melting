"""
Tests for JobTrackingManager.

Tests job tracking, status workflow, offers, and activities.
"""
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.exceptions import ValidationException, ResourceNotFoundException


@pytest.fixture
def job_tracking_manager():
    """JobTrackingManager instance."""
    from melting.core.job_tracking_manager import JobTrackingManager
    return JobTrackingManager()


class TestJobTracking:
    """Tests for basic job tracking operations."""

    @pytest.mark.asyncio
    async def test_track_job(self, job_tracking_manager, test_user, test_job):
        """Add job to pipeline creates tracking record with status='saved'."""
        result = await job_tracking_manager.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert result.job_id == test_job.id
        assert result.status == "saved"

    @pytest.mark.asyncio
    async def test_track_job_already_tracked(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Track job already tracked returns existing record (idempotent)."""
        result = await job_tracking_manager.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert result.job_id == test_job.id
        assert result.status == "saved"

    @pytest.mark.asyncio
    async def test_track_job_not_found(self, job_tracking_manager, test_user):
        """Track non-existent job raises ResourceNotFoundException."""
        with pytest.raises(ResourceNotFoundException):
            await job_tracking_manager.track_job(
                user_id=test_user.id,
                job_id="00000000-0000-0000-0000-000000000000",
            )

    @pytest.mark.asyncio
    async def test_track_job_creates_activity(self, job_tracking_manager, test_user, test_job):
        """Tracking a job creates activity record."""
        await job_tracking_manager.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert len(activities) >= 1
        assert any(a.activity_type == "tracked" for a in activities)

    @pytest.mark.asyncio
    async def test_untrack_job(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Remove job from pipeline deletes tracking record."""
        result = await job_tracking_manager.untrack_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert result is True

        tracking = await job_tracking_dao.get_tracked_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )
        assert tracking is None

    @pytest.mark.asyncio
    async def test_untrack_job_not_tracked(self, job_tracking_manager, test_user, test_job):
        """Untrack job not tracked returns False."""
        result = await job_tracking_manager.untrack_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_get_tracked_job(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Get single tracking record with job/company info."""
        result = await job_tracking_manager.get_tracked_job(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert result is not None
        # get_tracked_job returns "id" for the job, not "job_id"
        assert result.id == test_job.id
        assert result.tracking.status == "saved"


class TestStatusUpdates:
    """Tests for job update_tracking status and notes updates."""

    @pytest.mark.asyncio
    async def test_update_tracking_status(self, job_tracking_manager, test_user, test_job, tracked_job):
        """update_tracking() with status updates job status."""
        result = await job_tracking_manager.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        assert result.status == "applied"

    @pytest.mark.asyncio
    async def test_update_tracking_notes(self, job_tracking_manager, test_user, test_job, tracked_job):
        """update_tracking() with notes updates job notes."""
        result = await job_tracking_manager.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            notes="Spoke with recruiter, seems promising.",
        )

        assert "Spoke with recruiter" in result.notes

    @pytest.mark.asyncio
    async def test_update_tracking_both(self, job_tracking_manager, test_user, test_job, tracked_job):
        """update_tracking() updates both status and notes."""
        result = await job_tracking_manager.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
            notes="Applied via website.",
        )

        assert result.status == "applied"
        assert "Applied via website" in result.notes

    @pytest.mark.asyncio
    async def test_update_tracking_invalid_status(self, job_tracking_manager, test_user, test_job, tracked_job):
        """update_tracking() with invalid status raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await job_tracking_manager.update_tracking(
                user_id=test_user.id,
                job_id=test_job.id,
                status="invalid_status",
            )

        assert "status" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_update_tracking_not_tracked(self, job_tracking_manager, test_user, test_job):
        """update_tracking() on untracked job raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await job_tracking_manager.update_tracking(
                user_id=test_user.id,
                job_id=test_job.id,
                status="applied",
            )

        assert "not tracked" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_status_change_creates_activity(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Status change creates activity with from/to statuses."""
        await job_tracking_manager.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        status_activities = [a for a in activities if a.activity_type == "status_change"]
        assert len(status_activities) >= 1

    @pytest.mark.asyncio
    async def test_applied_status_records_applied_at(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Moving to 'applied' sets applied_at timestamp."""
        result = await job_tracking_manager.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        assert result.applied_at is not None

    @pytest.mark.asyncio
    async def test_applied_status_uses_mark_application_submitted_dao(self):
        """Moving to 'applied' calls mark_application_submitted DAO (not update_tracking)."""
        from melting.core.job_tracking_manager import JobTrackingManager
        from melting.core.models.entities import JobTracking

        mgr = JobTrackingManager()
        now = datetime.now(timezone.utc)
        mock_current = MagicMock(spec=JobTracking)
        mock_current.status = "saved"
        mock_result = MagicMock(spec=JobTracking)
        mock_result.user_id = "user-123"
        mock_result.job_id = "job-123"
        mock_result.status = "applied"
        mock_result.applied_at = now
        mock_result.notes = None
        mock_result.offer = None
        mock_result.form_url = None
        mock_result.application_state = "submitted"
        mock_result.application_submitted_at = now
        mock_result.application_draft = None
        mock_result.application_error = None
        mock_result.created_at = now
        mock_result.updated_at = now

        with patch("melting.core.job_tracking_manager.job_tracking_dao") as mock_dao, \
             patch("melting.core.job_tracking_manager.interview_dao") as mock_interview_dao, \
             patch("melting.core.job_tracking_manager.event_bus") as mock_event_bus:
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_current)
            mock_dao.mark_application_submitted = AsyncMock(return_value=mock_result)
            mock_dao.create_activity = AsyncMock()
            mock_interview_dao.get_by_job = AsyncMock(return_value=[])
            mock_event_bus.emit = AsyncMock()

            result = await mgr.update_tracking(user_id="user-123", job_id="job-123", status="applied")

            mock_dao.mark_application_submitted.assert_called_once_with(
                job_id="job-123",
                user_id="user-123",
            )
            mock_dao.update_tracking.assert_not_called()
            assert result.status == "applied"
            assert result.application_state == "submitted"

    @pytest.mark.asyncio
    async def test_applied_status_sets_application_fields(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Moving to 'applied' sets application_state and application_submitted_at."""
        result = await job_tracking_manager.update_tracking(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        assert result.status == "applied"
        assert result.applied_at is not None
        assert result.application_state == "submitted"
        assert result.application_submitted_at is not None


class TestOffers:
    """Tests for offer tracking."""

    @pytest.mark.asyncio
    async def test_record_offer(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Record offer details sets status and offer JSONB."""
        result = await job_tracking_manager.record_offer(
            user_id=test_user.id,
            job_id=test_job.id,
            salary=180000,
            equity="0.1%",
            bonus=20000,
            deadline=datetime.now(timezone.utc) + timedelta(days=7),
        )

        assert result.status == "offer"
        assert result.offer["salary"] == 180000
        assert result.offer["equity"] == "0.1%"

    @pytest.mark.asyncio
    async def test_record_offer_creates_activity(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Offer creates activity with salary, equity, deadline."""
        await job_tracking_manager.record_offer(
            user_id=test_user.id,
            job_id=test_job.id,
            salary=175000,
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        offer_activities = [a for a in activities if a.activity_type == "offer_received"]
        assert len(offer_activities) >= 1

    @pytest.mark.asyncio
    async def test_accept_offer(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Accept offer creates activity with start_date."""
        # Record offer first
        await job_tracking_manager.record_offer(
            user_id=test_user.id,
            job_id=test_job.id,
            salary=180000,
        )

        # Accept
        start_date = datetime.now(timezone.utc) + timedelta(days=14)
        await job_tracking_manager.accept_offer(
            user_id=test_user.id,
            job_id=test_job.id,
            start_date=start_date,
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        accepted = [a for a in activities if a.activity_type == "offer_accepted"]
        assert len(accepted) >= 1

    @pytest.mark.asyncio
    async def test_decline_offer(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Decline offer sets status to withdrawn with reason."""
        # Record offer first
        await job_tracking_manager.record_offer(
            user_id=test_user.id,
            job_id=test_job.id,
            salary=150000,
        )

        # Decline
        result = await job_tracking_manager.decline_offer(
            user_id=test_user.id,
            job_id=test_job.id,
            reason="Accepted another offer with better compensation.",
        )

        assert result.status == "withdrawn"

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        declined = [a for a in activities if a.activity_type == "offer_declined"]
        assert len(declined) >= 1


class TestPipelineQueries:
    """Tests for pipeline queries returning TrackedJobsResponse."""

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_returns_response(self, job_tracking_manager, test_user, test_job, second_job):
        """get_tracked_jobs() returns TrackedJobsResponse with jobs, total_count, status_counts."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id, status="saved")
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=second_job.id, status="applied")

        result = await job_tracking_manager.get_tracked_jobs(user_id=test_user.id)

        assert len(result.jobs) == 2
        assert result.total_count == 2
        assert result.status_counts["saved"] == 1
        assert result.status_counts["applied"] == 1

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_by_status(self, job_tracking_manager, test_user, test_job, second_job):
        """Filter by status still works with new response type."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id, status="saved")
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=second_job.id, status="applied")

        result = await job_tracking_manager.get_tracked_jobs(
            user_id=test_user.id,
            status="applied",
        )

        assert len(result.jobs) == 1
        assert result.jobs[0]["job_id"] == second_job.id
        # total_count is for filtered result
        assert result.total_count == 1

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_by_company(self, job_tracking_manager, test_user, test_job, test_company):
        """Filter by company still works."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id)

        result = await job_tracking_manager.get_tracked_jobs(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(result.jobs) == 1
        assert result.jobs[0]["job_id"] == test_job.id


class TestActivities:
    """Tests for activity timeline with standardized method names."""

    @pytest.mark.asyncio
    async def test_log_activity(self, job_tracking_manager, test_user, test_job, tracked_job):
        """log_activity() creates an activity record."""
        result = await job_tracking_manager.log_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note",
            title="Researched company",
            notes="Found great blog posts about their engineering culture.",
        )

        assert result.activity_type == "note"
        assert result.title == "Researched company"

    @pytest.mark.asyncio
    async def test_get_timeline(self, job_tracking_manager, test_user, test_job, tracked_job):
        """get_timeline() returns activities sorted by occurred_at DESC."""
        await job_tracking_manager.log_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note",
            title="First note",
        )
        await job_tracking_manager.log_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note",
            title="Second note",
        )

        result = await job_tracking_manager.get_timeline(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert len(result) >= 2
        assert result[0].title == "Second note"

    @pytest.mark.asyncio
    async def test_get_recent_activities(self, job_tracking_manager, test_user, test_job, tracked_job):
        """get_recent_activities returns cross-job activities."""
        await job_tracking_manager.log_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note",
            title="Test activity",
        )

        results = await job_tracking_manager.get_recent_activities(
            user_id=test_user.id,
            limit=10,
        )
        assert len(results) >= 1


