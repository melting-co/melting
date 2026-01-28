"""
UserManager - V2

Manages user profile, resume, Gmail credentials, and preferences.

V2 Design:
- Email-only auth (no username)
- JSONB for resume/profile/gmail in users table
- Uses DAOs for data access, connectors for external services
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from melting.connectors.gcs_client import gcs_client
from melting.connectors.gmail_client import gmail_client
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ExternalServiceAuthException, ValidationException
from melting.core.models.users import (
    VALID_COMPANY_SIZES,
    VALID_COMPANY_STAGES,
    VALID_REMOTE_PREFERENCES,
    VALID_SENIORITY_LEVELS,
    VALID_TONES,
    GmailInfo,
    ProfileStatus,
    ResumeInfo,
    ResumeUploadResponse,
)
from melting.core.utils.encryption import decrypt_token, encrypt_token
from melting.core.utils.resume_parser import resume_parser
from melting.infra.logging import app_logger

# Required fields for profile completeness - single source of truth
# Only block users on the 4 basics - profile fields are nudged, not required
REQUIRED_USER_FIELDS = ["first_name", "last_name", "linkedin_url"]
REQUIRED_PROFILE_FIELDS = []  # No profile fields block the user - they can complete via AI onboarding


# Convenience function for mocking in tests
async def parse_resume_text(file_content: bytes, content_type: str) -> str:
    """Wrapper for resume parser to enable mocking in tests."""
    return await resume_parser.extract_text_from_bytes(file_content, content_type)


# Valid file extensions and their MIME types
ALLOWED_RESUME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class UserManager:
    """
    Business logic for user operations.

    Handles:
    - Resume upload/download/delete (GCS + DB)
    - Profile management (JSONB merge/replace)
    - Gmail OAuth credentials (encrypted storage + refresh)
    - User info updates
    - Preferences management
    """

    # =========================================================================
    # RESUME OPERATIONS
    # =========================================================================

    async def upload_resume(
        self,
        user_id: str,
        file_content: bytes,
        filename: str,
    ) -> ResumeUploadResponse:
        """
        Upload user's resume to GCS and extract text.

        Args:
            user_id: User UUID
            file_content: File bytes
            filename: Original filename (used to determine type)

        Returns:
            ResumeUploadResponse with filename, size, extracted chars, and download URL

        Raises:
            ValidationException: Invalid file type
        """
        # Validate file type
        ext = self._get_file_extension(filename)
        if ext not in ALLOWED_RESUME_TYPES:
            raise ValidationException(
                "Invalid file type. Please upload a PDF or DOCX file."
            )

        content_type = ALLOWED_RESUME_TYPES[ext]

        # Check for existing resume to delete
        existing_resume = await users_dao.get_resume(user_id)
        if existing_resume and existing_resume.get("gcs_key"):
            try:
                await gcs_client.delete_blob(existing_resume["gcs_key"])
            except Exception:
                # Log but don't fail - old file may already be gone
                app_logger.warning(f"Failed to delete old resume: {existing_resume['gcs_key']}")

        # Extract text from resume
        extracted_text = await parse_resume_text(file_content, content_type)

        # Generate GCS key
        unique_id = str(uuid.uuid4())[:8]
        gcs_key = f"users/{user_id}/resume_{unique_id}{ext}"

        # Upload to GCS
        await gcs_client.upload_blob(
            key=gcs_key,
            content=file_content,
            content_type=content_type,
        )

        # Generate signed URL for download
        download_url = await gcs_client.get_signed_url(gcs_key, expires_in_seconds=3600)

        # Store in database
        await users_dao.update_resume(
            user_id=user_id,
            gcs_key=gcs_key,
            gcs_bucket=gcs_client.bucket_name,
            file_name=filename,
            size_bytes=len(file_content),
            text=extracted_text,
        )

        app_logger.info(f"Resume uploaded for user {user_id}: {filename}")

        return ResumeUploadResponse(
            filename=filename,
            size_bytes=len(file_content),
            extracted_chars=len(extracted_text),
            download_url=download_url,
        )

    async def get_resume_info(self, user_id: str) -> Optional[ResumeInfo]:
        """
        Get resume metadata.

        Returns:
            ResumeInfo or None if no resume uploaded
        """
        resume = await users_dao.get_resume(user_id)
        if not resume:
            return None

        # Generate fresh signed URL
        download_url = await gcs_client.get_signed_url(
            resume["gcs_key"], expires_in_seconds=3600
        )

        return ResumeInfo(
            file_name=resume["file_name"],
            size_bytes=resume["size_bytes"],
            uploaded_at=resume.get("uploaded_at"),
            download_url=download_url,
        )

    async def get_resume_text(self, user_id: str) -> Optional[str]:
        """
        Get just the resume text content.

        Returns:
            Resume text or None if no resume uploaded
        """
        resume = await users_dao.get_resume(user_id)
        if not resume:
            return None
        return resume.get("text")

    async def delete_resume(self, user_id: str) -> None:
        """Delete user's resume from GCS and database."""
        resume = await users_dao.get_resume(user_id)
        if resume and resume.get("gcs_key"):
            await gcs_client.delete_blob(resume["gcs_key"])

        await users_dao.delete_resume(user_id)
        app_logger.info(f"Resume deleted for user {user_id}")

    # =========================================================================
    # PROFILE OPERATIONS
    # =========================================================================

    async def get_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user's profile."""
        return await users_dao.get_profile(user_id)

    async def update_profile(
        self,
        user_id: str,
        updates: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Update user profile (merge with existing).

        Args:
            user_id: User UUID
            updates: Profile fields to update (will be merged with existing)

        Returns:
            Updated profile dict

        Raises:
            ValidationException: Invalid field values
        """
        self._validate_profile_updates(updates)
        return await users_dao.update_profile(user_id, updates)

    def _validate_profile_updates(self, updates: Dict[str, Any]) -> None:
        """
        Validate profile update fields.

        Raises:
            ValidationException: Invalid field values
        """
        # Validate enum fields (single value)
        if "seniority" in updates and updates["seniority"] is not None:
            if updates["seniority"] not in VALID_SENIORITY_LEVELS:
                raise ValidationException(
                    f"Invalid seniority. Must be one of: {', '.join(sorted(VALID_SENIORITY_LEVELS))}"
                )

        if "remote_preference" in updates and updates["remote_preference"] is not None:
            if updates["remote_preference"] not in VALID_REMOTE_PREFERENCES:
                raise ValidationException(
                    f"Invalid remote_preference. Must be one of: {', '.join(sorted(VALID_REMOTE_PREFERENCES))}"
                )

        if "tone" in updates and updates["tone"] is not None:
            if updates["tone"] not in VALID_TONES:
                raise ValidationException(
                    f"Invalid tone. Must be one of: {', '.join(sorted(VALID_TONES))}"
                )

        # Validate list-of-enum fields
        if "company_stages" in updates and updates["company_stages"] is not None:
            if not isinstance(updates["company_stages"], list):
                raise ValidationException("company_stages must be a list")
            invalid = set(updates["company_stages"]) - VALID_COMPANY_STAGES
            if invalid:
                raise ValidationException(
                    f"Invalid company_stages: {', '.join(invalid)}. "
                    f"Must be from: {', '.join(sorted(VALID_COMPANY_STAGES))}"
                )

        if "company_sizes" in updates and updates["company_sizes"] is not None:
            if not isinstance(updates["company_sizes"], list):
                raise ValidationException("company_sizes must be a list")
            invalid = set(updates["company_sizes"]) - VALID_COMPANY_SIZES
            if invalid:
                raise ValidationException(
                    f"Invalid company_sizes: {', '.join(invalid)}. "
                    f"Must be from: {', '.join(sorted(VALID_COMPANY_SIZES))}"
                )

        # Validate numeric fields
        if "experience_years" in updates and updates["experience_years"] is not None:
            if not isinstance(updates["experience_years"], int) or updates["experience_years"] < 0:
                raise ValidationException("experience_years must be a non-negative integer")

        if "min_salary" in updates and updates["min_salary"] is not None:
            if not isinstance(updates["min_salary"], int) or updates["min_salary"] <= 0:
                raise ValidationException("min_salary must be a positive integer")

        # Validate work_history structure
        if "work_history" in updates and updates["work_history"] is not None:
            if not isinstance(updates["work_history"], list):
                raise ValidationException("work_history must be a list")
            for i, entry in enumerate(updates["work_history"]):
                if not isinstance(entry, dict):
                    raise ValidationException(f"work_history[{i}] must be a dict")
                required_fields = {"company", "title", "start_date"}
                missing = required_fields - set(entry.keys())
                if missing:
                    raise ValidationException(
                        f"work_history[{i}] missing required fields: {', '.join(missing)}"
                    )

    async def replace_profile(
        self,
        user_id: str,
        profile: Dict[str, Any],
    ) -> None:
        """Replace entire profile (for AI-generated profiles)."""
        await users_dao.replace_profile(user_id, profile)

    # =========================================================================
    # GMAIL CREDENTIALS
    # =========================================================================

    async def get_gmail_credentials(self, user_id: str) -> Optional[GmailInfo]:
        """
        Get Gmail credentials (raw, without validation/refresh).

        Returns:
            GmailInfo or None if not connected
        """
        creds = await users_dao.get_gmail_credentials(user_id)
        if not creds:
            return None

        return GmailInfo(gmail_email=creds["gmail_email"])

    async def get_valid_gmail_credentials(
        self, user_id: str
    ) -> Tuple[str, str]:
        """
        Get valid Gmail access token, refreshing if needed.

        Returns:
            (access_token, gmail_email)

        Raises:
            ValidationException: Gmail not connected
        """
        creds = await users_dao.get_gmail_credentials(user_id)
        if not creds:
            raise ValidationException("Gmail not connected")

        # Decrypt tokens
        access_token = decrypt_token(creds["access_token_encrypted"])
        refresh_token = decrypt_token(creds["refresh_token_encrypted"])
        expires_at = creds["expires_at"]
        gmail_email = creds["gmail_email"]

        # Check if token is still valid (with 5 min buffer)
        now = datetime.now(timezone.utc)
        # Handle naive datetime from DB
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at > now + timedelta(minutes=5):
            # Token is still valid
            return access_token, gmail_email

        # Token expired or expiring soon - refresh it
        app_logger.info(f"Refreshing Gmail token for user {user_id}")

        try:
            refresh_result = await gmail_client.refresh_access_token(refresh_token)
        except ExternalServiceAuthException:
            # Token revoked or invalid - clear credentials so onboarding wizard reappears
            app_logger.warning(f"Gmail token revoked for user {user_id}, clearing credentials")
            await users_dao.clear_gmail_credentials(user_id)
            raise

        new_access_token = refresh_result["access_token"]
        new_expires_at = refresh_result["expires_at"]

        # Store refreshed token
        await users_dao.update_gmail_access_token(
            user_id=user_id,
            access_token_encrypted=encrypt_token(new_access_token),
            expires_at=new_expires_at,
        )

        return new_access_token, gmail_email

    async def update_gmail_credentials(
        self,
        user_id: str,
        access_token_encrypted: bytes,
        refresh_token_encrypted: bytes,
        expires_at: datetime,
        gmail_email: str,
    ) -> None:
        """Store Gmail OAuth credentials after successful OAuth flow."""
        await users_dao.update_gmail_credentials(
            user_id=user_id,
            access_token_encrypted=access_token_encrypted,
            refresh_token_encrypted=refresh_token_encrypted,
            expires_at=expires_at,
            gmail_email=gmail_email,
        )
        app_logger.info(f"Gmail credentials updated for user {user_id}")

    async def clear_gmail_credentials(self, user_id: str) -> None:
        """Disconnect Gmail (clear credentials)."""
        await users_dao.clear_gmail_credentials(user_id)
        app_logger.info(f"Gmail disconnected for user {user_id}")

    async def get_gmail_info(self, user_id: str) -> Optional[GmailInfo]:
        """Get Gmail connection info (email only, no tokens)."""
        creds = await users_dao.get_gmail_credentials(user_id)
        if not creds:
            return None
        return GmailInfo(gmail_email=creds["gmail_email"])

    # =========================================================================
    # USER INFO
    # =========================================================================

    async def update_user_info(
        self,
        user_id: str,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        github_username: Optional[str] = None,
        phone_number: Optional[str] = None,
    ) -> None:
        """Update user's basic info fields."""
        await users_dao.update_user_info(
            user_id=user_id,
            first_name=first_name,
            last_name=last_name,
            linkedin_url=linkedin_url,
            github_username=github_username,
            phone_number=phone_number,
        )

    async def get_user_context(self, user_id: str) -> Dict[str, Any]:
        """
        Get full user context for AI features.

        Returns:
            {
                "first_name": "...",
                "last_name": "...",
                "resume_text": "...",
                "profile": {...},
                "gmail_email": "..."
            }
        """
        return await users_dao.get_user_context(user_id)

    # =========================================================================
    # PROFILE STATUS (Onboarding)
    # =========================================================================

    async def get_profile_status(self, user_id: str) -> ProfileStatus:
        """
        Compute profile completeness for onboarding wizard.

        Returns:
            ProfileStatus with completion status and missing fields
        """
        # Gather all data needed for completeness check
        user_context = await users_dao.get_user_context(user_id)
        resume = await users_dao.get_resume(user_id)
        gmail_creds = await users_dao.get_gmail_credentials(user_id)

        return self._compute_profile_status(
            user_info={
                "first_name": user_context.get("first_name"),
                "last_name": user_context.get("last_name"),
                "linkedin_url": user_context.get("linkedin_url"),
            },
            resume_info=resume,
            gmail_connected=gmail_creds is not None,
            profile=user_context.get("profile"),
        )

    def _compute_profile_status(
        self,
        user_info: Dict[str, Any],
        resume_info: Optional[Dict[str, Any]],
        gmail_connected: bool,
        profile: Optional[Dict[str, Any]],
    ) -> ProfileStatus:
        """
        Compute profile completeness from gathered data.

        Only checks 4 blocking requirements:
        - first_name, last_name, linkedin_url (user info)
        - resume (uploaded)

        Profile JSONB fields are NOT blocking - users can complete them
        via AI-assisted onboarding or Settings page.

        Note: gmail_connected is NOT required for profile completion.
        Users can connect Gmail later from Settings > Connectors.
        """
        missing = []

        # User info checks (blocking)
        for field in REQUIRED_USER_FIELDS:
            if not user_info.get(field):
                missing.append(field)

        # Resume check (blocking)
        if not resume_info:
            missing.append("resume")

        return ProfileStatus(
            profile_complete=len(missing) == 0,
            missing_fields=missing,
        )

    # =========================================================================
    # PREFERENCES
    # =========================================================================

    async def update_preferences(
        self,
        user_id: str,
        preferences: Dict[str, Any],
    ) -> None:
        """
        Update user preferences (stored in profile JSONB).

        Args:
            user_id: User UUID
            preferences: Preferences dict to merge

        Raises:
            ValidationException: preferences is not a dict
        """
        if not isinstance(preferences, dict):
            raise ValidationException("Preferences must be a dict")

        await users_dao.update_profile(user_id, preferences)

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _get_file_extension(self, filename: str) -> str:
        """Extract lowercase file extension from filename."""
        if "." not in filename:
            return ""
        return "." + filename.rsplit(".", 1)[-1].lower()


# Singleton instance
user_manager = UserManager()
