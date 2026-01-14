"""Module tests for OnboardingManager"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch, MagicMock
from melting.core.onboarding_manager import OnboardingManager
from melting.core.dao.models import User
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
    SystemOperationException,
)


def create_mock_user(
    user_id: str = "user-123",
    username: str = "testuser",
    email: str = "test@example.com",
    is_admin: bool = False,
    is_active: bool = True,
) -> User:
    """Create a mock User object for testing"""
    return User(
        id=user_id,
        username=username,
        email=email,
        password_hash="hashed_password",
        is_admin=is_admin,
        is_active=is_active,
        must_change_password=False,
        failed_login_attempts=0,
        locked_until=None,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        last_login=None,
    )


def create_mock_application(
    app_id: str = "app-123",
    email: str = "applicant@example.com",
    name: str = "Test Applicant",
    status: str = "pending",
    reviewed_at=None,
    reviewed_by=None,
):
    """Create a mock application dict"""
    return {
        "id": app_id,
        "email": email,
        "name": name,
        "linkedin_url": None,
        "job_search_stage": "actively_interviewing",
        "urgency": "asap",
        "current_status": "employed",
        "referral_source": None,
        "additional_info": None,
        "status": status,
        "reviewed_at": reviewed_at,
        "reviewed_by": reviewed_by,
        "admin_notes": None,
        "ip_address": None,
        "created_at": datetime.now(),
    }


class TestOnboardingManagerSubmit:
    """Test application submission"""

    @pytest.mark.asyncio
    async def test_submit_application_success(self):
        """Test successful application submission"""
        manager = OnboardingManager()

        mock_app = create_mock_application()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao:
            mock_apps_dao.exists_by_email = AsyncMock(return_value=False)
            mock_apps_dao.create = AsyncMock(return_value=mock_app)
            mock_users_dao.get_by_email = AsyncMock(return_value=None)

            result = await manager.submit_application(
                email="applicant@example.com",
                name="Test Applicant",
                job_search_stage="actively_interviewing",
                urgency="asap",
                current_status="employed"
            )

            assert "application_id" in result
            mock_apps_dao.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_submit_application_duplicate_email(self):
        """Test rejection of duplicate email"""
        manager = OnboardingManager()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.exists_by_email = AsyncMock(return_value=True)

            with pytest.raises(ValidationException, match="already exists"):
                await manager.submit_application(
                    email="existing@example.com",
                    name="Test",
                    job_search_stage="actively_interviewing",
                    urgency="asap",
                    current_status="employed"
                )

    @pytest.mark.asyncio
    async def test_submit_application_user_already_exists(self):
        """Test rejection when user account already exists"""
        manager = OnboardingManager()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao:
            mock_apps_dao.exists_by_email = AsyncMock(return_value=False)
            mock_users_dao.get_by_email = AsyncMock(return_value=create_mock_user())

            with pytest.raises(ValidationException, match="account with this email"):
                await manager.submit_application(
                    email="existing@example.com",
                    name="Test",
                    job_search_stage="actively_interviewing",
                    urgency="asap",
                    current_status="employed"
                )

    @pytest.mark.asyncio
    async def test_submit_application_invalid_email(self):
        """Test rejection of invalid email format"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException, match="Invalid email"):
            await manager.submit_application(
                email="not-an-email",
                name="Test",
                job_search_stage="actively_interviewing",
                urgency="asap",
                current_status="employed"
            )

    @pytest.mark.asyncio
    async def test_submit_application_invalid_linkedin(self):
        """Test rejection of invalid LinkedIn URL"""
        manager = OnboardingManager()

        with patch("melting.core.onboarding_manager.users_dao") as mock_users_dao:
            mock_users_dao.application_exists_by_email = AsyncMock(return_value=False)
            mock_users_dao.get_by_email = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="LinkedIn URL"):
                await manager.submit_application(
                    email="test@example.com",
                    name="Test",
                    job_search_stage="actively_interviewing",
                    urgency="asap",
                    current_status="employed",
                    linkedin_url="https://facebook.com/user"
                )

    @pytest.mark.asyncio
    async def test_submit_application_invalid_mc_field(self):
        """Test rejection of invalid multiple choice field"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException, match="Invalid job_search_stage"):
            await manager.submit_application(
                email="test@example.com",
                name="Test",
                job_search_stage="invalid_stage",
                urgency="asap",
                current_status="employed"
            )

    @pytest.mark.asyncio
    async def test_submit_application_text_too_long(self):
        """Test rejection of optional text exceeding max length"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException, match="2000 characters"):
            await manager.submit_application(
                email="test@example.com",
                name="Test",
                job_search_stage="actively_interviewing",
                urgency="asap",
                current_status="employed",
                additional_info="x" * 2001  # Too long
            )

    @pytest.mark.asyncio
    async def test_submit_application_name_required(self):
        """Test rejection of empty name"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException, match="Name is required"):
            await manager.submit_application(
                email="test@example.com",
                name="",
                job_search_stage="actively_interviewing",
                urgency="asap",
                current_status="employed"
            )


class TestOnboardingManagerGetApplications:
    """Test listing applications"""

    @pytest.mark.asyncio
    async def test_get_applications_success(self):
        """Test successful listing"""
        manager = OnboardingManager()

        mock_apps = [
            create_mock_application("app-1", "one@example.com"),
            create_mock_application("app-2", "two@example.com"),
        ]

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.get_all = AsyncMock(return_value=mock_apps)
            mock_apps_dao.get_count = AsyncMock(return_value=2)

            result = await manager.get_applications()

            assert len(result["applications"]) == 2
            assert result["total"] == 2

    @pytest.mark.asyncio
    async def test_get_applications_with_status_filter(self):
        """Test filtering by status"""
        manager = OnboardingManager()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.get_all = AsyncMock(return_value=[])
            mock_apps_dao.get_count = AsyncMock(return_value=0)

            await manager.get_applications(status="pending")

            mock_apps_dao.get_all.assert_called_with(status="pending", limit=100, offset=0)

    @pytest.mark.asyncio
    async def test_get_applications_invalid_status(self):
        """Test rejection of invalid status filter"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException, match="Invalid status"):
            await manager.get_applications(status="invalid")


