"""Unit tests for CompanyPursuitManager."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.company_pursuit_manager import CompanyPursuitManager
from melting.core.exceptions import ValidationException


class TestCompanyPursuitManager:
    """Tests for company pursuit manager."""

    @pytest.fixture
    def manager(self):
        return CompanyPursuitManager()

    @pytest.fixture
    def mock_companies_dao(self):
        with patch("melting.core.company_pursuit_manager.companies_dao") as mock:
            yield mock

    @pytest.fixture
    def mock_sequences_dao(self):
        with patch("melting.core.company_pursuit_manager.sequences_dao") as mock:
            yield mock

    @pytest.fixture
    def mock_job_lifecycle_manager(self):
        with patch(
            "melting.core.company_pursuit_manager.job_lifecycle_manager"
        ) as mock:
            yield mock

    @pytest.fixture
    def mock_sequence_manager(self):
        with patch("melting.core.company_pursuit_manager.sequence_manager") as mock:
            yield mock

    # =========================================================================
    # start_pursuit tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_start_pursuit_success(
        self,
        manager,
        mock_companies_dao,
        mock_job_lifecycle_manager,
        mock_sequence_manager,
    ):
        """Test starting a pursuit successfully."""
        # Setup
        mock_companies_dao.get_user_company = AsyncMock(
            return_value={"pursuit_active": False}
        )
        mock_companies_dao.set_pursuit_active = AsyncMock(return_value=None)
        mock_job_lifecycle_manager.add_jobs_to_pipeline = AsyncMock(
            return_value={
                "added_count": 2,
                "added": ["j1", "j2"],
                "already_tracked": [],
            }
        )
        mock_sequence_manager.create_sequence = AsyncMock(
            return_value=MagicMock(
                id="seq-1",
                name="Standard Outreach",
                template_type="standard_outreach",
                status="draft",
            )
        )
        mock_sequence_manager.enroll_contacts = AsyncMock(
            return_value={
                "enrolled_count": 1,
                "enrolled": ["c1"],
                "already_enrolled": [],
                "errors": [],
            }
        )

        # Execute
        result = await manager.start_pursuit(
            user_id="user-1",
            company_id="company-1",
            job_ids=["j1", "j2"],
            contact_ids=["c1"],
        )

        # Verify
        assert result["pursuit_started"] is True
        assert result["jobs"]["added_count"] == 2
        assert result["enrollments"]["enrolled_count"] == 1
        mock_companies_dao.set_pursuit_active.assert_called_once_with(
            user_id="user-1",
            company_id="company-1",
            active=True,
        )

    @pytest.mark.asyncio
    async def test_start_pursuit_company_not_tracked(
        self,
        manager,
        mock_companies_dao,
    ):
        """Test starting pursuit fails if company not tracked."""
        mock_companies_dao.get_user_company = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not tracked by user"):
            await manager.start_pursuit(
                user_id="user-1",
                company_id="company-1",
            )

    @pytest.mark.asyncio
    async def test_start_pursuit_already_pursuing(
        self,
        manager,
        mock_companies_dao,
    ):
        """Test starting pursuit fails if already pursuing."""
        mock_companies_dao.get_user_company = AsyncMock(
            return_value={"pursuit_active": True}
        )

        with pytest.raises(ValidationException, match="Already pursuing"):
            await manager.start_pursuit(
                user_id="user-1",
                company_id="company-1",
            )

    @pytest.mark.asyncio
    async def test_start_pursuit_without_jobs_or_contacts(
        self,
        manager,
        mock_companies_dao,
        mock_sequence_manager,
    ):
        """Test starting pursuit without jobs or contacts."""
        mock_companies_dao.get_user_company = AsyncMock(
            return_value={"pursuit_active": False}
        )
        mock_companies_dao.set_pursuit_active = AsyncMock(return_value=None)
        mock_sequence_manager.create_sequence = AsyncMock(
            return_value=MagicMock(
                id="seq-1",
                name="Standard Outreach",
                template_type="standard_outreach",
                status="draft",
            )
        )

        result = await manager.start_pursuit(
            user_id="user-1",
            company_id="company-1",
        )

        assert result["pursuit_started"] is True
        assert result["jobs"] is None
        assert result["enrollments"] is None
        assert result["sequence"]["id"] == "seq-1"

    # =========================================================================
    # get_pursuit_status tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_get_pursuit_status_active(
        self,
        manager,
        mock_companies_dao,
        mock_job_lifecycle_manager,
        mock_sequence_manager,
    ):
        """Test getting status of an active pursuit."""
        mock_companies_dao.get_user_company = AsyncMock(
            return_value={
                "pursuit_active": True,
                "pursuit_started_at": "2024-01-01T00:00:00",
            }
        )
        mock_job_lifecycle_manager.get_tracked_jobs_for_company = AsyncMock(
            return_value=[
                {"status": "interested"},
                {"status": "applied"},
            ]
        )
        mock_sequence_manager.get_sequence_with_enrollments = AsyncMock(
            return_value={
                "sequence": {"id": "seq-1", "status": "active"},
                "stats": {"enrolled_count": 2},
                "enrollments": [{"id": "e1"}, {"id": "e2"}],
            }
        )

        result = await manager.get_pursuit_status(
            user_id="user-1",
            company_id="company-1",
        )

        assert result["pursuit_active"] is True
        assert result["jobs"]["count"] == 2
        assert result["jobs"]["by_status"] == {"interested": 1, "applied": 1}
        assert result["sequence"]["enrollment_count"] == 2

    @pytest.mark.asyncio
    async def test_get_pursuit_status_inactive(
        self,
        manager,
        mock_companies_dao,
    ):
        """Test getting status when pursuit is inactive."""
        mock_companies_dao.get_user_company = AsyncMock(
            return_value={
                "pursuit_active": False,
                "pursuit_started_at": None,
            }
        )

        result = await manager.get_pursuit_status(
            user_id="user-1",
            company_id="company-1",
        )

        assert result["pursuit_active"] is False
        assert result["jobs"] is None
        assert result["sequence"] is None

    @pytest.mark.asyncio
    async def test_get_pursuit_status_company_not_tracked(
        self,
        manager,
        mock_companies_dao,
    ):
        """Test getting status fails if company not tracked."""
        mock_companies_dao.get_user_company = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not tracked"):
            await manager.get_pursuit_status(
                user_id="user-1",
                company_id="company-1",
            )

    # =========================================================================
    # stop_pursuit tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_stop_pursuit_without_deleting_sequence(
        self,
        manager,
        mock_companies_dao,
    ):
        """Test stopping pursuit without deleting sequence."""
        mock_companies_dao.set_pursuit_active = AsyncMock(return_value=None)

        result = await manager.stop_pursuit(
            user_id="user-1",
            company_id="company-1",
            delete_sequence=False,
        )

        assert result["pursuit_stopped"] is True
        assert result["sequence_deleted"] is False
        mock_companies_dao.set_pursuit_active.assert_called_once_with(
            user_id="user-1",
            company_id="company-1",
            active=False,
        )

    @pytest.mark.asyncio
    async def test_stop_pursuit_with_sequence_deletion(
        self,
        manager,
        mock_companies_dao,
        mock_sequence_manager,
    ):
        """Test stopping pursuit and deleting sequence."""
        mock_companies_dao.set_pursuit_active = AsyncMock(return_value=None)
        mock_sequence_manager.get_sequence_for_company = AsyncMock(
            return_value=MagicMock(id="seq-1")
        )
        mock_sequence_manager.delete_sequence = AsyncMock(return_value=True)

        result = await manager.stop_pursuit(
            user_id="user-1",
            company_id="company-1",
            delete_sequence=True,
        )

        assert result["pursuit_stopped"] is True
        assert result["sequence_deleted"] is True
        mock_sequence_manager.get_sequence_for_company.assert_called_once()
        mock_sequence_manager.delete_sequence.assert_called_once()

    @pytest.mark.asyncio
    async def test_stop_pursuit_no_sequence_to_delete(
        self,
        manager,
        mock_companies_dao,
        mock_sequence_manager,
    ):
        """Test stopping pursuit when no sequence exists to delete."""
        mock_companies_dao.set_pursuit_active = AsyncMock(return_value=None)
        mock_sequence_manager.get_sequence_for_company = AsyncMock(return_value=None)

        result = await manager.stop_pursuit(
            user_id="user-1",
            company_id="company-1",
            delete_sequence=True,
        )

        assert result["pursuit_stopped"] is True
        assert result["sequence_deleted"] is False
        mock_sequence_manager.delete_sequence.assert_not_called()

    # =========================================================================
    # add_from_hunt tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_add_from_hunt_to_existing_pursuit(
        self,
        manager,
        mock_companies_dao,
        mock_job_lifecycle_manager,
        mock_sequence_manager,
    ):
        """Test adding from hunt to existing pursuit."""
        mock_companies_dao.get_user_company = AsyncMock(
            return_value={"pursuit_active": True}
        )
        mock_job_lifecycle_manager.add_jobs_to_pipeline = AsyncMock(
            return_value={"added_count": 1}
        )
        mock_sequence_manager.enroll_contacts = AsyncMock(
            return_value={"enrolled_count": 2}
        )

        result = await manager.add_from_hunt(
            user_id="user-1",
            company_id="company-1",
            job_ids=["j1"],
            contact_ids=["c1", "c2"],
        )

        assert result["pursuit_created"] is False
        assert result["jobs_added"] == 1
        assert result["contacts_enrolled"] == 2

    @pytest.mark.asyncio
    async def test_add_from_hunt_creates_pursuit_if_not_exists(
        self,
        manager,
        mock_companies_dao,
        mock_job_lifecycle_manager,
        mock_sequence_manager,
    ):
        """Test adding from hunt creates pursuit if not already pursuing."""
        mock_companies_dao.get_user_company = AsyncMock(
            return_value={"pursuit_active": False}
        )
        mock_companies_dao.set_pursuit_active = AsyncMock(return_value=None)
        mock_job_lifecycle_manager.add_jobs_to_pipeline = AsyncMock(
            return_value={"added_count": 1, "added": ["j1"], "already_tracked": []}
        )
        mock_sequence_manager.create_sequence = AsyncMock(
            return_value=MagicMock(
                id="seq-1",
                name="Standard Outreach",
                template_type="standard_outreach",
                status="draft",
            )
        )
        mock_sequence_manager.enroll_contacts = AsyncMock(
            return_value={"enrolled_count": 1, "enrolled": ["c1"]}
        )

        result = await manager.add_from_hunt(
            user_id="user-1",
            company_id="company-1",
            job_ids=["j1"],
            contact_ids=["c1"],
        )

        assert result["pursuit_created"] is True
        assert result["jobs_added"] == 1
        assert result["contacts_enrolled"] == 1

    @pytest.mark.asyncio
    async def test_add_from_hunt_company_not_tracked(
        self,
        manager,
        mock_companies_dao,
    ):
        """Test adding from hunt fails if company not tracked."""
        mock_companies_dao.get_user_company = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Company not tracked"):
            await manager.add_from_hunt(
                user_id="user-1",
                company_id="company-1",
                job_ids=["j1"],
            )

    # =========================================================================
    # get_pursued_companies tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_get_pursued_companies(
        self,
        manager,
        mock_companies_dao,
        mock_sequences_dao,
    ):
        """Test getting list of pursued companies."""
        mock_companies_dao.get_active_pursuits = AsyncMock(
            return_value=[
                {
                    "id": "company-1",
                    "name": "Test Company",
                    "pursuit_started_at": "2024-01-01T00:00:00",
                },
            ]
        )
        mock_sequences_dao.get_sequence_for_company = AsyncMock(
            return_value=MagicMock(
                pending_draft_count=2,
                status="active",
            )
        )

        result = await manager.get_pursued_companies(user_id="user-1")

        assert len(result) == 1
        assert result[0]["company_id"] == "company-1"
        assert result[0]["company_name"] == "Test Company"
        assert result[0]["pending_drafts"] == 2
        assert result[0]["sequence_status"] == "active"

    @pytest.mark.asyncio
    async def test_get_pursued_companies_no_sequence(
        self,
        manager,
        mock_companies_dao,
        mock_sequences_dao,
    ):
        """Test getting pursued companies when no sequence exists."""
        mock_companies_dao.get_active_pursuits = AsyncMock(
            return_value=[
                {
                    "id": "company-1",
                    "name": "Test Company",
                    "pursuit_started_at": "2024-01-01T00:00:00",
                },
            ]
        )
        mock_sequences_dao.get_sequence_for_company = AsyncMock(return_value=None)

        result = await manager.get_pursued_companies(user_id="user-1")

        assert len(result) == 1
        assert result[0]["pending_drafts"] == 0
        assert result[0]["sequence_status"] is None

    # =========================================================================
    # _group_jobs_by_status tests
    # =========================================================================

    def test_group_jobs_by_status(self, manager):
        """Test grouping jobs by status."""
        jobs = [
            {"status": "interested"},
            {"status": "applied"},
            {"status": "interested"},
            {"status": "interviewing"},
        ]

        result = manager._group_jobs_by_status(jobs)

        assert result == {
            "interested": 2,
            "applied": 1,
            "interviewing": 1,
        }

    def test_group_jobs_by_status_empty(self, manager):
        """Test grouping empty job list."""
        result = manager._group_jobs_by_status([])
        assert result == {}
