"""
Tests for UserManager - V2

Tests user profile, resume, Gmail credentials, and preferences operations.
V2 Design: No username (email is identifier), JSONB for resume/profile/gmail.

Mocking Strategy:
- Real DB (users_dao uses test database)
- Mock gcs_client (no real GCS in tests)
- Mock gmail_client (no real Gmail in tests)
"""
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ValidationException, ResourceNotFoundException


# =============================================================================
# FIXTURES
# =============================================================================


@pytest.fixture
def mock_gcs_client():
    """Mock GCS client for resume operations."""
    with patch("melting.core.user_manager.gcs_client") as mock:
        mock.upload_blob = AsyncMock(return_value="users/test-user-id/resume_abc123.pdf")
        mock.delete_blob = AsyncMock(return_value=True)
        # Implementation uses get_signed_url (not generate_signed_url) and it's async
        mock.get_signed_url = AsyncMock(return_value="https://storage.googleapis.com/signed-url")
        mock.bucket_name = "test-bucket"
        yield mock


@pytest.fixture
def mock_gmail_client():
    """Mock Gmail client for credential refresh."""
    with patch("melting.core.user_manager.gmail_client") as mock:
        mock.refresh_access_token = AsyncMock(return_value={
            "access_token": "new_access_token",
            "expires_at": datetime.now(timezone.utc) + timedelta(hours=1),
        })
        yield mock


@pytest.fixture
def mock_encryption():
    """Mock encryption/decryption for Gmail credential tests."""
    with patch("melting.core.user_manager.decrypt_token") as mock_decrypt, \
         patch("melting.core.user_manager.encrypt_token") as mock_encrypt:
        # decrypt_token returns the bytes decoded as string
        mock_decrypt.side_effect = lambda x: x.decode() if isinstance(x, bytes) else x
        # encrypt_token returns the string encoded as bytes
        mock_encrypt.side_effect = lambda x: x.encode() if isinstance(x, str) else x
        yield mock_decrypt, mock_encrypt


@pytest.fixture
def mock_resume_parser():
    """Mock resume parser for text extraction."""
    with patch("melting.core.user_manager.parse_resume_text") as mock:
        mock.return_value = "Extracted resume text with skills and experience..."
        yield mock


@pytest.fixture
def user_manager(mock_gcs_client, mock_gmail_client, mock_resume_parser):
    """UserManager with mocked external services."""
    from melting.core.user_manager import UserManager
    return UserManager()


# =============================================================================
# RESUME OPERATIONS
# =============================================================================


class TestResumeUpload:
    """Tests for resume upload operations."""

    @pytest.mark.asyncio
    async def test_upload_resume_pdf(self, user_manager, test_user, mock_gcs_client, mock_resume_parser):
        """Upload valid PDF resume."""
        file_content = b"%PDF-1.4 fake pdf content"
        filename = "John_Doe_Resume.pdf"

        result = await user_manager.upload_resume(
            user_id=test_user.id,
            file_content=file_content,
            filename=filename,
        )

        assert result.filename == filename
        assert result.size_bytes == len(file_content)
        assert hasattr(result, "extracted_chars")
        assert hasattr(result, "download_url")
        mock_gcs_client.upload_blob.assert_called_once()
        mock_resume_parser.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_resume_docx(self, user_manager, test_user, mock_gcs_client, mock_resume_parser):
        """Upload valid DOCX resume."""
        file_content = b"PK\x03\x04 fake docx content"
        filename = "Resume.docx"

        result = await user_manager.upload_resume(
            user_id=test_user.id,
            file_content=file_content,
            filename=filename,
        )

        assert result.filename == filename
        mock_gcs_client.upload_blob.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_resume_replaces_existing(self, user_manager, test_user, mock_gcs_client, mock_resume_parser):
        """Deletes old resume before uploading new one."""
        # Set up existing resume
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="users/test/old_resume.pdf",
            gcs_bucket="melting-user-data",
            file_name="old_resume.pdf",
            size_bytes=1000,
            text="old text",
        )

        # Upload new resume
        await user_manager.upload_resume(
            user_id=test_user.id,
            file_content=b"%PDF-1.4 new content",
            filename="new_resume.pdf",
        )

        # Old resume should be deleted from GCS
        mock_gcs_client.delete_blob.assert_called_once_with("users/test/old_resume.pdf")

    @pytest.mark.asyncio
    async def test_upload_resume_invalid_type(self, user_manager, test_user):
        """Reject non-PDF/DOCX files."""
        with pytest.raises(ValidationException) as exc_info:
            await user_manager.upload_resume(
                user_id=test_user.id,
                file_content=b"plain text content",
                filename="resume.txt",
            )

        assert "PDF or DOCX" in str(exc_info.value)


