"""
Tests for CompanyTrackingDAO - V2 Schema

Tests user-company tracking operations.
V2 Design: Separate tracking table from entity tables.
"""
import pytest

from melting_v2.core.dao.company_tracking_dao import company_tracking_dao


class TestCompanyTrackingCRUD:
    """Tests for basic tracking CRUD operations."""

    @pytest.mark.asyncio
    async def test_track_company(self, test_user, test_company):
        """Test adding company to user's tracking."""
        tracking = await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
            notes="Found through job search",
        )

        assert tracking is not None
        assert tracking.user_id == test_user.id
        assert tracking.company_id == test_company.id
        assert tracking.interest_level == "interested"
        assert tracking.notes == "Found through job search"
        assert tracking.tracked_at is not None

    @pytest.mark.asyncio
    async def test_track_company_upsert(self, test_user, test_company):
        """Test tracking same company twice updates via upsert."""
        # First track
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        # Track again with different interest level
        tracking = await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
            notes="Updated to priority",
        )

        assert tracking.interest_level == "priority"
        assert tracking.notes == "Updated to priority"

    @pytest.mark.asyncio
    async def test_untrack_company(self, test_user, test_company):
        """Test removing company from user's tracking."""
        # Track first
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        # Untrack
        result = await company_tracking_dao.untrack_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert result is True

        # Verify untracked
        tracking = await company_tracking_dao.get_tracked_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )
        assert tracking is None

    @pytest.mark.asyncio
    async def test_untrack_company_not_found(self, test_user):
        """Test untracking non-tracked company returns False."""
        result = await company_tracking_dao.untrack_company(
            user_id=test_user.id,
            company_id="00000000-0000-0000-0000-000000000000",
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_update_tracking(self, test_user, test_company):
        """Test updating tracking fields."""
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        # Update to priority
        tracking = await company_tracking_dao.update_tracking(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
            notes="Updated notes",
        )

        assert tracking is not None
        assert tracking.interest_level == "priority"
        assert tracking.notes == "Updated notes"

    @pytest.mark.asyncio
    async def test_update_tracking_no_fields(self, test_user, test_company):
        """Test update with no fields returns current tracking."""
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        # Update with no fields - should return current
        tracking = await company_tracking_dao.update_tracking(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert tracking is not None
        assert tracking.interest_level == "interested"


class TestCompanyTrackingQueries:
    """Tests for tracking query operations."""

    @pytest.mark.asyncio
    async def test_get_tracked_company(self, test_user, test_company):
        """Test getting single tracking record."""
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        tracking = await company_tracking_dao.get_tracked_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        assert tracking is not None
        assert tracking.interest_level == "interested"

    @pytest.mark.asyncio
    async def test_get_tracked_company_not_found(self, test_user):
        """Test getting non-existent tracking returns None."""
        tracking = await company_tracking_dao.get_tracked_company(
            user_id=test_user.id,
            company_id="00000000-0000-0000-0000-000000000000",
        )

        assert tracking is None

    @pytest.mark.asyncio
    async def test_is_tracking_company(self, test_user, test_company):
        """Test checking if user is tracking company."""
        # Before tracking
        is_tracking = await company_tracking_dao.is_tracking_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )
        assert is_tracking is False

        # After tracking
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )

        is_tracking = await company_tracking_dao.is_tracking_company(
            user_id=test_user.id,
            company_id=test_company.id,
        )
        assert is_tracking is True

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
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=company1.id,
            interest_level="interested",
        )
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=company2.id,
            interest_level="priority",
        )

        # Get all tracked
        companies = await company_tracking_dao.get_tracked_companies(
            user_id=test_user.id,
        )

        assert len(companies) == 2
        # Verify company details are joined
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
        await company_tracking_dao.track_company(
            user_id=test_user.id, company_id=company1.id, interest_level="interested"
        )
        await company_tracking_dao.track_company(
            user_id=test_user.id, company_id=company2.id, interest_level="priority"
        )
        await company_tracking_dao.track_company(
            user_id=test_user.id, company_id=company3.id, interest_level="priority"
        )

        # Filter by priority
        priority_companies = await company_tracking_dao.get_tracked_companies(
            user_id=test_user.id,
            interest_level="priority",
        )

        assert len(priority_companies) == 2
        assert all(c["interest_level"] == "priority" for c in priority_companies)

    @pytest.mark.asyncio
    async def test_get_tracked_companies_count(self, test_user, clean_database):
        """Test getting count by interest level."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Create companies
        company1 = await companies_dao.create({"name": "A", "domain": "a.com"})
        company2 = await companies_dao.create({"name": "B", "domain": "b.com"})
        company3 = await companies_dao.create({"name": "C", "domain": "c.com"})

        # Track with different levels
        await company_tracking_dao.track_company(
            user_id=test_user.id, company_id=company1.id, interest_level="interested"
        )
        await company_tracking_dao.track_company(
            user_id=test_user.id, company_id=company2.id, interest_level="priority"
        )
        await company_tracking_dao.track_company(
            user_id=test_user.id, company_id=company3.id, interest_level="priority"
        )

        counts = await company_tracking_dao.get_tracked_companies_count(
            user_id=test_user.id,
        )

        assert counts["interested"] == 1
        assert counts["priority"] == 2

    @pytest.mark.asyncio
    async def test_get_users_tracking_company(self, test_company, clean_database):
        """Test getting all users tracking a company."""
        from melting_v2.core.dao.users_dao import users_dao
        from melting_v2.core.auth.auth_utils import generate_password_hash

        # Create multiple users
        user1 = await users_dao.create(
            email="user1@test.com",
            password_hash=generate_password_hash("pass1"),
        )
        user2 = await users_dao.create(
            email="user2@test.com",
            password_hash=generate_password_hash("pass2"),
        )
        user3 = await users_dao.create(
            email="user3@test.com",
            password_hash=generate_password_hash("pass3"),
        )

        # Two users track the company
        await company_tracking_dao.track_company(
            user_id=user1.id, company_id=test_company.id
        )
        await company_tracking_dao.track_company(
            user_id=user2.id, company_id=test_company.id
        )

        user_ids = await company_tracking_dao.get_users_tracking_company(
            company_id=test_company.id,
        )

        assert len(user_ids) == 2
        assert str(user1.id) in user_ids
        assert str(user2.id) in user_ids
        assert str(user3.id) not in user_ids

    @pytest.mark.asyncio
    async def test_get_priority_companies(self, test_user, clean_database):
        """Test getting only priority companies."""
        from melting_v2.core.dao.companies_dao import companies_dao

        # Create companies
        company1 = await companies_dao.create({"name": "Priority Co", "domain": "priority.com"})
        company2 = await companies_dao.create({"name": "Regular Co", "domain": "regular.com"})

        # Track with different levels
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=company1.id,
            interest_level="priority",
            notes="Top target",
        )
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=company2.id,
            interest_level="interested",
        )

        priority = await company_tracking_dao.get_priority_companies(
            user_id=test_user.id,
        )

        assert len(priority) == 1
        assert priority[0]["name"] == "Priority Co"


class TestInterestLevelWorkflows:
    """Tests for interest level state transitions."""

    @pytest.mark.asyncio
    async def test_set_priority(self, test_user, test_company):
        """Test setting company as priority."""
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        tracking = await company_tracking_dao.update_tracking(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="priority",
        )

        assert tracking.interest_level == "priority"

    @pytest.mark.asyncio
    async def test_pause_company(self, test_user, test_company):
        """Test pausing tracking on a company."""
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        tracking = await company_tracking_dao.update_tracking(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="paused",
            notes="Taking a break from this company",
        )

        assert tracking.interest_level == "paused"
        assert "break" in tracking.notes

    @pytest.mark.asyncio
    async def test_mark_not_interested(self, test_user, test_company):
        """Test marking company as not interested."""
        await company_tracking_dao.track_company(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="interested",
        )

        tracking = await company_tracking_dao.update_tracking(
            user_id=test_user.id,
            company_id=test_company.id,
            interest_level="not_interested",
            notes="Not a good fit",
        )

        assert tracking.interest_level == "not_interested"
