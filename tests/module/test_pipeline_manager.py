"""Module tests for PipelineManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.pipeline_manager import PipelineManager
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.pursuit.models import (
    AddJobActivityRequest,
    JobActivity,
    JobActivityType,
)


def create_mock_user(user_id: str = "user-123") -> MagicMock:
    """Create a mock User object for testing"""
    user = MagicMock()
    user.id = user_id
    user.model_dump = MagicMock(return_value={"id": user_id, "name": "Test User"})
    return user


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


def create_mock_company_tracking(
    company_id: str = "company-123",
    status: str = "researching",
    priority: str = "medium",
    updated_at: datetime = None,
) -> dict:
    """Create a mock company tracking dict for testing"""
    return {
        "company_id": company_id,
        "status": status,
        "priority": priority,
        "updated_at": updated_at or datetime.utcnow(),
    }


class TestPipelineManagerGetTrackedCompanies:
    """Test get_tracked_companies functionality"""

    @pytest.mark.asyncio
    async def test_get_tracked_companies_success(self):
        """Test getting tracked companies"""
        manager = PipelineManager()

        with patch("melting.core.dao.pipeline_dao.pipeline_dao") as mock_dao:
            mock_dao.get_pipeline_companies = AsyncMock(return_value=[
                create_mock_company_tracking("company-1"),
                create_mock_company_tracking("company-2"),
            ])
            mock_dao.get_pipeline_companies_count = AsyncMock(return_value=2)
            mock_dao.get_pipeline_summary = AsyncMock(return_value={
                "researching": 2,
            })

            result = await manager.get_tracked_companies("user-123")

            assert len(result["companies"]) == 2
            assert result["total"] == 2

    @pytest.mark.asyncio
    async def test_get_tracked_companies_with_status_filter(self):
        """Test getting tracked companies with status filter"""
        manager = PipelineManager()

        with patch("melting.core.dao.pipeline_dao.pipeline_dao") as mock_dao:
            mock_dao.get_pipeline_companies = AsyncMock(return_value=[
                create_mock_company_tracking(status="outreach_started"),
            ])
            mock_dao.get_pipeline_companies_count = AsyncMock(return_value=1)
            mock_dao.get_pipeline_summary = AsyncMock(return_value={})

            result = await manager.get_tracked_companies(
                "user-123", status="outreach_started"
            )

            assert len(result["companies"]) == 1

    @pytest.mark.asyncio
    async def test_get_tracked_companies_invalid_status(self):
        """Test getting tracked companies with invalid status"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.get_tracked_companies("user-123", status="invalid")

    @pytest.mark.asyncio
    async def test_get_tracked_companies_invalid_priority(self):
        """Test getting tracked companies with invalid priority"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid priority"):
            await manager.get_tracked_companies("user-123", priority="urgent")


class TestPipelineManagerTrackCompany:
    """Test track_company functionality"""

    @pytest.mark.asyncio
    async def test_track_company_success(self):
        """Test tracking a company"""
        manager = PipelineManager()
        mock_company = MagicMock()
        mock_company.model_dump = MagicMock(return_value={"id": "company-123", "name": "Acme"})

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_companies_dao.track_company = AsyncMock(return_value={
                "company_id": "company-123",
                "status": "researching",
            })

            result = await manager.track_company("user-123", "company-123")

            assert result["status"] == "researching"
            mock_companies_dao.track_company.assert_called_once()

    @pytest.mark.asyncio
    async def test_track_company_invalid_status(self):
        """Test tracking with invalid status raises ValidationException"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.track_company("user-123", "company-123", status="invalid")

    @pytest.mark.asyncio
    async def test_track_company_not_found(self):
        """Test tracking non-existent company raises ResourceNotFoundException"""
        manager = PipelineManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Company not found"):
                await manager.track_company("user-123", "nonexistent")


class TestPipelineManagerUntrackCompany:
    """Test untrack_company functionality"""

    @pytest.mark.asyncio
    async def test_untrack_company_success(self):
        """Test untracking a company"""
        manager = PipelineManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.untrack_company = AsyncMock(return_value=True)

            result = await manager.untrack_company("user-123", "company-123")

            assert result is True


