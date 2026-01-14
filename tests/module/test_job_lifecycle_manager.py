"""Module tests for JobLifecycleManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.dao.models import JobActivity, JobActivityType
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.job_lifecycle_manager import AddJobActivityRequest, JobLifecycleManager


def create_mock_job(
    job_id: str = "job-123",
    title: str = "Software Engineer",
    company_id: str = "company-123",
) -> MagicMock:
    """Create a mock Job object for testing"""
    job = MagicMock()
    job.id = job_id
    job.title = title
    job.company_id = company_id
    return job


class TestJobLifecycleGetTrackedJobsForCompany:
    """Test get_tracked_jobs_for_company functionality"""

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_for_company_success(self):
        """Test getting tracked jobs for a specific company"""
        manager = JobLifecycleManager()

        mock_jobs = [
            {"id": "job-1", "title": "Engineer", "tracking_status": "interested"},
            {"id": "job-2", "title": "Manager", "tracking_status": "applied"},
        ]
        mock_activity = JobActivity(
            id="activity-1",
            user_id="user-123",
            job_id="job-1",
            activity_type=JobActivityType.STATUS_CHANGE,
            details={"from": None, "to": "interested"},
            created_at=datetime.utcnow(),
        )

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.get_user_jobs_for_company = AsyncMock(return_value=mock_jobs)
            mock_activities_dao.get_activities_for_job = AsyncMock(return_value=[mock_activity])

            result = await manager.get_tracked_jobs_for_company("user-123", "company-123")

            assert len(result) == 2
            assert result[0]["id"] == "job-1"
            assert "recent_activities" in result[0]
            mock_jobs_dao.get_user_jobs_for_company.assert_called_once_with("user-123", "company-123")


class TestJobLifecycleAddJobsToPipeline:
    """Test add_jobs_to_pipeline functionality"""

    @pytest.mark.asyncio
    async def test_add_jobs_to_pipeline_success(self):
        """Test adding multiple jobs to pipeline"""
        manager = JobLifecycleManager()
        mock_job = create_mock_job(company_id="company-123")

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value=None)  # Not tracked
            mock_jobs_dao.get_by_id = AsyncMock(return_value=mock_job)
            mock_jobs_dao.track_job = AsyncMock(return_value={"job_id": "job-123"})
            mock_activities_dao.create_activity = AsyncMock()

            result = await manager.add_jobs_to_pipeline(
                user_id="user-123",
                company_id="company-123",
                job_ids=["job-123"],
                source="manual",
            )

            assert result["added_count"] == 1
            assert "job-123" in result["added"]
            mock_jobs_dao.track_job.assert_called_once()
            mock_activities_dao.create_activity.assert_called_once()

    @pytest.mark.asyncio
    async def test_add_jobs_to_pipeline_already_tracked(self):
        """Test adding already tracked job"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao"):
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"job_id": "job-123"})  # Already tracked

            result = await manager.add_jobs_to_pipeline(
                user_id="user-123",
                company_id="company-123",
                job_ids=["job-123"],
            )

            assert result["added_count"] == 0
            assert "job-123" in result["already_tracked"]


class TestJobLifecycleUpdateJobStatus:
    """Test update_job_status functionality"""

    @pytest.mark.asyncio
    async def test_update_job_status_success(self):
        """Test updating job status creates activity"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            # First call returns old status, second call returns updated status
            mock_jobs_dao.get_job_tracking = AsyncMock(
                side_effect=[{"status": "interested"}, {"status": "applied"}]
            )
            mock_jobs_dao.update_job_tracking = AsyncMock(return_value={"status": "applied"})
            mock_activities_dao.create_activity = AsyncMock()

            result = await manager.update_job_status("user-123", "job-123", "applied")

            assert result["status"] == "applied"
            mock_activities_dao.create_activity.assert_called_once()
            call_args = mock_activities_dao.create_activity.call_args
            assert call_args.kwargs["activity_type"] == JobActivityType.APPLIED.value

    @pytest.mark.asyncio
    async def test_update_job_status_invalid(self):
        """Test updating job with invalid status"""
        manager = JobLifecycleManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.update_job_status("user-123", "job-123", "invalid_status")

    @pytest.mark.asyncio
    async def test_update_job_status_not_tracked(self):
        """Test updating status for untracked job"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="not tracked"):
                await manager.update_job_status("user-123", "job-123", "applied")