class TestResumeRetrieval:
    """Tests for resume info retrieval."""

    @pytest.mark.asyncio
    async def test_get_resume_info_exists(self, user_manager, test_user, mock_gcs_client):
        """Get resume metadata when resume exists."""
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="users/test/resume.pdf",
            gcs_bucket="melting-user-data",
            file_name="My_Resume.pdf",
            size_bytes=125000,
            text="Resume content",
        )

        result = await user_manager.get_resume_info(test_user.id)

        assert result is not None
        assert result.file_name == "My_Resume.pdf"
        assert result.size_bytes == 125000
        assert hasattr(result, "uploaded_at")
        assert hasattr(result, "download_url")

    @pytest.mark.asyncio
    async def test_get_resume_info_no_resume(self, user_manager, test_user):
        """Get resume when none uploaded returns None."""
        result = await user_manager.get_resume_info(test_user.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_resume(self, user_manager, test_user, mock_gcs_client):
        """Delete existing resume."""
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="users/test/resume.pdf",
            gcs_bucket="melting-user-data",
            file_name="resume.pdf",
            size_bytes=1000,
            text="text",
        )

        await user_manager.delete_resume(test_user.id)

        mock_gcs_client.delete_blob.assert_called_once()
        resume = await users_dao.get_resume(test_user.id)
        assert resume is None


# =============================================================================
# PROFILE OPERATIONS
# =============================================================================