class TestPipelineManagerUpdateCompanyStatus:
    """Test update_company_status functionality"""

    @pytest.mark.asyncio
    async def test_update_company_status_success(self):
        """Test updating company status"""
        manager = PipelineManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_company_tracking = AsyncMock(return_value={"status": "researching"})
            mock_dao.update_company_status = AsyncMock(return_value={"status": "outreach_started"})

            result = await manager.update_company_status(
                "user-123", "company-123", "outreach_started"
            )

            assert result["status"] == "outreach_started"

    @pytest.mark.asyncio
    async def test_update_company_status_invalid(self):
        """Test updating with invalid status raises ValidationException"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.update_company_status("user-123", "company-123", "invalid")

    @pytest.mark.asyncio
    async def test_update_company_status_not_tracked(self):
        """Test updating non-tracked company raises ResourceNotFoundException"""
        manager = PipelineManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_company_tracking = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="not in your pipeline"):
                await manager.update_company_status("user-123", "company-123", "outreach_started")


class TestPipelineManagerUpdateCompanyPriority:
    """Test update_company_priority functionality"""

    @pytest.mark.asyncio
    async def test_update_company_priority_success(self):
        """Test updating company priority"""
        manager = PipelineManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_company_tracking = AsyncMock(return_value={"priority": "medium"})
            mock_dao.update_company_priority = AsyncMock(return_value={"priority": "high"})

            result = await manager.update_company_priority("user-123", "company-123", "high")

            assert result["priority"] == "high"

    @pytest.mark.asyncio
    async def test_update_company_priority_invalid(self):
        """Test updating with invalid priority raises ValidationException"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid priority"):
            await manager.update_company_priority("user-123", "company-123", "urgent")


