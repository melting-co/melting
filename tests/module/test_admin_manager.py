"""Module tests for AdminManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock
from melting.core.admin.admin_manager import AdminManager
from melting.core.dao.models import User
from melting.core.exceptions import ResourceNotFoundException, ValidationException


def create_mock_user(
    user_id: str = "user-123",
    username: str = "testuser",
    email: str = "test@example.com",
    is_admin: bool = False,
    is_active: bool = True,
    must_change_password: bool = False,
    failed_login_attempts: int = 0,
    locked_until=None,
    created_at=None,
    updated_at=None,
    last_login=None,
) -> User:
    """Create a mock User object for testing"""
    return User(
        id=user_id,
        username=username,
        email=email,
        password_hash="hashed_password",
        is_admin=is_admin,
        is_active=is_active,
        must_change_password=must_change_password,
        failed_login_attempts=failed_login_attempts,
        locked_until=locked_until,
        created_at=created_at or datetime.now(),
        updated_at=updated_at or datetime.now(),
        last_login=last_login,
    )


class TestAdminManagerGetAllUsers:
    """Test get_all_users functionality"""

    @pytest.mark.asyncio
    async def test_get_all_users_success(self):
        """Test listing all users"""
        manager = AdminManager()

        mock_users = [
            create_mock_user("user-1", "alice", "alice@example.com", is_admin=True),
            create_mock_user("user-2", "bob", "bob@example.com", is_admin=False),
            create_mock_user("user-3", "carol", "carol@example.com", is_active=False),
        ]

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_all_users = AsyncMock(return_value=mock_users)

            result = await manager.get_all_users()

            assert len(result) == 3
            assert result[0]["username"] == "alice"
            assert result[0]["is_admin"] is True
            assert result[1]["username"] == "bob"
            assert result[1]["is_admin"] is False
            assert result[2]["is_active"] is False

            # Verify password hashes are not returned
            for user in result:
                assert "password_hash" not in user

    @pytest.mark.asyncio
    async def test_get_all_users_empty(self):
        """Test listing users when none exist"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_all_users = AsyncMock(return_value=[])

            result = await manager.get_all_users()

            assert result == []


class TestAdminManagerGetUserDetails:
    """Test get_user_details functionality"""

    @pytest.mark.asyncio
    async def test_get_user_details_success(self):
        """Test getting detailed user info"""
        manager = AdminManager()

        mock_user = create_mock_user(
            "user-123",
            "testuser",
            "test@example.com",
            is_admin=True,
            must_change_password=True,
            failed_login_attempts=3,
        )

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)

            result = await manager.get_user_details("user-123")

            assert result["id"] == "user-123"
            assert result["username"] == "testuser"
            assert result["email"] == "test@example.com"
            assert result["is_admin"] is True
            assert result["must_change_password"] is True
            assert result["failed_login_attempts"] == 3
            assert "password_hash" not in result

    @pytest.mark.asyncio
    async def test_get_user_details_not_found(self):
        """Test getting details for non-existent user"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="User not found"):
                await manager.get_user_details("nonexistent-user")


class TestAdminManagerUpdateUser:
    """Test update_user functionality"""

    @pytest.mark.asyncio
    async def test_update_user_success(self):
        """Test updating user fields"""
        manager = AdminManager()

        mock_user = create_mock_user("user-123", "bob", "bob@example.com")
        updated_user = create_mock_user("user-123", "bob", "bob@example.com", is_admin=True)

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(side_effect=[mock_user, updated_user])
            mock_dao.set_admin_status = AsyncMock()

            result = await manager.update_user(
                user_id="user-123",
                admin_user_id="admin-456",
                data={"is_admin": True}
            )

            assert result["is_admin"] is True
            # is_admin is now handled by dedicated set_admin_status method
            mock_dao.set_admin_status.assert_called_once_with("user-123", True)

    @pytest.mark.asyncio
    async def test_update_user_deactivate(self):
        """Test deactivating a user"""
        manager = AdminManager()

        mock_user = create_mock_user("user-123", is_active=True)
        updated_user = create_mock_user("user-123", is_active=False)

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(side_effect=[mock_user, updated_user])
            mock_dao.update = AsyncMock(return_value=updated_user)

            result = await manager.update_user(
                user_id="user-123",
                admin_user_id="admin-456",
                data={"is_active": False}
            )

            assert result["is_active"] is False

    @pytest.mark.asyncio
    async def test_update_user_cannot_demote_self(self):
        """Test that admin cannot remove their own admin access"""
        manager = AdminManager()

        mock_user = create_mock_user("admin-123", is_admin=True)

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)

            with pytest.raises(ValidationException, match="Cannot remove your own admin access"):
                await manager.update_user(
                    user_id="admin-123",
                    admin_user_id="admin-123",  # Same user
                    data={"is_admin": False}
                )

    @pytest.mark.asyncio
    async def test_update_user_not_found(self):
        """Test updating non-existent user"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="User not found"):
                await manager.update_user(
                    user_id="nonexistent",
                    admin_user_id="admin-123",
                    data={"is_admin": True}
                )

    @pytest.mark.asyncio
    async def test_update_user_no_valid_fields(self):
        """Test updating with no valid fields"""
        manager = AdminManager()

        mock_user = create_mock_user("user-123")

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)

            with pytest.raises(ValidationException, match="No valid fields to update"):
                await manager.update_user(
                    user_id="user-123",
                    admin_user_id="admin-456",
                    data={"invalid_field": "value"}
                )

    @pytest.mark.asyncio
    async def test_update_user_filters_disallowed_fields(self):
        """Test that only allowed fields are updated"""
        manager = AdminManager()

        mock_user = create_mock_user("user-123")
        updated_user = create_mock_user("user-123", is_active=False)

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(side_effect=[mock_user, updated_user])
            mock_dao.update = AsyncMock(return_value=updated_user)

            await manager.update_user(
                user_id="user-123",
                admin_user_id="admin-456",
                data={
                    "is_active": False,
                    "password_hash": "should_be_ignored",  # Not allowed
                    "email": "newemail@example.com",  # Not allowed
                }
            )

            # Only is_active should be passed to update
            mock_dao.update.assert_called_once_with("user-123", {"is_active": False})