class TestProfileOperations:
    """Tests for profile management."""

    @pytest.mark.asyncio
    async def test_get_profile_exists(self, user_manager, test_user):
        """Get existing profile."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "summary": "Experienced backend engineer",
                "skills": ["Python", "FastAPI"],
            },
        )

        result = await user_manager.get_profile(test_user.id)

        assert result is not None
        assert result["summary"] == "Experienced backend engineer"
        assert "Python" in result["skills"]

    @pytest.mark.asyncio
    async def test_get_profile_none(self, user_manager, test_user):
        """Get profile when none exists returns None."""
        result = await user_manager.get_profile(test_user.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_update_profile_partial(self, user_manager, test_user):
        """Merge update to existing profile preserves other fields."""
        # Set initial profile
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "summary": "Original summary",
                "target_roles": ["Engineer"],
            },
        )

        # Partial update
        result = await user_manager.update_profile(
            user_id=test_user.id,
            updates={"salary_min": 150000},
        )

        assert result["summary"] == "Original summary"  # Preserved
        assert result["target_roles"] == ["Engineer"]  # Preserved
        assert result["salary_min"] == 150000  # Added

    @pytest.mark.asyncio
    async def test_update_profile_sets_timestamp(self, user_manager, test_user):
        """Update sets last_edited_at timestamp."""
        result = await user_manager.update_profile(
            user_id=test_user.id,
            updates={"summary": "New summary"},
        )

        assert "last_edited_at" in result

    @pytest.mark.asyncio
    async def test_replace_profile(self, user_manager, test_user):
        """Full profile replacement for AI-generated profiles."""
        # Set initial profile
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={"old_field": "old_value"},
        )

        # Replace entirely
        new_profile = {
            "summary": "AI-generated summary",
            "skills": ["Python", "ML"],
            "goals": ["Lead engineer role"],
        }
        await user_manager.replace_profile(test_user.id, new_profile)

        result = await user_manager.get_profile(test_user.id)

        assert "old_field" not in result  # Replaced, not merged
        assert result["summary"] == "AI-generated summary"


# =============================================================================
# GMAIL CREDENTIALS
# =============================================================================


class TestGmailCredentials:
    """Tests for Gmail OAuth credential management."""

    @pytest.mark.asyncio
    async def test_get_gmail_credentials_connected(self, user_manager, test_user):
        """Get credentials when Gmail is connected."""
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"encrypted_access",
            refresh_token_encrypted=b"encrypted_refresh",
            expires_at=expires_at,
            gmail_email="user@gmail.com",
        )

        result = await user_manager.get_gmail_credentials(test_user.id)

        assert result is not None
        assert result.gmail_email == "user@gmail.com"

    @pytest.mark.asyncio
    async def test_get_gmail_credentials_not_connected(self, user_manager, test_user):
        """Get credentials when Gmail not connected returns None."""
        result = await user_manager.get_gmail_credentials(test_user.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_get_valid_gmail_credentials_fresh(self, user_manager, test_user, mock_gmail_client, mock_encryption):
        """Get credentials when token is still valid (no refresh needed)."""
        # Token expires in 1 hour (still valid)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"valid_access_token",
            refresh_token_encrypted=b"refresh_token",
            expires_at=expires_at,
            gmail_email="user@gmail.com",
        )

        access_token, email = await user_manager.get_valid_gmail_credentials(test_user.id)

        assert access_token == "valid_access_token"
        assert email == "user@gmail.com"
        mock_gmail_client.refresh_access_token.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_valid_gmail_credentials_refresh(self, user_manager, test_user, mock_gmail_client, mock_encryption):
        """Get credentials when token expired triggers refresh."""
        # Token expired 1 hour ago
        expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"expired_access_token",
            refresh_token_encrypted=b"refresh_token",
            expires_at=expires_at,
            gmail_email="user@gmail.com",
        )

        access_token, email = await user_manager.get_valid_gmail_credentials(test_user.id)

        assert access_token == "new_access_token"
        mock_gmail_client.refresh_access_token.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_valid_gmail_credentials_not_connected(self, user_manager, test_user):
        """Get valid credentials when Gmail not connected raises error."""
        with pytest.raises(ValidationException) as exc_info:
            await user_manager.get_valid_gmail_credentials(test_user.id)

        assert "Gmail not connected" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_clear_gmail_credentials(self, user_manager, test_user):
        """Disconnect Gmail clears credentials."""
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"access",
            refresh_token_encrypted=b"refresh",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="user@gmail.com",
        )

        await user_manager.clear_gmail_credentials(test_user.id)

        creds = await users_dao.get_gmail_credentials(test_user.id)
        assert creds is None


# =============================================================================
# USER INFO
# =============================================================================


class TestUserInfo:
    """Tests for user info operations."""

    @pytest.mark.asyncio
    async def test_update_user_info_all_fields(self, user_manager, test_user):
        """Update all user info fields."""
        await user_manager.update_user_info(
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
    async def test_update_user_info_partial(self, user_manager, test_user):
        """Update only some fields leaves others unchanged."""
        # Set initial values
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="Jane",
            last_name="Smith",
        )

        # Partial update
        await user_manager.update_user_info(
            user_id=test_user.id,
            first_name="Janet",
        )

        user = await users_dao.get_by_id(test_user.id)

        assert user.first_name == "Janet"  # Updated
        assert user.last_name == "Smith"  # Unchanged

    @pytest.mark.asyncio
    async def test_get_user_context(self, user_manager, test_user):
        """Get full context for AI features."""
        # Set up user data
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="John",
            last_name="Doe",
        )
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="key",
            gcs_bucket="bucket",
            file_name="resume.pdf",
            size_bytes=1000,
            text="Experienced Python developer...",
        )
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={"summary": "Backend engineer"},
        )
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"token",
            refresh_token_encrypted=b"refresh",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="john@gmail.com",
        )

        context = await user_manager.get_user_context(test_user.id)

        assert context["first_name"] == "John"
        assert context["last_name"] == "Doe"
        assert "Experienced Python" in context["resume_text"]
        assert context["profile"]["summary"] == "Backend engineer"
        assert context["gmail_email"] == "john@gmail.com"


# =============================================================================
# PREFERENCES
# =============================================================================


class TestPreferences:
    """Tests for user preferences (stored in profile JSONB)."""

    @pytest.mark.asyncio
    async def test_update_preferences_valid(self, user_manager, test_user):
        """Update user preferences merges with existing profile."""
        # Set initial profile with non-preference data
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={"summary": "Engineer"},
        )

        # Update preferences
        await user_manager.update_preferences(
            user_id=test_user.id,
            preferences={
                "target_roles": ["Software Engineer", "Backend Engineer"],
                "salary_min": 150000,
                "remote_preference": "hybrid",
                "location_preferences": ["San Francisco", "New York"],
            },
        )

        profile = await users_dao.get_profile(test_user.id)

        assert profile["summary"] == "Engineer"  # Preserved
        assert profile["target_roles"] == ["Software Engineer", "Backend Engineer"]
        assert profile["salary_min"] == 150000
        assert profile["remote_preference"] == "hybrid"

    @pytest.mark.asyncio
    async def test_update_preferences_invalid_type(self, user_manager, test_user):
        """Pass non-dict preferences raises ValidationException."""
        with pytest.raises(ValidationException) as exc_info:
            await user_manager.update_preferences(
                user_id=test_user.id,
                preferences="not a dict",
            )

        assert "dict" in str(exc_info.value).lower()


# =============================================================================
# PROFILE STATUS (Onboarding)
# =============================================================================


class TestProfileStatus:
    """Tests for get_profile_status() - profile completeness for onboarding wizard."""

    @pytest.mark.asyncio
    async def test_profile_status_complete_all_fields(self, user_manager, test_user, mock_gcs_client):
        """Profile with all required fields returns complete=True."""
        # Set user info
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="John",
            last_name="Doe",
            linkedin_url="https://linkedin.com/in/johndoe",
        )
        # Set resume
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="key",
            gcs_bucket="bucket",
            file_name="resume.pdf",
            size_bytes=1000,
            text="Resume text",
        )
        # Set Gmail
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"token",
            refresh_token_encrypted=b"refresh",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="john@gmail.com",
        )
        # Set profile with all required fields
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "experience_years": 5,
                "skills": ["Python", "FastAPI"],
                "target_roles": ["Software Engineer"],
                "salary_min": 150000,
                "remote_preference": "hybrid",
                "location_preferences": ["San Francisco"],
                "target_company_sizes": ["Series A"],
            },
        )

        result = await user_manager.get_profile_status(test_user.id)

        assert result.profile_complete is True
        assert result.missing_fields == []

    @pytest.mark.asyncio
    async def test_profile_status_missing_single_field(self, user_manager, test_user, mock_gcs_client):
        """Missing one field returns complete=False with field in missing_fields."""
        # Set user info with missing linkedin
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="John",
            last_name="Doe",
        )
        # Set resume
        await users_dao.update_resume(
            user_id=test_user.id,
            gcs_key="key",
            gcs_bucket="bucket",
            file_name="resume.pdf",
            size_bytes=1000,
            text="Resume text",
        )
        # Set Gmail
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"token",
            refresh_token_encrypted=b"refresh",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="john@gmail.com",
        )
        # Set complete profile
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "experience_years": 5,
                "skills": ["Python"],
                "target_roles": ["Engineer"],
                "salary_min": 150000,
                "remote_preference": "hybrid",
                "location_preferences": ["NYC"],
                "target_company_sizes": ["Series A"],
            },
        )

        result = await user_manager.get_profile_status(test_user.id)

        assert result.profile_complete is False
        assert "linkedin_url" in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_missing_multiple_fields(self, user_manager, test_user):
        """Multiple missing fields all appear in missing_fields array."""
        # Clear last_name (test_user fixture sets it to "User")
        # and set only first_name
        await users_dao.update_user_info(
            user_id=test_user.id,
            first_name="John",
            last_name="",  # Clear it
        )

        result = await user_manager.get_profile_status(test_user.id)

        assert result.profile_complete is False
        assert "last_name" in result.missing_fields
        assert "linkedin_url" in result.missing_fields
        assert "resume" in result.missing_fields
        # Note: gmail_connected is NOT required for profile completion

    @pytest.mark.asyncio
    async def test_profile_status_missing_resume(self, user_manager, test_user):
        """User without resume returns 'resume' in missing_fields."""
        result = await user_manager.get_profile_status(test_user.id)
        assert "resume" in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_gmail_not_required(self, user_manager, test_user):
        """Gmail connection is NOT required for profile completion."""
        result = await user_manager.get_profile_status(test_user.id)
        # Gmail is optional - users can connect later from Settings > Connectors
        assert "gmail_connected" not in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_gmail_connected(self, user_manager, test_user, mock_gcs_client):
        """User with gmail_token does not have 'gmail_connected' in missing_fields."""
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"token",
            refresh_token_encrypted=b"refresh",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="john@gmail.com",
        )

        result = await user_manager.get_profile_status(test_user.id)
        assert "gmail_connected" not in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_skills_empty_array(self, user_manager, test_user):
        """skills = [] counts as missing."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "skills": [],  # Empty array
                "experience_years": 5,
            },
        )

        result = await user_manager.get_profile_status(test_user.id)
        assert "skills" in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_experience_years_zero_is_valid(self, user_manager, test_user):
        """experience_years = 0 is valid (fresh grads)."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "experience_years": 0,
            },
        )

        result = await user_manager.get_profile_status(test_user.id)
        assert "experience_years" not in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_company_prefs_stages_only(self, user_manager, test_user):
        """Having target_company_sizes alone satisfies company_preferences."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "target_company_sizes": ["Series A", "Series B"],
            },
        )

        result = await user_manager.get_profile_status(test_user.id)
        assert "company_preferences" not in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_company_prefs_sizes_only(self, user_manager, test_user):
        """Having target_company_sizes alone satisfies company_preferences."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "target_company_sizes": ["50-200", "200-500"],
            },
        )

        result = await user_manager.get_profile_status(test_user.id)
        assert "company_preferences" not in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_company_prefs_industries_only(self, user_manager, test_user):
        """Having target_industries alone satisfies company_preferences."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "target_industries": ["Technology", "Healthcare"],
            },
        )

        result = await user_manager.get_profile_status(test_user.id)
        assert "company_preferences" not in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_company_prefs_none(self, user_manager, test_user):
        """No company preferences returns 'company_preferences' in missing_fields."""
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "experience_years": 5,
                # No company preferences at all
            },
        )

        result = await user_manager.get_profile_status(test_user.id)
        assert "company_preferences" in result.missing_fields

    @pytest.mark.asyncio
    async def test_profile_status_no_profile(self, user_manager, test_user):
        """User with no profile JSONB returns all profile fields as missing."""
        result = await user_manager.get_profile_status(test_user.id)

        # All profile fields should be missing
        assert "experience_years" in result.missing_fields
        assert "skills" in result.missing_fields
        assert "target_roles" in result.missing_fields
        assert "salary_min" in result.missing_fields
        assert "remote_preference" in result.missing_fields
        assert "location_preferences" in result.missing_fields
        assert "company_preferences" in result.missing_fields


