"""
Tests for JobTrackingManager - V2

Tests job tracking, status workflow, interviews, offers, and activities.
V2 Design: Cleaner separation - entity ops in company_manager, tracking here.

Status workflow: saved -> applied -> interviewing -> offer/rejected/withdrawn

No external mocks needed - uses real test database (except GCS-dependent tests).
"""
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.exceptions import ValidationException, ResourceNotFoundException


# =============================================================================
# FIXTURES
# =============================================================================


@pytest.fixture
def job_tracking_manager():
    """JobTrackingManager instance."""
    from melting.core.job_tracking_manager import JobTrackingManager
    return JobTrackingManager()


# Fixtures: second_job, tracked_job are in conftest.py


# =============================================================================
# JOB TRACKING
# =============================================================================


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


# =============================================================================
# STATUS UPDATES
# =============================================================================


class TestStatusUpdates:
    """Tests for job status workflow."""

    @pytest.mark.asyncio
    async def test_update_status_valid(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Update to valid status succeeds."""
        result = await job_tracking_manager.update_status(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        assert result.status == "applied"

    @pytest.mark.asyncio
    async def test_update_status_invalid(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Update to invalid status raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await job_tracking_manager.update_status(
                user_id=test_user.id,
                job_id=test_job.id,
                status="invalid_status",
            )

        assert "status" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_update_status_not_tracked(self, job_tracking_manager, test_user, test_job):
        """Update untracked job raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await job_tracking_manager.update_status(
                user_id=test_user.id,
                job_id=test_job.id,
                status="applied",
            )

        assert "not tracked" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_update_notes(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Update job notes."""
        result = await job_tracking_manager.update_notes(
            user_id=test_user.id,
            job_id=test_job.id,
            notes="Spoke with recruiter, seems promising.",
        )

        assert "Spoke with recruiter" in result.notes

    @pytest.mark.asyncio
    async def test_status_change_creates_activity(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Status change creates activity with from/to statuses."""
        await job_tracking_manager.update_status(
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
        result = await job_tracking_manager.update_status(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        assert result.applied_at is not None

    @pytest.mark.asyncio
    async def test_applied_status_uses_mark_application_submitted_dao(self):
        """Moving to 'applied' calls mark_application_submitted DAO (not update_tracking)."""
        from melting.core.job_tracking_manager import JobTrackingManager
        from melting.core.models.jobs import JobTracking

        mgr = JobTrackingManager()
        now = datetime.now(timezone.utc)
        mock_current = MagicMock(spec=JobTracking)
        mock_current.status = "saved"
        mock_result = MagicMock(spec=JobTracking)
        mock_result.user_id = "user-123"
        mock_result.job_id = "job-123"
        mock_result.status = "applied"
        mock_result.applied_at = now
        mock_result.interview_date = None
        mock_result.notes = None
        mock_result.offer = None
        mock_result.form_url = None
        mock_result.application_state = "submitted"
        mock_result.application_submitted_at = now
        mock_result.application_draft = None
        mock_result.application_error = None
        mock_result.created_at = now
        mock_result.updated_at = now

        with (
            patch("melting.core.job_tracking_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.job_tracking_manager.gcs_client"),
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_current)
            mock_dao.mark_application_submitted = AsyncMock(return_value=mock_result)
            mock_dao.create_activity = AsyncMock()
            mock_dao.get_application_draft = AsyncMock(return_value=None)

            result = await mgr.update_status(user_id="user-123", job_id="job-123", status="applied")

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
        result = await job_tracking_manager.update_status(
            user_id=test_user.id,
            job_id=test_job.id,
            status="applied",
        )

        assert result.status == "applied"
        assert result.applied_at is not None
        assert result.application_state == "submitted"
        assert result.application_submitted_at is not None

    @pytest.mark.asyncio
    async def test_applied_status_cleans_up_cover_letter_pdf(self):
        """Moving to 'applied' triggers cover letter PDF cleanup from GCS."""
        from melting.core.job_tracking_manager import JobTrackingManager
        from melting.core.models.jobs import JobTracking

        mgr = JobTrackingManager()
        now = datetime.now(timezone.utc)
        mock_current = MagicMock(spec=JobTracking)
        mock_current.status = "saved"
        mock_result = MagicMock(spec=JobTracking)
        mock_result.user_id = "user-123"
        mock_result.job_id = "job-123"
        mock_result.status = "applied"
        mock_result.applied_at = now
        mock_result.interview_date = None
        mock_result.notes = None
        mock_result.offer = None
        mock_result.form_url = None
        mock_result.application_state = "submitted"
        mock_result.application_submitted_at = now
        mock_result.application_draft = None
        mock_result.application_error = None
        mock_result.created_at = now
        mock_result.updated_at = now

        draft = {
            "documents": {
                "cover_letter": {
                    "text": "My cover letter.",
                    "generated_at": "2026-02-24T10:00:00",
                    "gcs_key": "users/user-123/applications/job-123/cover_letter.pdf",
                },
            },
        }

        with (
            patch("melting.core.job_tracking_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.job_tracking_manager.gcs_client") as mock_gcs,
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_current)
            mock_dao.mark_application_submitted = AsyncMock(return_value=mock_result)
            mock_dao.create_activity = AsyncMock()
            mock_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_dao.save_application_draft = AsyncMock()
            mock_gcs.delete_blob = AsyncMock()

            await mgr.update_status(user_id="user-123", job_id="job-123", status="applied")

            mock_gcs.delete_blob.assert_called_once_with(
                "users/user-123/applications/job-123/cover_letter.pdf"
            )

    @pytest.mark.asyncio
    async def test_applied_status_gcs_failure_propagates(self):
        """GCS cleanup failure propagates to caller."""
        from melting.core.job_tracking_manager import JobTrackingManager
        from melting.core.models.jobs import JobTracking
        from melting.core.exceptions import SystemOperationException

        mgr = JobTrackingManager()
        now = datetime.now(timezone.utc)
        mock_current = MagicMock(spec=JobTracking)
        mock_current.status = "saved"
        mock_result = MagicMock(spec=JobTracking)
        mock_result.user_id = "user-123"
        mock_result.job_id = "job-123"
        mock_result.status = "applied"
        mock_result.applied_at = now
        mock_result.interview_date = None
        mock_result.notes = None
        mock_result.offer = None
        mock_result.form_url = None
        mock_result.application_state = "submitted"
        mock_result.application_submitted_at = now
        mock_result.application_draft = None
        mock_result.application_error = None
        mock_result.created_at = now
        mock_result.updated_at = now

        draft = {
            "documents": {
                "cover_letter": {
                    "text": "My cover letter.",
                    "gcs_key": "users/user-123/applications/job-123/cover_letter.pdf",
                },
            },
        }

        with (
            patch("melting.core.job_tracking_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.job_tracking_manager.gcs_client") as mock_gcs,
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_current)
            mock_dao.mark_application_submitted = AsyncMock(return_value=mock_result)
            mock_dao.create_activity = AsyncMock()
            mock_dao.get_application_draft = AsyncMock(return_value=draft)
            mock_gcs.delete_blob = AsyncMock(side_effect=SystemOperationException("GCS error"))

            with pytest.raises(SystemOperationException, match="GCS error"):
                await mgr.update_status(user_id="user-123", job_id="job-123", status="applied")

    @pytest.mark.asyncio
    async def test_applied_status_no_cleanup_when_no_draft(self):
        """No GCS call when no application draft exists."""
        from melting.core.job_tracking_manager import JobTrackingManager
        from melting.core.models.jobs import JobTracking

        mgr = JobTrackingManager()
        now = datetime.now(timezone.utc)
        mock_current = MagicMock(spec=JobTracking)
        mock_current.status = "saved"
        mock_result = MagicMock(spec=JobTracking)
        mock_result.user_id = "user-123"
        mock_result.job_id = "job-123"
        mock_result.status = "applied"
        mock_result.applied_at = now
        mock_result.interview_date = None
        mock_result.notes = None
        mock_result.offer = None
        mock_result.form_url = None
        mock_result.application_state = "submitted"
        mock_result.application_submitted_at = now
        mock_result.application_draft = None
        mock_result.application_error = None
        mock_result.created_at = now
        mock_result.updated_at = now

        with (
            patch("melting.core.job_tracking_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.job_tracking_manager.gcs_client") as mock_gcs,
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_current)
            mock_dao.mark_application_submitted = AsyncMock(return_value=mock_result)
            mock_dao.create_activity = AsyncMock()
            mock_dao.get_application_draft = AsyncMock(return_value=None)

            await mgr.update_status(user_id="user-123", job_id="job-123", status="applied")

            mock_gcs.delete_blob.assert_not_called()

    @pytest.mark.asyncio
    async def test_applied_status_no_cleanup_when_no_gcs_key(self):
        """No GCS call when cover letter has text but no gcs_key."""
        from melting.core.job_tracking_manager import JobTrackingManager
        from melting.core.models.jobs import JobTracking

        mgr = JobTrackingManager()
        now = datetime.now(timezone.utc)
        mock_current = MagicMock(spec=JobTracking)
        mock_current.status = "saved"
        mock_result = MagicMock(spec=JobTracking)
        mock_result.user_id = "user-123"
        mock_result.job_id = "job-123"
        mock_result.status = "applied"
        mock_result.applied_at = now
        mock_result.interview_date = None
        mock_result.notes = None
        mock_result.offer = None
        mock_result.form_url = None
        mock_result.application_state = "submitted"
        mock_result.application_submitted_at = now
        mock_result.application_draft = None
        mock_result.application_error = None
        mock_result.created_at = now
        mock_result.updated_at = now

        draft = {
            "documents": {
                "cover_letter": {
                    "text": "My cover letter.",
                    "generated_at": "2026-02-24T10:00:00",
                },
            },
        }

        with (
            patch("melting.core.job_tracking_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.job_tracking_manager.gcs_client") as mock_gcs,
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_current)
            mock_dao.mark_application_submitted = AsyncMock(return_value=mock_result)
            mock_dao.create_activity = AsyncMock()
            mock_dao.get_application_draft = AsyncMock(return_value=draft)

            await mgr.update_status(user_id="user-123", job_id="job-123", status="applied")

            mock_gcs.delete_blob.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_applied_status_skips_cleanup(self):
        """Moving to non-applied status does not trigger cleanup."""
        from melting.core.job_tracking_manager import JobTrackingManager
        from melting.core.models.jobs import JobTracking

        mgr = JobTrackingManager()
        now = datetime.now(timezone.utc)
        mock_current = MagicMock(spec=JobTracking)
        mock_current.status = "saved"
        mock_result = MagicMock(spec=JobTracking)
        mock_result.user_id = "user-123"
        mock_result.job_id = "job-123"
        mock_result.status = "interviewing"
        mock_result.applied_at = None
        mock_result.interview_date = None
        mock_result.notes = None
        mock_result.offer = None
        mock_result.form_url = None
        mock_result.application_state = None
        mock_result.application_submitted_at = None
        mock_result.application_draft = None
        mock_result.application_error = None
        mock_result.created_at = now
        mock_result.updated_at = now

        with (
            patch("melting.core.job_tracking_manager.job_tracking_dao") as mock_dao,
            patch("melting.core.job_tracking_manager.gcs_client") as mock_gcs,
        ):
            mock_dao.get_tracked_job = AsyncMock(return_value=mock_current)
            mock_dao.update_tracking = AsyncMock(return_value=mock_result)
            mock_dao.create_activity = AsyncMock()

            await mgr.update_status(user_id="user-123", job_id="job-123", status="interviewing")

            mock_gcs.delete_blob.assert_not_called()
            mock_dao.get_application_draft.assert_not_called()


# =============================================================================
# INTERVIEW SCHEDULING
# =============================================================================


class TestInterviews:
    """Tests for interview scheduling and tracking."""

    @pytest.mark.asyncio
    async def test_schedule_interview(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Schedule new interview sets interview_date and status."""
        interview_date = datetime.now(timezone.utc) + timedelta(days=3)

        result = await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=interview_date,
            interview_type="phone_screen",
            interviewer="Jane Smith",
        )

        assert result.interview_date is not None
        assert result.status == "interviewing"

    @pytest.mark.asyncio
    async def test_schedule_interview_creates_activity(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Scheduling creates activity with datetime, type, interviewer."""
        interview_date = datetime.now(timezone.utc) + timedelta(days=3)

        await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=interview_date,
            interview_type="onsite",
            interviewer="Tech Team",
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        interview_activities = [a for a in activities if a.activity_type == "interview_scheduled"]
        assert len(interview_activities) >= 1

    @pytest.mark.asyncio
    async def test_schedule_interview_already_interviewing(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Schedule when already interviewing updates interview_date."""
        # First interview
        first_date = datetime.now(timezone.utc) + timedelta(days=3)
        await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=first_date,
            interview_type="phone",
        )

        # Second interview (next round)
        second_date = datetime.now(timezone.utc) + timedelta(days=7)
        result = await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=second_date,
            interview_type="onsite",
        )

        assert result.status == "interviewing"  # Status unchanged

    @pytest.mark.asyncio
    async def test_complete_interview(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Record interview outcome creates activity."""
        # Schedule first
        await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=datetime.now(timezone.utc) + timedelta(days=1),
            interview_type="phone",
        )

        # Complete
        await job_tracking_manager.complete_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            outcome="positive",
            notes="Great conversation, moving to next round.",
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        completed = [a for a in activities if a.activity_type == "interview_completed"]
        assert len(completed) >= 1

    @pytest.mark.asyncio
    async def test_clear_interview(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Clear interview removes interview_date and reverts status to 'applied'."""
        # Schedule interview first
        interview_date = datetime.now(timezone.utc) + timedelta(days=3)
        await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=interview_date,
            interview_type="phone_screen",
        )

        # Clear interview
        result = await job_tracking_manager.clear_interview(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        assert result.interview_date is None
        assert result.status == "applied"

    @pytest.mark.asyncio
    async def test_clear_interview_creates_activity(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Clearing interview creates 'interview_cleared' activity."""
        # Schedule interview first
        interview_date = datetime.now(timezone.utc) + timedelta(days=3)
        await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=interview_date,
            interview_type="phone_screen",
        )

        # Clear interview
        await job_tracking_manager.clear_interview(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        activities = await job_tracking_dao.get_activities(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        cleared_activities = [a for a in activities if a.activity_type == "interview_cleared"]
        assert len(cleared_activities) >= 1

    @pytest.mark.asyncio
    async def test_clear_interview_not_tracked(self, job_tracking_manager, test_user, test_job):
        """Clear interview on untracked job raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await job_tracking_manager.clear_interview(
                user_id=test_user.id,
                job_id=test_job.id,
            )

        assert "not tracked" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_get_upcoming_interviews(self, job_tracking_manager, test_user, test_job, second_job):
        """Get interviews in next N days."""
        # Track both jobs
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id)
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=second_job.id)

        # Schedule interviews
        await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=test_job.id,
            interview_date=datetime.now(timezone.utc) + timedelta(days=2),
            interview_type="phone",
        )
        await job_tracking_manager.schedule_interview(
            user_id=test_user.id,
            job_id=second_job.id,
            interview_date=datetime.now(timezone.utc) + timedelta(days=10),  # Outside range
            interview_type="onsite",
        )

        result = await job_tracking_manager.get_upcoming_interviews(
            user_id=test_user.id,
            days_ahead=7,
        )

        assert len(result) == 1
        assert result[0]["job_id"] == test_job.id


# =============================================================================
# OFFERS
# =============================================================================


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


# =============================================================================
# PIPELINE QUERIES
# =============================================================================


class TestPipelineQueries:
    """Tests for pipeline query operations."""

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_all(self, job_tracking_manager, test_user, test_job, second_job):
        """Get all tracked jobs with job/company details."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id)
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=second_job.id)

        result = await job_tracking_manager.get_tracked_jobs(user_id=test_user.id)

        assert len(result) == 2
        assert all("title" in job for job in result)
        assert all("company_name" in job for job in result)

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_by_status(self, job_tracking_manager, test_user, test_job, second_job):
        """Filter by status."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id, status="saved")
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=second_job.id, status="applied")

        result = await job_tracking_manager.get_tracked_jobs(
            user_id=test_user.id,
            status="applied",
        )

        assert len(result) == 1
        assert result[0]["job_id"] == second_job.id

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_by_company(self, job_tracking_manager, test_user, test_job, test_company):
        """Filter by company."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id)

        result = await job_tracking_manager.get_tracked_jobs(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert len(result) == 1
        assert result[0]["job_id"] == test_job.id

    @pytest.mark.asyncio
    async def test_get_jobs_by_status_counts(self, job_tracking_manager, test_user, test_job, second_job):
        """Get counts by status."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id, status="saved")
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=second_job.id, status="applied")

        result = await job_tracking_manager.get_status_counts(user_id=test_user.id)

        assert result["saved"] == 1
        assert result["applied"] == 1


# =============================================================================
# ACTIVITIES
# =============================================================================


class TestActivities:
    """Tests for activity timeline."""

    @pytest.mark.asyncio
    async def test_add_activity(self, job_tracking_manager, test_user, test_job, tracked_job):
        """Add custom activity."""
        result = await job_tracking_manager.add_activity(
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
        """Get job timeline sorted by occurred_at DESC."""
        # Add multiple activities
        await job_tracking_manager.add_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note",
            title="First note",
        )
        await job_tracking_manager.add_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note",
            title="Second note",
        )

        result = await job_tracking_manager.get_timeline(
            user_id=test_user.id,
            job_id=test_job.id,
        )

        # Should have tracked + 2 notes = 3+ activities
        assert len(result) >= 2
        # Most recent first
        assert result[0].title == "Second note"

    @pytest.mark.asyncio
    async def test_get_recent_activities(self, job_tracking_manager, test_user, test_job, second_job):
        """Get recent activities across all jobs with job_title, company_name."""
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=test_job.id)
        await job_tracking_dao.track_job(user_id=test_user.id, job_id=second_job.id)

        await job_tracking_manager.add_activity(
            user_id=test_user.id,
            job_id=test_job.id,
            activity_type="note",
            title="Note on job 1",
        )
        await job_tracking_manager.add_activity(
            user_id=test_user.id,
            job_id=second_job.id,
            activity_type="note",
            title="Note on job 2",
        )

        result = await job_tracking_manager.get_recent_activities(
            user_id=test_user.id,
            limit=10,
        )

        assert len(result) >= 2
        assert all("job_title" in a for a in result)
        assert all("company_name" in a for a in result)