class TestAdminManagerResetPassword:
    """Test reset_user_password functionality"""

    @pytest.mark.asyncio
    async def test_reset_password_success(self):
        """Test successful password reset"""
        manager = AdminManager()

        mock_user = create_mock_user("user-123", "bob", "bob@example.com")

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_dao.update = AsyncMock()
            mock_dao.reset_failed_login = AsyncMock()

            result = await manager.reset_user_password(
                user_id="user-123",
                admin_user_id="admin-456"
            )

            assert "temporary_password" in result
            assert len(result["temporary_password"]) > 0
            assert "message" in result

            # Verify update was called with must_change_password=True
            update_call = mock_dao.update.call_args
            assert update_call[0][0] == "user-123"
            assert update_call[0][1]["must_change_password"] is True
            assert "password_hash" in update_call[0][1]

            # Verify failed login attempts were reset
            mock_dao.reset_failed_login.assert_called_once_with("user-123")

    @pytest.mark.asyncio
    async def test_reset_password_user_not_found(self):
        """Test password reset for non-existent user"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="User not found"):
                await manager.reset_user_password(
                    user_id="nonexistent",
                    admin_user_id="admin-123"
                )


class TestAdminManagerDeleteUser:
    """Test delete_user functionality"""

    @pytest.mark.asyncio
    async def test_delete_user_success(self):
        """Test successful user deletion"""
        manager = AdminManager()

        mock_user = create_mock_user("user-123", "bob", "bob@example.com")

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_dao.delete = AsyncMock(return_value=True)

            result = await manager.delete_user(
                user_id="user-123",
                admin_user_id="admin-456"
            )

            assert "message" in result
            assert "bob" in result["message"]
            mock_dao.delete.assert_called_once_with("user-123")

    @pytest.mark.asyncio
    async def test_delete_user_cannot_delete_self(self):
        """Test that admin cannot delete themselves"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            with pytest.raises(ValidationException, match="Cannot delete your own account"):
                await manager.delete_user(
                    user_id="admin-123",
                    admin_user_id="admin-123"  # Same user
                )

            # DAO should not be called
            mock_dao.get_by_id.assert_not_called()
            mock_dao.delete.assert_not_called()

    @pytest.mark.asyncio
    async def test_delete_user_not_found(self):
        """Test deleting non-existent user"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="User not found"):
                await manager.delete_user(
                    user_id="nonexistent",
                    admin_user_id="admin-123"
                )

    @pytest.mark.asyncio
    async def test_delete_user_delete_fails(self):
        """Test when delete operation fails"""
        manager = AdminManager()

        mock_user = create_mock_user("user-123", "bob")

        with patch("melting.core.admin.admin_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_dao.delete = AsyncMock(return_value=False)  # Delete fails

            with pytest.raises(ResourceNotFoundException, match="already deleted"):
                await manager.delete_user(
                    user_id="user-123",
                    admin_user_id="admin-456"
                )


class TestAdminManagerUsageStats:
    """Test usage stats functionality"""

    @pytest.mark.asyncio
    @patch.dict("os.environ", {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"})
    async def test_get_platform_usage_stats_success(self):
        """Test getting platform-wide usage stats"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.api_usage_dao") as mock_dao, \
             patch("melting.core.usage_tracking.apollo_usage_tracker.apollo_usage_tracker") as mock_apollo, \
             patch("melting.core.usage_tracking.llm_usage_tracker.llm_usage_tracker") as mock_llm:

            # Mock DAO response
            mock_dao.get_platform_usage_summary = AsyncMock(return_value={
                "apollo": {"units_used": 500, "request_count": 50, "user_count": 5},
                "gmail": {"units_used": 200, "request_count": 200, "user_count": 3},
                "openai": {"units_used": 50000, "request_count": 100, "user_count": 8}
            })

            # Mock Apollo tracker
            mock_apollo.get_total_usage = AsyncMock(return_value={
                "units_used": 500, "request_count": 50
            })
            mock_apollo.monthly_limit = 1000

            # Mock LLM tracker
            mock_llm.get_total_usage = AsyncMock(return_value={
                "units_used": 50000, "request_count": 100
            })
            mock_llm.daily_limit = 100000

            result = await manager.get_platform_usage_stats()

            # Verify Apollo section
            assert result["apollo"]["units_used"] == 500
            assert result["apollo"]["request_count"] == 50
            assert result["apollo"]["user_count"] == 5
            assert result["apollo"]["quota"]["limit"] == 1000
            assert result["apollo"]["quota"]["remaining"] == 500

            # Verify Gmail section (no quota)
            assert result["gmail"]["units_used"] == 200
            assert result["gmail"]["quota"] is None

            # Verify OpenAI section
            assert result["openai"]["units_used"] == 50000
            assert result["openai"]["quota"]["limit"] == 100000
            assert result["openai"]["quota"]["remaining"] == 50000

            # Verify period info
            assert result["period"] == "month"
            assert "period_value" in result

    @pytest.mark.asyncio
    @patch.dict("os.environ", {"APOLLO_MONTHLY_CREDITS": "1000", "APOLLO_PER_USER_CREDITS": "200"})
    async def test_get_platform_usage_stats_with_day_period(self):
        """Test platform usage with day period"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.api_usage_dao") as mock_dao, \
             patch("melting.core.usage_tracking.apollo_usage_tracker.apollo_usage_tracker") as mock_apollo, \
             patch("melting.core.usage_tracking.llm_usage_tracker.llm_usage_tracker") as mock_llm:

            mock_dao.get_platform_usage_summary = AsyncMock(return_value={
                "apollo": {"units_used": 0, "request_count": 0, "user_count": 0},
                "gmail": {"units_used": 0, "request_count": 0, "user_count": 0},
                "openai": {"units_used": 0, "request_count": 0, "user_count": 0}
            })

            mock_apollo.get_total_usage = AsyncMock(return_value={"units_used": 0})
            mock_apollo.monthly_limit = 1000

            mock_llm.get_total_usage = AsyncMock(return_value={"units_used": 0})
            mock_llm.daily_limit = 100000

            result = await manager.get_platform_usage_stats(period='day')

            assert result["period"] == "day"
            # period_value should be in YYYY-MM-DD format
            assert len(result["period_value"]) == 10

    @pytest.mark.asyncio
    async def test_get_usage_by_user_success(self):
        """Test getting per-user usage breakdown"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.api_usage_dao") as mock_dao:
            mock_dao.get_usage_breakdown_by_user = AsyncMock(return_value=[
                {"user_id": "user-1", "username": "alice", "units_used": 150, "request_count": 15},
                {"user_id": "user-2", "username": "bob", "units_used": 100, "request_count": 10},
            ])

            result = await manager.get_usage_by_user("apollo")

            assert result["service_type"] == "apollo"
            assert result["period"] == "month"
            assert "period_value" in result
            assert len(result["users"]) == 2
            assert result["users"][0]["username"] == "alice"
            assert result["users"][0]["units_used"] == 150
            assert result["users"][1]["username"] == "bob"

    @pytest.mark.asyncio
    async def test_get_usage_by_user_empty(self):
        """Test per-user usage when no usage exists"""
        manager = AdminManager()

        with patch("melting.core.admin.admin_manager.api_usage_dao") as mock_dao:
            mock_dao.get_usage_breakdown_by_user = AsyncMock(return_value=[])

            result = await manager.get_usage_by_user("gmail", period='day')

            assert result["service_type"] == "gmail"
            assert result["period"] == "day"
            assert result["users"] == []
