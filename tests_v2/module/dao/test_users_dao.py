"""
Tests for UsersDAO - V2 Schema

Tests user CRUD, authentication, profile, resume, and Gmail operations.
V2 Design: No username (email is identifier), JSONB for resume/profile/gmail.
"""
import pytest
from datetime import datetime, timezone, timedelta

from melting_v2.core.dao.users_dao import users_dao
from melting_v2.core.auth.auth_utils import generate_password_hash


class TestUserCRUD:
    """Tests for basic user CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_user(self, clean_database):
        """Create user with email (V2: no username)."""
        user = await users_dao.create(
            email="newuser@example.com",
            password_hash=generate_password_hash("password123"),
        )

        assert user is not None
        assert user.email == "newuser@example.com"
        assert user.is_active is True
        assert user.is_admin is False
        assert user.id is not None

    @pytest.mark.asyncio
    async def test_get_by_id(self, test_user):
        """Fetch user by UUID."""
        user = await users_dao.get_by_id(test_user.id)

        assert user is not None
        assert user.id == test_user.id

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, clean_database):
        """Non-existent user returns None."""
        user = await users_dao.get_by_id("00000000-0000-0000-0000-000000000000")
        assert user is None

    @pytest.mark.asyncio
    async def test_get_by_email(self, test_user):
        """Fetch user by email (primary identifier in V2)."""
        user = await users_dao.get_by_email("test@example.com")

        assert user is not None
        assert user.id == test_user.id

    @pytest.mark.asyncio
    async def test_get_all_users(self, clean_database):
        """Get all users for admin management."""
        await users_dao.create(
            email="user1@test.com",
            password_hash=generate_password_hash("pass1"),
        )
        await users_dao.create(
            email="user2@test.com",
            password_hash=generate_password_hash("pass2"),
        )

        users = await users_dao.get_all_users()

        assert len(users) == 2

    @pytest.mark.asyncio
    async def test_get_admin_users(self, clean_database):
        """Get only admin users."""
        user1 = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        await users_dao.set_admin_status(user1.id, True)

        await users_dao.create(
            email="regular@test.com",
            password_hash=generate_password_hash("pass"),
        )

        admins = await users_dao.get_admin_users()

        assert len(admins) == 1
        assert admins[0].email == "admin@test.com"

    @pytest.mark.asyncio
    async def test_delete_user(self, clean_database):
        """Delete user by ID."""
        user = await users_dao.create(
            email="todelete@test.com",
            password_hash=generate_password_hash("pass"),
        )

        result = await users_dao.delete(user.id)
        assert result is True

        deleted = await users_dao.get_by_id(user.id)
        assert deleted is None


class TestUserInfo:
    """Tests for user info updates."""

    @pytest.mark.asyncio
    async def test_update_user_info(self, test_user):
        """Update basic user info columns."""
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="John",
            last_name="Doe",
            linkedin_url="https://linkedin.com/in/johndoe",
            github_username="johndoe",
            phone_number="+1-555-123-4567",
        )

        user = await users_dao.get_by_id(test_user.id)

        assert user.first_name == "John"
        assert user.last_name == "Doe"
        assert user.linkedin_url == "https://linkedin.com/in/johndoe"
        assert user.github_username == "johndoe"
        assert user.phone_number == "+1-555-123-4567"

    @pytest.mark.asyncio
    async def test_update_user_info_partial(self, test_user):
        """Update only some fields (others unchanged)."""
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="Jane",
        )

        user = await users_dao.get_by_id(test_user.id)

        assert user.first_name == "Jane"
        # Last name unchanged from fixture
        assert user.last_name == "User"


class TestAuthentication:
    """Tests for authentication-related operations."""

    @pytest.mark.asyncio
    async def test_update_last_login(self, test_user):
        """Set last_login timestamp after successful auth."""
        await users_dao.update_last_login(test_user.id)

        user = await users_dao.get_by_id(test_user.id)

        assert user.last_login is not None

    @pytest.mark.asyncio
    async def test_update_failed_login(self, test_user):
        """Update failed login attempts and lockout."""
        locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)

        await users_dao.update_failed_login(
            user_id=test_user.id,
            failed_attempts=3,
            locked_until=locked_until,
        )

        user = await users_dao.get_by_id(test_user.id)

        assert user.failed_login_attempts == 3
        assert user.locked_until is not None

    @pytest.mark.asyncio
    async def test_reset_failed_login(self, test_user):
        """Clear failed login counter after successful login."""
        # Set failed attempts first
        await users_dao.update_failed_login(
            user_id=test_user.id,
            failed_attempts=5,
            locked_until=datetime.now(timezone.utc) + timedelta(minutes=15),
        )

        # Reset
        await users_dao.reset_failed_login(test_user.id)

        user = await users_dao.get_by_id(test_user.id)

        assert user.failed_login_attempts == 0
        assert user.locked_until is None

    @pytest.mark.asyncio
    async def test_update_password(self, test_user):
        """Update user password and clear must_change_password."""
        new_hash = generate_password_hash("NewPassword123!")

        await users_dao.update_password(test_user.id, new_hash)

        user = await users_dao.get_by_id(test_user.id)

        assert user.password_hash == new_hash
        assert user.must_change_password is False

    @pytest.mark.asyncio
    async def test_set_admin_status(self, test_user):
        """Set user's admin status."""
        await users_dao.set_admin_status(test_user.id, True)

        user = await users_dao.get_by_id(test_user.id)
        assert user.is_admin is True

        await users_dao.set_admin_status(test_user.id, False)

        user = await users_dao.get_by_id(test_user.id)
        assert user.is_admin is False