class TestJobLifecycleUpdatePipelineFields:
    """Test update_job_pipeline_fields functionality"""

    @pytest.mark.asyncio
    async def test_update_job_pipeline_fields_success(self):
        """Test updating pipeline fields"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"job_id": "job-123"})
            mock_jobs_dao.update_user_job_pipeline_fields = AsyncMock(
                return_value={"job_id": "job-123", "priority": "high"}
            )

            result = await manager.update_job_pipeline_fields(
                "user-123", "job-123", {"priority": "high"}
            )

            assert result["priority"] == "high"

    @pytest.mark.asyncio
    async def test_update_job_pipeline_fields_invalid_priority(self):
        """Test updating with invalid priority"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"job_id": "job-123"})

            with pytest.raises(ValidationException, match="Invalid priority"):
                await manager.update_job_pipeline_fields(
                    "user-123", "job-123", {"priority": "urgent"}
                )


class TestJobLifecycleActivity:
    """Test job activity functionality"""

    @pytest.mark.asyncio
    async def test_add_job_activity_success(self):
        """Test adding activity to job timeline"""
        manager = JobLifecycleManager()
        mock_activity = JobActivity(
            id="activity-1",
            user_id="user-123",
            job_id="job-123",
            activity_type=JobActivityType.NOTE_ADDED,
            details={"note": "Test note"},
            created_at=datetime.utcnow(),
        )

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"job_id": "job-123"})
            mock_activities_dao.create_activity = AsyncMock(return_value=mock_activity)

            request = AddJobActivityRequest(
                activity_type=JobActivityType.NOTE_ADDED,
                details={"note": "Test note"},
            )
            result = await manager.add_job_activity("user-123", "job-123", request)

            assert result.activity_type == JobActivityType.NOTE_ADDED
            mock_activities_dao.create_activity.assert_called_once()

    @pytest.mark.asyncio
    async def test_add_job_activity_not_tracked(self):
        """Test adding activity to untracked job"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value=None)

            request = AddJobActivityRequest(
                activity_type=JobActivityType.NOTE_ADDED,
                details={"note": "Test"},
            )

            with pytest.raises(ValidationException, match="not tracked"):
                await manager.add_job_activity("user-123", "job-123", request)

    @pytest.mark.asyncio
    async def test_get_job_timeline_success(self):
        """Test getting job timeline"""
        manager = JobLifecycleManager()
        mock_activities = [
            JobActivity(
                id="activity-1",
                user_id="user-123",
                job_id="job-123",
                activity_type=JobActivityType.STATUS_CHANGE,
                details={},
                created_at=datetime.utcnow(),
            ),
            JobActivity(
                id="activity-2",
                user_id="user-123",
                job_id="job-123",
                activity_type=JobActivityType.NOTE_ADDED,
                details={"note": "Test"},
                created_at=datetime.utcnow(),
            ),
        ]

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"job_id": "job-123"})
            mock_activities_dao.get_activities_for_job = AsyncMock(return_value=mock_activities)

            result = await manager.get_job_timeline("user-123", "job-123")

            assert len(result) == 2
            mock_activities_dao.get_activities_for_job.assert_called_once()


class TestJobLifecycleRemoveAndInterview:
    """Test remove from pipeline and interview scheduling"""

    @pytest.mark.asyncio
    async def test_remove_job_from_pipeline_success(self):
        """Test removing job from pipeline deletes activities"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_activities_dao.delete_activities_for_job = AsyncMock()
            mock_jobs_dao.untrack_job = AsyncMock(return_value=True)

            result = await manager.remove_job_from_pipeline("user-123", "job-123")

            assert result is True
            mock_activities_dao.delete_activities_for_job.assert_called_once_with("user-123", "job-123")
            mock_jobs_dao.untrack_job.assert_called_once_with("user-123", "job-123")

    @pytest.mark.asyncio
    async def test_schedule_interview_success(self):
        """Test scheduling interview updates status and creates activity"""
        manager = JobLifecycleManager()
        interview_time = datetime(2024, 6, 15, 10, 0)
        mock_activity = JobActivity(
            id="activity-1",
            user_id="user-123",
            job_id="job-123",
            activity_type=JobActivityType.INTERVIEW_SCHEDULED,
            details={"datetime": interview_time.isoformat()},
            created_at=datetime.utcnow(),
        )

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.update_user_job_pipeline_fields = AsyncMock()
            # get_job_tracking is called 3 times:
            # 1. In schedule_interview to check current status
            # 2. In update_job_status to get old status
            # 3. In update_job_status to return updated job
            mock_jobs_dao.get_job_tracking = AsyncMock(
                side_effect=[{"status": "interested"}, {"status": "interested"}, {"status": "interviewing"}]
            )
            mock_jobs_dao.update_job_tracking = AsyncMock(return_value={"status": "interviewing"})
            mock_activities_dao.create_activity = AsyncMock(return_value=mock_activity)

            result = await manager.schedule_interview(
                user_id="user-123",
                job_id="job-123",
                interview_datetime=interview_time,
                interview_type="video",
                interviewer="Jane Doe",
            )

            assert result.activity_type == JobActivityType.INTERVIEW_SCHEDULED
            # Check interview date was set
            mock_jobs_dao.update_user_job_pipeline_fields.assert_called_once()
            call_args = mock_jobs_dao.update_user_job_pipeline_fields.call_args
            assert call_args.kwargs["updates"]["interview_date"] == interview_time

    @pytest.mark.asyncio
    async def test_schedule_interview_already_interviewing(self):
        """Test scheduling interview when already interviewing doesn't change status"""
        manager = JobLifecycleManager()
        interview_time = datetime(2024, 6, 15, 10, 0)
        mock_activity = JobActivity(
            id="activity-1",
            user_id="user-123",
            job_id="job-123",
            activity_type=JobActivityType.INTERVIEW_SCHEDULED,
            details={},
            created_at=datetime.utcnow(),
        )

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.update_user_job_pipeline_fields = AsyncMock()
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"status": "interviewing"})
            mock_activities_dao.create_activity = AsyncMock(return_value=mock_activity)

            await manager.schedule_interview(
                user_id="user-123",
                job_id="job-123",
                interview_datetime=interview_time,
            )

            # update_job_status should NOT be called since already interviewing
            # (it internally calls update_job_tracking)
            mock_jobs_dao.update_job_tracking.assert_not_called()