class TestOnboardingManagerApprove:
    """Test application approval flow"""

    @pytest.mark.asyncio
    async def test_approve_application_success(self):
        """Test successful approval"""
        manager = OnboardingManager()

        mock_app = create_mock_application()
        mock_user = create_mock_user("new-user-123", "applicant@example.com")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao, \
             patch("melting.core.onboarding_manager.OnboardingManager._send_invite_email") as mock_send:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_apps_dao.update_status = AsyncMock(return_value={**mock_app, "status": "approved"})
            mock_users_dao.get_by_email = AsyncMock(return_value=None)
            mock_users_dao.create_with_temp_password = AsyncMock(return_value=mock_user)
            mock_send.return_value = None

            result = await manager.approve_application("app-123", "admin-456")

            assert "user_id" in result
            assert "temp_password" in result
            assert len(result["temp_password"]) == 16  # Default length
            mock_users_dao.create_with_temp_password.assert_called_once()
            mock_apps_dao.update_status.assert_called_once()
            mock_send.assert_called_once()

    @pytest.mark.asyncio
    async def test_approve_application_not_found(self):
        """Test approval of non-existent application"""
        manager = OnboardingManager()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Application not found"):
                await manager.approve_application("nonexistent", "admin-123")

    @pytest.mark.asyncio
    async def test_approve_application_already_approved(self):
        """Test approval of already approved application"""
        manager = OnboardingManager()

        mock_app = create_mock_application(status="approved")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)

            with pytest.raises(ValidationException, match="already processed"):
                await manager.approve_application("app-123", "admin-456")

    @pytest.mark.asyncio
    async def test_approve_application_user_exists(self):
        """Test approval when user account already exists"""
        manager = OnboardingManager()

        mock_app = create_mock_application()
        mock_user = create_mock_user()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_users_dao.get_by_email = AsyncMock(return_value=mock_user)

            with pytest.raises(ValidationException, match="User with this email already exists"):
                await manager.approve_application("app-123", "admin-456")

    @pytest.mark.asyncio
    async def test_approve_application_email_fails_rollback(self):
        """Test rollback when email sending fails"""
        manager = OnboardingManager()

        mock_app = create_mock_application()
        mock_user = create_mock_user("new-user-123")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao, \
             patch("melting.core.onboarding_manager.OnboardingManager._send_invite_email") as mock_send:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_apps_dao.update_status = AsyncMock()
            mock_users_dao.get_by_email = AsyncMock(return_value=None)
            mock_users_dao.create_with_temp_password = AsyncMock(return_value=mock_user)
            mock_users_dao.delete = AsyncMock()
            mock_send.side_effect = Exception("Email failed")

            with pytest.raises(SystemOperationException, match="Failed to send invite"):
                await manager.approve_application("app-123", "admin-456")

            # Verify rollback happened
            mock_users_dao.delete.assert_called_once_with("new-user-123")

    @pytest.mark.asyncio
    async def test_approve_waitlisted_application(self):
        """Test approving a previously waitlisted application"""
        manager = OnboardingManager()

        mock_app = create_mock_application(status="waitlisted")
        mock_user = create_mock_user("new-user-123")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao, \
             patch("melting.core.onboarding_manager.OnboardingManager._send_invite_email") as mock_send:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_apps_dao.update_status = AsyncMock(return_value={**mock_app, "status": "approved"})
            mock_users_dao.get_by_email = AsyncMock(return_value=None)
            mock_users_dao.create_with_temp_password = AsyncMock(return_value=mock_user)
            mock_send.return_value = None

            result = await manager.approve_application("app-123", "admin-456")

            assert "user_id" in result