class TestTempPassword:
    """Tests for temporary password (invite flow)."""

    @pytest.mark.asyncio
    async def test_create_with_temp_password(self, clean_database):
        """Create user with temporary password for invite."""
        expires_at = datetime.now(timezone.utc) + timedelta(hours=24)

        user = await users_dao.create_with_temp_password(
            email="invited@test.com",
            password_hash=generate_password_hash("TempPass123"),
            temp_password_expires_at=expires_at,
        )

        assert user.temp_password_expires_at is not None

    @pytest.mark.asyncio
    async def test_update_password_and_clear_temp(self, clean_database):
        """Update password and clear temp expiry (profile completion)."""
        expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
        user = await users_dao.create_with_temp_password(
            email="invited@test.com",
            password_hash=generate_password_hash("TempPass123"),
            temp_password_expires_at=expires_at,
        )

        new_hash = generate_password_hash("PermanentPass123!")
        await users_dao.update_password_and_clear_temp(user.id, new_hash)

        user = await users_dao.get_by_id(user.id)

        assert user.password_hash == new_hash
        assert user.temp_password_expires_at is None


class TestPasswordReset:
    """Tests for password reset token operations."""

    @pytest.mark.asyncio
    async def test_store_password_reset_token(self, test_user):
        """Store password reset token hash."""
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        token_hash = "hashed_reset_token_123"

        await users_dao.store_password_reset_token(
            user_id=test_user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        user = await users_dao.get_by_id(test_user.id)

        assert user.password_reset_token_hash == token_hash
        assert user.password_reset_token_expires_at is not None

    @pytest.mark.asyncio
    async def test_get_by_reset_token_hash(self, test_user):
        """Look up user by reset token hash."""
        token_hash = "unique_token_hash_456"
        await users_dao.store_password_reset_token(
            user_id=test_user.id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )

        user = await users_dao.get_by_reset_token_hash(token_hash)

        assert user is not None
        assert user.id == test_user.id

    @pytest.mark.asyncio
    async def test_clear_password_reset_token(self, test_user):
        """Clear reset token after use."""
        await users_dao.store_password_reset_token(
            user_id=test_user.id,
            token_hash="token_to_clear",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )

        await users_dao.clear_password_reset_token(test_user.id)

        user = await users_dao.get_by_id(test_user.id)

        assert user.password_reset_token_hash is None
        assert user.password_reset_token_expires_at is None


class TestResume:
    """Tests for resume JSONB operations."""

    @pytest.mark.asyncio
    async def test_update_resume(self, test_user):
        """Update resume stores as JSONB."""
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="users/test/resume_123.pdf",
            gcs_bucket="melting-io-user-data",
            file_name="John_Doe_Resume.pdf",
            size_bytes=125000,
            text="Extracted resume text content...",
        )

        resume = await users_dao.get_resume(test_user.id)

        assert resume is not None
        assert resume["gcs_key"] == "users/test/resume_123.pdf"
        assert resume["file_name"] == "John_Doe_Resume.pdf"
        assert resume["size_bytes"] == 125000
        assert "Extracted resume" in resume["text"]
        assert "uploaded_at" in resume

    @pytest.mark.asyncio
    async def test_get_resume_not_uploaded(self, test_user):
        """Get resume returns None if not uploaded."""
        resume = await users_dao.get_resume(test_user.id)
        assert resume is None

    @pytest.mark.asyncio
    async def test_delete_resume(self, test_user):
        """Delete resume sets to NULL."""
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="users/test/resume.pdf",
            gcs_bucket="bucket",
            file_name="resume.pdf",
            size_bytes=1000,
            text="text",
        )

        await users_dao.delete_resume(test_user.id)

        resume = await users_dao.get_resume(test_user.id)
        assert resume is None