class TestJobLifecycleTrackJob:
    """Test job tracking functionality (moved from tracking_manager)"""

    @pytest.mark.asyncio
    async def test_track_job_success(self):
        """Test tracking a job"""
        manager = JobLifecycleManager()
        mock_job = create_mock_job()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.get_by_id = AsyncMock(return_value=mock_job)
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value=None)  # Not yet tracked
            mock_jobs_dao.track_job = AsyncMock(return_value={
                "job_id": "job-123",
                "status": "interested",
            })
            mock_activities_dao.create_activity = AsyncMock()

            result = await manager.track_job("user-123", "job-123")

            assert result["status"] == "interested"
            mock_jobs_dao.track_job.assert_called_once()
            mock_activities_dao.create_activity.assert_called_once()

    @pytest.mark.asyncio
    async def test_track_job_already_tracked(self):
        """Test tracking already tracked job returns existing"""
        manager = JobLifecycleManager()
        mock_job = create_mock_job()
        existing_tracking = {"job_id": "job-123", "status": "applied"}

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_jobs_dao.get_by_id = AsyncMock(return_value=mock_job)
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value=existing_tracking)

            result = await manager.track_job("user-123", "job-123")

            assert result == existing_tracking
            mock_jobs_dao.track_job.assert_not_called()
            mock_activities_dao.create_activity.assert_not_called()

    @pytest.mark.asyncio
    async def test_track_job_not_found(self):
        """Test tracking non-existent job"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Job not found"):
                await manager.track_job("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_track_job_invalid_status(self):
        """Test tracking job with invalid status"""
        manager = JobLifecycleManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.track_job("user-123", "job-123", status="invalid")

    @pytest.mark.asyncio
    async def test_track_job_empty_id(self):
        """Test tracking with empty job ID"""
        manager = JobLifecycleManager()

        with pytest.raises(ValidationException, match="Job ID is required"):
            await manager.track_job("user-123", "")


class TestJobLifecycleUntrackJob:
    """Test untrack_job functionality"""

    @pytest.mark.asyncio
    async def test_untrack_job_success(self):
        """Test untracking a job"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao, \
             patch("melting.core.dao.job_activities_dao.job_activities_dao") as mock_activities_dao:
            mock_activities_dao.delete_activities_for_job = AsyncMock()
            mock_jobs_dao.untrack_job = AsyncMock(return_value=True)

            result = await manager.untrack_job("user-123", "job-123")

            assert result is True
            mock_activities_dao.delete_activities_for_job.assert_called_once()
            mock_jobs_dao.untrack_job.assert_called_once()