class TestOnboardingManagerWaitlist:
    """Test application waitlist flow"""

    @pytest.mark.asyncio
    async def test_waitlist_application_success(self):
        """Test successful waitlisting"""
        manager = OnboardingManager()

        mock_app = create_mock_application()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.OnboardingManager._send_waitlist_email") as mock_send:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_apps_dao.update_status = AsyncMock(return_value={**mock_app, "status": "waitlisted"})
            mock_send.return_value = None

            result = await manager.waitlist_application("app-123", "admin-456")

            assert result["status"] == "waitlisted"
            mock_send.assert_called_once()

    @pytest.mark.asyncio
    async def test_waitlist_application_not_found(self):
        """Test waitlisting non-existent application"""
        manager = OnboardingManager()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Application not found"):
                await manager.waitlist_application("nonexistent", "admin-123")

    @pytest.mark.asyncio
    async def test_waitlist_approved_application(self):
        """Test cannot waitlist approved application"""
        manager = OnboardingManager()

        mock_app = create_mock_application(status="approved")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)

            with pytest.raises(ValidationException, match="Cannot waitlist an approved"):
                await manager.waitlist_application("app-123", "admin-456")

    @pytest.mark.asyncio
    async def test_waitlist_email_fails(self):
        """Test error when waitlist email fails"""
        manager = OnboardingManager()

        mock_app = create_mock_application()

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.OnboardingManager._send_waitlist_email") as mock_send:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_send.side_effect = Exception("Email failed")

            with pytest.raises(SystemOperationException, match="Failed to send waitlist"):
                await manager.waitlist_application("app-123", "admin-456")