class TestProfile:
    """Tests for profile JSONB operations."""

    @pytest.mark.asyncio
    async def test_update_profile(self, test_user):
        """Update profile with deep merge."""
        # Initial update
        profile = await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "target_titles": ["Software Engineer", "Backend Engineer"],
                "min_salary": 150000,
                "remote_preference": "hybrid",
            },
        )

        assert profile["target_titles"] == ["Software Engineer", "Backend Engineer"]
        assert profile["min_salary"] == 150000

        # Partial update (should merge)
        profile = await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "min_salary": 175000,
                "locations": ["San Francisco", "New York"],
            },
        )

        assert profile["target_titles"] == ["Software Engineer", "Backend Engineer"]  # Preserved
        assert profile["min_salary"] == 175000  # Updated
        assert profile["locations"] == ["San Francisco", "New York"]  # Added

    @pytest.mark.asyncio
    async def test_get_profile(self, test_user):
        """Get profile JSONB."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={"summary": "Experienced engineer"},
        )

        profile = await users_dao.get_profile(test_user.id)

        assert profile is not None
        assert profile["summary"] == "Experienced engineer"

    @pytest.mark.asyncio
    async def test_get_profile_empty(self, test_user):
        """Get profile returns None if not set."""
        profile = await users_dao.get_profile(test_user.id)
        assert profile is None

    @pytest.mark.asyncio
    async def test_replace_profile(self, test_user):
        """Replace entire profile (AI-generated update)."""
        # Set initial profile
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={"old_field": "old_value"},
        )

        # Replace entirely
        await users_dao.replace_profile(
            user_id=test_user.id,
            profile={
                "summary": "New summary",
                "skills": ["Python", "FastAPI"],
            },
        )

        profile = await users_dao.get_profile(test_user.id)

        assert "old_field" not in profile  # Replaced, not merged
        assert profile["summary"] == "New summary"
        assert "Python" in profile["skills"]


class TestGmailCredentials:
    """Tests for Gmail OAuth credential operations."""

    @pytest.mark.asyncio
    async def test_update_gmail_credentials(self, test_user):
        """Store Gmail OAuth credentials as JSONB."""
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"encrypted_access_token",
            refresh_token_encrypted=b"encrypted_refresh_token",
            expires_at=expires_at,
            gmail_email="user@gmail.com",
        )

        creds = await users_dao.get_gmail_credentials(test_user.id)

        assert creds is not None
        assert creds["gmail_email"] == "user@gmail.com"
        assert creds["access_token_encrypted"] == b"encrypted_access_token"
        assert creds["refresh_token_encrypted"] == b"encrypted_refresh_token"

    @pytest.mark.asyncio
    async def test_get_gmail_credentials_not_connected(self, test_user):
        """Get Gmail returns None if not connected."""
        creds = await users_dao.get_gmail_credentials(test_user.id)
        assert creds is None

    @pytest.mark.asyncio
    async def test_update_gmail_access_token(self, test_user):
        """Update only access token after refresh."""
        # Connect Gmail first
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"old_access",
            refresh_token_encrypted=b"refresh_token",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="user@gmail.com",
        )

        # Update access token
        new_expires = datetime.now(timezone.utc) + timedelta(hours=2)
        await users_dao.update_gmail_access_token(
            user_id=test_user.id,
            access_token_encrypted=b"new_access",
            expires_at=new_expires,
        )

        creds = await users_dao.get_gmail_credentials(test_user.id)

        assert creds["access_token_encrypted"] == b"new_access"
        assert creds["refresh_token_encrypted"] == b"refresh_token"  # Unchanged

    @pytest.mark.asyncio
    async def test_clear_gmail_credentials(self, test_user):
        """Clear Gmail credentials (disconnect)."""
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"access",
            refresh_token_encrypted=b"refresh",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="user@gmail.com",
        )

        await users_dao.clear_gmail_credentials(test_user.id)

        creds = await users_dao.get_gmail_credentials(test_user.id)
        assert creds is None

    @pytest.mark.asyncio
    async def test_get_users_with_gmail_connected(self, clean_database):
        """Get all users with Gmail connected for inbox monitoring."""
        user1 = await users_dao.create(
            email="user1@test.com",
            password_hash=generate_password_hash("pass"),
        )
        user2 = await users_dao.create(
            email="user2@test.com",
            password_hash=generate_password_hash("pass"),
        )
        await users_dao.create(
            email="user3@test.com",  # No Gmail
            password_hash=generate_password_hash("pass"),
        )

        # Connect Gmail for user1 and user2
        for user in [user1, user2]:
            await users_dao.update_gmail_credentials(
                user_id=user.id,
                access_token_encrypted=b"access",
                refresh_token_encrypted=b"refresh",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
                gmail_email=f"{user.email.split('@')[0]}@gmail.com",
            )

        users = await users_dao.get_users_with_gmail_connected()

        assert len(users) == 2


class TestUserContext:
    """Tests for user context retrieval."""

    @pytest.mark.asyncio
    async def test_get_user_context(self, test_user):
        """Get full user context for AI features."""
        # Set up user data
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="John",
            last_name="Doe",
            linkedin_url="https://linkedin.com/in/johndoe",
        )
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="key",
            gcs_bucket="bucket",
            file_name="resume.pdf",
            size_bytes=1000,
            text="Experienced engineer...",
        )
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={"summary": "Backend developer"},
        )

        context = await users_dao.get_user_context(test_user.id)

        assert context["first_name"] == "John"
        assert context["last_name"] == "Doe"
        assert context["linkedin_url"] == "https://linkedin.com/in/johndoe"
        assert "Experienced engineer" in context["resume_text"]
        assert context["profile"]["summary"] == "Backend developer"