class TestPipelineManagerJobTracking:
    """Test job tracking functionality"""

    @pytest.mark.asyncio
    async def test_track_job_success(self):
        """Test tracking a job"""
        manager = PipelineManager()
        mock_job = create_mock_job()

        with patch("melting.core.dao.jobs_dao.jobs_dao.get_by_id", new_callable=AsyncMock) as mock_get, \
             patch("melting.core.dao.jobs_dao.jobs_dao.track_job", new_callable=AsyncMock) as mock_track:
            mock_get.return_value = mock_job
            mock_track.return_value = {
                "job_id": "job-123",
                "status": "interested",
            }

            result = await manager.track_job("user-123", "job-123")

            assert result["status"] == "interested"

    @pytest.mark.asyncio
    async def test_track_job_not_found(self):
        """Test tracking non-existent job"""
        manager = PipelineManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao.get_by_id", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = None

            with pytest.raises(ResourceNotFoundException, match="Job not found"):
                await manager.track_job("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_track_job_invalid_status(self):
        """Test tracking job with invalid status"""
        manager = PipelineManager()
        mock_job = create_mock_job()

        with patch("melting.core.dao.jobs_dao.jobs_dao.get_by_id", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_job

            with pytest.raises(ValidationException, match="Invalid status"):
                await manager.track_job("user-123", "job-123", status="invalid")

    @pytest.mark.asyncio
    async def test_track_job_empty_id(self):
        """Test tracking with empty job ID"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Job ID is required"):
            await manager.track_job("user-123", "")

    @pytest.mark.asyncio
    async def test_untrack_job_success(self):
        """Test untracking a job"""
        manager = PipelineManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao.untrack_job", new_callable=AsyncMock) as mock_untrack:
            mock_untrack.return_value = True

            result = await manager.untrack_job("user-123", "job-123")

            assert result is True

    @pytest.mark.asyncio
    async def test_untrack_job_empty_id(self):
        """Test untracking with empty job ID"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Job ID is required"):
            await manager.untrack_job("user-123", "")

    @pytest.mark.asyncio
    async def test_update_job_tracking_success(self):
        """Test updating job tracking"""
        manager = PipelineManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao.update_job_tracking", new_callable=AsyncMock) as mock_update:
            mock_update.return_value = {
                "job_id": "job-123",
                "status": "applied",
            }

            result = await manager.update_job_tracking(
                "user-123", "job-123", status="applied"
            )

            assert result["status"] == "applied"

    @pytest.mark.asyncio
    async def test_update_job_tracking_not_found(self):
        """Test updating non-existent job tracking"""
        manager = PipelineManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao.update_job_tracking", new_callable=AsyncMock) as mock_update:
            mock_update.return_value = None

            with pytest.raises(ResourceNotFoundException, match="Job tracking not found"):
                await manager.update_job_tracking("user-123", "job-123", status="applied")

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_success(self):
        """Test getting tracked jobs"""
        manager = PipelineManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao.get_user_jobs", new_callable=AsyncMock) as mock_get:
            mock_get.return_value = [
                {"job_id": "job-1", "status": "interested"},
                {"job_id": "job-2", "status": "applied"},
            ]

            result = await manager.get_tracked_jobs("user-123")

            assert len(result) == 2

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_invalid_status(self):
        """Test getting tracked jobs with invalid status filter"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.get_tracked_jobs("user-123", status="invalid")


class TestPipelineManagerContactTracking:
    """Test contact tracking functionality"""

    @pytest.mark.asyncio
    async def test_track_contact_success(self):
        """Test tracking a contact"""
        manager = PipelineManager()
        mock_contact = {"id": "contact-123", "first_name": "John", "last_name": "Doe"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_contacts_dao.track_contact = AsyncMock(return_value={
                "contact_id": "contact-123",
                "status": "researching",
            })

            result = await manager.track_contact("user-123", "contact-123")

            assert result["status"] == "researching"

    @pytest.mark.asyncio
    async def test_track_contact_invalid_status(self):
        """Test tracking with invalid status raises ValidationException"""
        manager = PipelineManager()
        mock_contact = {"id": "contact-123", "first_name": "John", "last_name": "Doe"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_contact)

            with pytest.raises(ValidationException, match="Invalid status"):
                await manager.track_contact(
                    "user-123", "contact-123", status="invalid_status"
                )

    @pytest.mark.asyncio
    async def test_track_contact_not_found(self):
        """Test tracking non-existent contact raises ResourceNotFoundException"""
        manager = PipelineManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact not found"):
                await manager.track_contact("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_track_contact_empty_id(self):
        """Test tracking with empty contact ID raises ValidationException"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.track_contact("user-123", "")

    @pytest.mark.asyncio
    async def test_untrack_contact_success(self):
        """Test untracking a contact"""
        manager = PipelineManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.untrack_contact = AsyncMock(return_value=True)

            result = await manager.untrack_contact("user-123", "contact-123")

            assert result is True

    @pytest.mark.asyncio
    async def test_untrack_contact_empty_id(self):
        """Test untracking with empty contact ID raises ValidationException"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.untrack_contact("user-123", "")

    @pytest.mark.asyncio
    async def test_update_contact_tracking_success(self):
        """Test updating contact tracking"""
        manager = PipelineManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_contact_tracking = AsyncMock(return_value={
                "contact_id": "contact-123",
                "status": "waiting_for_response",
            })

            result = await manager.update_contact_tracking(
                "user-123", "contact-123", status="waiting_for_response"
            )

            assert result["status"] == "waiting_for_response"

    @pytest.mark.asyncio
    async def test_update_contact_tracking_not_found(self):
        """Test updating non-existent contact tracking"""
        manager = PipelineManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_contact_tracking = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact tracking not found"):
                await manager.update_contact_tracking(
                    "user-123", "contact-123", status="waiting_for_response"
                )

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_success(self):
        """Test getting tracked contacts"""
        manager = PipelineManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_user_contacts = AsyncMock(return_value=[
                {"contact_id": "contact-1", "status": "researching"},
                {"contact_id": "contact-2", "status": "waiting_for_response"},
            ])

            result = await manager.get_tracked_contacts("user-123")

            assert len(result) == 2

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_invalid_status(self):
        """Test getting tracked contacts with invalid status filter"""
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.get_tracked_contacts("user-123", status="invalid")


class TestJobPipelineAdvanced:
    """Test job pipeline advanced functionality (activities, timeline, interviews)"""

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_for_company_success(self):
        """Test getting tracked jobs for a specific company"""
        manager = PipelineManager()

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

    @pytest.mark.asyncio
    async def test_add_jobs_to_pipeline_success(self):
        """Test adding multiple jobs to pipeline"""
        manager = PipelineManager()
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
        manager = PipelineManager()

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

    @pytest.mark.asyncio
    async def test_update_job_status_success(self):
        """Test updating job status creates activity"""
        manager = PipelineManager()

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
        manager = PipelineManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.update_job_status("user-123", "job-123", "invalid_status")

    @pytest.mark.asyncio
    async def test_update_job_status_not_tracked(self):
        """Test updating status for untracked job"""
        manager = PipelineManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="not tracked"):
                await manager.update_job_status("user-123", "job-123", "applied")

    @pytest.mark.asyncio
    async def test_update_job_pipeline_fields_success(self):
        """Test updating pipeline fields"""
        manager = PipelineManager()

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
        manager = PipelineManager()

        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"job_id": "job-123"})

            with pytest.raises(ValidationException, match="Invalid priority"):
                await manager.update_job_pipeline_fields(
                    "user-123", "job-123", {"priority": "urgent"}
                )

    @pytest.mark.asyncio
    async def test_add_job_activity_success(self):
        """Test adding activity to job timeline"""
        manager = PipelineManager()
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
        manager = PipelineManager()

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
        manager = PipelineManager()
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

    @pytest.mark.asyncio
    async def test_remove_job_from_pipeline_success(self):
        """Test removing job from pipeline deletes activities"""
        manager = PipelineManager()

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
        manager = PipelineManager()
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
            mock_jobs_dao.get_job_tracking = AsyncMock(return_value={"status": "interested"})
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
        manager = PipelineManager()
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
            mock_jobs_dao.update_job_tracking = AsyncMock()
            mock_activities_dao.create_activity = AsyncMock(return_value=mock_activity)

            await manager.schedule_interview(
                user_id="user-123",
                job_id="job-123",
                interview_datetime=interview_time,
            )

            # Status should NOT be updated since already interviewing
            mock_jobs_dao.update_job_tracking.assert_not_called()