class TestOnboardingManagerResendInvite:
    """Test resend invite flow"""

    @pytest.mark.asyncio
    async def test_resend_invite_success(self):
        """Test successful invite resend"""
        manager = OnboardingManager()

        mock_app = create_mock_application(status="approved")
        mock_user = create_mock_user("user-123", email="applicant@example.com")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao, \
             patch("melting.core.onboarding_manager.OnboardingManager._send_invite_email") as mock_send:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_users_dao.get_by_email = AsyncMock(return_value=mock_user)
            mock_users_dao.update_temp_password = AsyncMock()
            mock_send.return_value = None

            result = await manager.resend_invite("app-123", "admin-456")

            assert result["success"] is True
            mock_users_dao.update_temp_password.assert_called_once()
            mock_send.assert_called_once()

    @pytest.mark.asyncio
    async def test_resend_invite_not_approved(self):
        """Test cannot resend for non-approved application"""
        manager = OnboardingManager()

        mock_app = create_mock_application(status="pending")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)

            with pytest.raises(ValidationException, match="only resend invite for approved"):
                await manager.resend_invite("app-123", "admin-456")

    @pytest.mark.asyncio
    async def test_resend_invite_user_not_found(self):
        """Test error when user not found"""
        manager = OnboardingManager()

        mock_app = create_mock_application(status="approved")

        with patch("melting.core.onboarding_manager.applications_dao") as mock_apps_dao, \
             patch("melting.core.onboarding_manager.users_dao") as mock_users_dao:
            mock_apps_dao.get_by_id = AsyncMock(return_value=mock_app)
            mock_users_dao.get_by_email = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="User not found"):
                await manager.resend_invite("app-123", "admin-456")


class TestOnboardingManagerNotifications:
    """Test admin notification functionality"""

    @pytest.mark.asyncio
    async def test_notify_admins_new_application(self):
        """Test notifying admins of new application"""
        manager = OnboardingManager()

        mock_admins = [
            create_mock_user("admin-1", "admin1", is_admin=True),
            create_mock_user("admin-2", "admin2", is_admin=True),
        ]

        with patch("melting.core.onboarding_manager.users_dao") as mock_users_dao, \
             patch("melting.core.onboarding_manager.notifications_dao") as mock_notif_dao:
            mock_users_dao.get_admin_users = AsyncMock(return_value=mock_admins)
            mock_notif_dao.create = AsyncMock()

            await manager.notify_admins_new_application(
                "app-123",
                "Test Applicant",
                "test@example.com"
            )

            # Should create notification for each admin
            assert mock_notif_dao.create.call_count == 2