# =============================================================================
# GMAIL TOKEN REVOCATION
# =============================================================================


class TestGmailTokenRevocation:
    """Tests for Gmail token revocation handling."""

    @pytest.mark.asyncio
    async def test_token_cleared_on_invalid_grant(self, user_manager, test_user, mock_gmail_client, mock_encryption):
        """Gmail token is cleared from DB when refresh returns invalid_grant."""
        from melting.core.exceptions import ExternalServiceAuthException

        # Set up expired token to trigger refresh
        expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"expired_token",
            refresh_token_encrypted=b"revoked_refresh_token",
            expires_at=expires_at,
            gmail_email="user@gmail.com",
        )

        # Mock refresh to raise ExternalServiceAuthException (token revoked)
        mock_gmail_client.refresh_access_token.side_effect = ExternalServiceAuthException(
            service="gmail",
            detail="Your Gmail connection has expired. Please reconnect your Gmail account."
        )

        # Should raise the exception
        with pytest.raises(ExternalServiceAuthException):
            await user_manager.get_valid_gmail_credentials(test_user.id)

        # Token should be cleared from DB
        creds = await users_dao.get_gmail_credentials(test_user.id)
        assert creds is None

    @pytest.mark.asyncio
    async def test_profile_stays_complete_after_token_cleared(self, user_manager, test_user, mock_gmail_client, mock_encryption):
        """profile_complete stays true after gmail_token is cleared (Gmail not required)."""
        from melting.core.exceptions import ExternalServiceAuthException

        # Set up complete profile with Gmail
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
            text="Resume text",
        )
        expires_at = datetime.now(timezone.utc) - timedelta(hours=1)  # Expired to trigger refresh
        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"expired_token",
            refresh_token_encrypted=b"revoked_refresh_token",
            expires_at=expires_at,
            gmail_email="john@gmail.com",
        )
        await users_dao.update_profile(
            user_id=test_user.id,
            profile_updates={
                "experience_years": 5,
                "skills": ["Python"],
                "target_roles": ["Engineer"],
                "salary_min": 150000,
                "remote_preference": "hybrid",
                "location_preferences": ["NYC"],
                "target_company_sizes": ["Series A"],
            },
        )

        # Mock refresh to raise ExternalServiceAuthException (token revoked)
        mock_gmail_client.refresh_access_token.side_effect = ExternalServiceAuthException(
            service="gmail",
            detail="Token revoked"
        )

        # Trigger token revocation
        with pytest.raises(ExternalServiceAuthException):
            await user_manager.get_valid_gmail_credentials(test_user.id)

        # Profile should still be complete - Gmail is NOT required
        result = await user_manager.get_profile_status(test_user.id)
        assert result.profile_complete is True
        assert "gmail_connected" not in result.missing_fields