class TestJobLifecycleGetAllTrackedJobs:
    """Test get_all_tracked_jobs functionality"""

    @pytest.mark.asyncio
    async def test_get_all_tracked_jobs_success(self):
        """Test getting all tracked jobs"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_user_jobs = AsyncMock(return_value=[
                {"job_id": "job-1", "status": "interested"},
                {"job_id": "job-2", "status": "applied"},
            ])

            result = await manager.get_all_tracked_jobs("user-123")

            assert len(result) == 2
            mock_jobs_dao.get_user_jobs.assert_called_once_with("user-123", None)

    @pytest.mark.asyncio
    async def test_get_all_tracked_jobs_with_status_filter(self):
        """Test getting tracked jobs with status filter"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_user_jobs = AsyncMock(return_value=[
                {"job_id": "job-1", "status": "applied"},
            ])

            result = await manager.get_all_tracked_jobs("user-123", status="applied")

            assert len(result) == 1
            mock_jobs_dao.get_user_jobs.assert_called_once_with("user-123", "applied")

    @pytest.mark.asyncio
    async def test_get_all_tracked_jobs_invalid_status(self):
        """Test getting tracked jobs with invalid status filter"""
        manager = JobLifecycleManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.get_all_tracked_jobs("user-123", status="invalid")


class TestJobLifecycleUpdateMetadata:
    """Test update_job_metadata functionality"""

    @pytest.mark.asyncio
    async def test_update_job_metadata_success(self):
        """Test updating job metadata (notes)"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.update_job_tracking = AsyncMock(return_value={
                "job_id": "job-123",
                "notes": "Updated notes",
            })

            result = await manager.update_job_metadata(
                "user-123", "job-123", notes="Updated notes"
            )

            assert result["notes"] == "Updated notes"
            mock_jobs_dao.update_job_tracking.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_job_metadata_not_found(self):
        """Test updating non-existent job metadata"""
        manager = JobLifecycleManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.update_job_tracking = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Job tracking not found"):
                await manager.update_job_metadata("user-123", "job-123", notes="Test")

    @pytest.mark.asyncio
    async def test_update_job_metadata_empty_id(self):
        """Test updating with empty job ID"""
        manager = JobLifecycleManager()

        with pytest.raises(ValidationException, match="Job ID is required"):
            await manager.update_job_metadata("user-123", "", notes="Test")