class TestOnboardingManagerProfileCompletion:
    """Test profile completion flow"""

    @pytest.mark.asyncio
    async def test_complete_profile_success(self):
        """Test successful profile completion"""
        manager = OnboardingManager()

        mock_user = create_mock_user("user-123")

        with patch("melting.core.onboarding_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_dao.update_password_and_clear_temp = AsyncMock()
            mock_dao.update_user_info = AsyncMock()

            # Password must meet strength requirements: 12+ chars, uppercase, lowercase, digit, special
            result = await manager.complete_profile(
                user_id="user-123",
                new_password="SecurePass12!",
                phone_number="+1 555-123-4567"
            )

            assert result["status"] == "success"
            mock_dao.update_password_and_clear_temp.assert_called_once()
            mock_dao.update_user_info.assert_called_once()

    @pytest.mark.asyncio
    async def test_complete_profile_weak_password(self):
        """Test rejection of weak password"""
        manager = OnboardingManager()

        mock_user = create_mock_user("user-123")

        with patch("melting.core.onboarding_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)

            # Missing uppercase (but 12+ chars)
            with pytest.raises(ValidationException, match="uppercase"):
                await manager.complete_profile(
                    user_id="user-123",
                    new_password="securepass12!"
                )

    @pytest.mark.asyncio
    async def test_complete_profile_password_too_short(self):
        """Test rejection of short password - must be at least 12 characters"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException, match="at least 12 characters"):
            await manager.complete_profile(
                user_id="user-123",
                new_password="Short1!"
            )

    @pytest.mark.asyncio
    async def test_complete_profile_password_no_number(self):
        """Test rejection of password without number"""
        manager = OnboardingManager()

        mock_user = create_mock_user("user-123")

        with patch("melting.core.onboarding_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)

            # 12+ chars but no number
            with pytest.raises(ValidationException, match="number"):
                await manager.complete_profile(
                    user_id="user-123",
                    new_password="SecurePasswd!"
                )

    @pytest.mark.asyncio
    async def test_complete_profile_password_no_special(self):
        """Test rejection of password without special character"""
        manager = OnboardingManager()

        mock_user = create_mock_user("user-123")

        with patch("melting.core.onboarding_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_user)

            # 12+ chars but no special character
            with pytest.raises(ValidationException, match="special character"):
                await manager.complete_profile(
                    user_id="user-123",
                    new_password="SecurePass123"
                )

    @pytest.mark.asyncio
    async def test_complete_profile_user_not_found(self):
        """Test profile completion for non-existent user"""
        manager = OnboardingManager()

        with patch("melting.core.onboarding_manager.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="User not found"):
                await manager.complete_profile(
                    user_id="nonexistent",
                    new_password="SecurePass1!"
                )


class TestOnboardingManagerValidation:
    """Test validation helper methods"""

    def test_validate_email_valid(self):
        """Test valid email passes"""
        manager = OnboardingManager()
        # Should not raise
        manager._validate_email("test@example.com")
        manager._validate_email("user.name+tag@example.co.uk")

    def test_validate_email_invalid(self):
        """Test invalid email fails"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException):
            manager._validate_email("not-an-email")

        with pytest.raises(ValidationException):
            manager._validate_email("")

        with pytest.raises(ValidationException):
            manager._validate_email("   ")

    def test_validate_linkedin_url_valid(self):
        """Test valid LinkedIn URLs pass"""
        manager = OnboardingManager()
        # Should not raise
        manager._validate_linkedin_url("https://linkedin.com/in/johndoe")
        manager._validate_linkedin_url("https://www.linkedin.com/in/jane-doe")
        manager._validate_linkedin_url("http://linkedin.com/in/user123")

    def test_validate_linkedin_url_invalid(self):
        """Test invalid LinkedIn URLs fail"""
        manager = OnboardingManager()

        with pytest.raises(ValidationException):
            manager._validate_linkedin_url("https://facebook.com/user")

        with pytest.raises(ValidationException):
            manager._validate_linkedin_url("https://linkedin.com/company/test")

        with pytest.raises(ValidationException):
            manager._validate_linkedin_url("linkedin.com/in/user")

    def test_validate_mc_field_valid(self):
        """Test valid multiple choice field values pass"""
        manager = OnboardingManager()
        from melting.core.onboarding_manager import VALID_JOB_SEARCH_STAGES

        # Should not raise
        manager._validate_mc_field("job_search_stage", "actively_interviewing", VALID_JOB_SEARCH_STAGES)
        manager._validate_mc_field("job_search_stage", "just_exploring", VALID_JOB_SEARCH_STAGES)

    def test_validate_mc_field_invalid(self):
        """Test invalid multiple choice field values fail"""
        manager = OnboardingManager()
        from melting.core.onboarding_manager import VALID_JOB_SEARCH_STAGES

        with pytest.raises(ValidationException, match="Invalid job_search_stage"):
            manager._validate_mc_field("job_search_stage", "invalid_value", VALID_JOB_SEARCH_STAGES)

        with pytest.raises(ValidationException, match="required"):
            manager._validate_mc_field("job_search_stage", "", VALID_JOB_SEARCH_STAGES)

    def test_generate_temp_password(self):
        """Test temp password generation"""
        manager = OnboardingManager()

        password1 = manager._generate_temp_password()
        password2 = manager._generate_temp_password()

        # Should be 16 characters
        assert len(password1) == 16
        assert len(password2) == 16

        # Should be different
        assert password1 != password2

        # Should be alphanumeric
        assert password1.isalnum()
        assert password2.isalnum()
