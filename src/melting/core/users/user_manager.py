"""
User context management.

Handles resume upload, preferences updates, and activity tracking.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from melting.connectors.gmail_client import gmail_client
from melting.core.dao.pipeline_dao import pipeline_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.users.document_service import document_service
from melting.core.utils.encryption import decrypt_token, encrypt_token
from melting.core.utils.resume_parser import resume_parser


class UserManager:
    """
    Business logic for user context features.

    Handles:
    - Resume upload/download/deletion
    - Preferences management
    """

    def __init__(
        self,
        doc_service=None,
        parser=None,
    ):
        self.document_service = doc_service or document_service
        self.resume_parser = parser or resume_parser

    async def upload_resume(
        self,
        user_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
    ) -> dict:
        """
        Upload and process user resume.

        Steps:
        1. Validate file (type, size)
        2. Delete old resume from GCS (if exists)
        3. Upload new resume to GCS
        4. Extract text from resume
        5. Update database with all resume info

        Returns:
            {
                "filename": "resume.pdf",
                "file_size_bytes": 12345,
                "extracted_chars": 1234,
                "download_url": "https://...",
                "uploaded_at": "...",
                "warning": "Text extraction failed" (optional, only if extraction fails)
            }
        """
        # Validate file
        self._validate_resume_file(filename, content_type, len(file_content))

        # Delete old resume from GCS if exists
        old_resume = await users_dao.get_resume_metadata(user_id)
        if old_resume and old_resume["resume_gcs_key"]:
            try:
                await self.document_service.delete_resume(old_resume["resume_gcs_key"])
            except Exception as e:
                app_logger.warning(f"Failed to delete old resume from GCS: {e}")
                # Continue anyway - we'll overwrite in DB

        # Upload to GCS
        gcs_result = await self.document_service.upload_resume(
            user_id=user_id,
            file_content=file_content,
            filename=filename,
            content_type=content_type,
        )

        # Extract text
        extraction_failed = False
        try:
            resume_text = await self.resume_parser.extract_text_from_bytes(
                file_content=file_content,
                content_type=content_type,
            )
        except Exception as e:
            # If text extraction fails, still save the file but log error
            app_logger.error(f"Resume text extraction failed: {e}")
            resume_text = ""
            extraction_failed = True

        # Update database
        await users_dao.update_resume(
            user_id=user_id,
            resume_gcs_key=gcs_result["gcs_key"],
            resume_gcs_bucket=gcs_result["gcs_bucket"],
            resume_filename=filename,
            resume_size_bytes=gcs_result["file_size_bytes"],
            resume_text=resume_text,
        )

        # Generate download URL
        download_url = await self.document_service.get_download_url(
            gcs_key=gcs_result["gcs_key"]
        )

        # Get uploaded_at from database
        resume_metadata = await users_dao.get_resume_metadata(user_id)

        app_logger.info(f"Resume uploaded for user {user_id}")

        result = {
            "filename": filename,
            "file_size_bytes": gcs_result["file_size_bytes"],
            "extracted_chars": len(resume_text),
            "download_url": download_url,
            "uploaded_at": resume_metadata["resume_uploaded_at"],
        }

        # Add warning if text extraction failed
        if extraction_failed:
            result["warning"] = "Text extraction failed"

        return result

    async def get_resume_info(self, user_id: str) -> Optional[dict]:
        """
        Get resume metadata for display.

        Returns:
            {
                "fileName": "resume.pdf",
                "uploadedAt": "2025-11-24T...",
                "sizeBytes": 12345
            }
            or None if no resume
        """
        resume = await users_dao.get_resume_metadata(user_id)
        if not resume:
            return None

        return {
            "fileName": resume["resume_filename"],
            "uploadedAt": resume["resume_uploaded_at"].isoformat() if resume["resume_uploaded_at"] else None,
            "sizeBytes": resume["resume_size_bytes"],
        }

    async def get_resume_download_url(self, user_id: str) -> Optional[str]:
        """
        Get download URL for user's resume.

        Returns:
            Signed URL or None if no resume
        """
        resume = await users_dao.get_resume_metadata(user_id)
        if not resume:
            return None

        url = await self.document_service.get_download_url(resume["resume_gcs_key"])
        return url

    async def delete_resume(self, user_id: str) -> None:
        """
        Delete user's resume.

        Steps:
        1. Get resume metadata from DB
        2. Delete file from GCS
        3. Clear resume fields in DB
        """
        resume = await users_dao.get_resume_metadata(user_id)
        if not resume:
            # No resume to delete
            return

        # Delete from GCS
        await self.document_service.delete_resume(resume["resume_gcs_key"])

        # Clear database fields
        await users_dao.delete_resume(user_id)

        app_logger.info(f"Resume deleted for user {user_id}")

    async def update_details(
        self,
        user_id: str,
        details: dict,
    ) -> dict:
        """
        Update user details (merges with existing).

        Args:
            user_id: User UUID
            details: Partial or full details dict

        Returns:
            Updated details (merged)
        """
        # Basic validation - just ensure it's a dict
        if not isinstance(details, dict):
            raise ValidationException("Details must be a dictionary")

        # Update in database (merges with existing)
        updated_details = await users_dao.update_details(user_id, details)

        app_logger.info(f"Details updated for user {user_id}")
        return updated_details

    async def get_user_context(self, user_id: str) -> dict:
        """Get full user context for AI features. Thin wrapper for architectural consistency."""
        return await users_dao.get_user_context(user_id)

    async def get_dashboard_stats(self, user_id: str) -> Dict[str, Any]:
        """
        Get aggregated dashboard statistics for a user.

        Returns counts by status for:
        - Companies (from user_companies)
        - Jobs (from user_jobs)
        - Contacts (from user_contacts)
        - Messages (from email_messages)

        Plus recent activity (10 items) from all tracked entities.
        """
        (
            companies_by_status,
            jobs_by_status,
            contacts_by_status,
            messages_by_status,
            recent_activity,
        ) = await asyncio.gather(
            pipeline_dao.get_companies_by_status(user_id),
            pipeline_dao.get_jobs_by_status(user_id),
            pipeline_dao.get_contacts_by_status(user_id),
            pipeline_dao.get_messages_by_status(user_id),
            pipeline_dao.get_recent_activity(user_id, limit=10),
        )

        return {
            "companies": {
                "total": sum(companies_by_status.values()),
                "by_status": companies_by_status,
            },
            "jobs": {
                "total": sum(jobs_by_status.values()),
                "by_status": jobs_by_status,
            },
            "contacts": {
                "total": sum(contacts_by_status.values()),
                "by_status": contacts_by_status,
            },
            "messages": {
                "total": sum(messages_by_status.values()),
                "by_status": messages_by_status,
            },
            "recent_activity": recent_activity,
        }

    # ============================================
    # GMAIL CREDENTIAL MANAGEMENT
    # ============================================

    async def update_gmail_credentials(
        self,
        user_id: str,
        access_token_encrypted: bytes,
        refresh_token_encrypted: bytes,
        expires_at,
        gmail_email: str,
    ) -> None:
        """Store Gmail OAuth credentials."""
        await users_dao.update_gmail_credentials(
            user_id=user_id,
            access_token_encrypted=access_token_encrypted,
            refresh_token_encrypted=refresh_token_encrypted,
            expires_at=expires_at,
            gmail_email=gmail_email,
        )
        app_logger.info(f"Gmail credentials updated for user {user_id}")

    async def clear_gmail_credentials(self, user_id: str) -> None:
        """Clear Gmail credentials (disconnect)."""
        await users_dao.clear_gmail_credentials(user_id)
        app_logger.info(f"Gmail credentials cleared for user {user_id}")

    async def get_gmail_credentials(self, user_id: str) -> Optional[dict]:
        """Get Gmail credentials for connection status."""
        return await users_dao.get_gmail_credentials(user_id)

    async def get_valid_gmail_credentials(self, user_id: str) -> Tuple[str, str]:
        """
        Get valid Gmail access token and email, refreshing if needed.

        Args:
            user_id: User UUID

        Returns:
            Tuple of (access_token, gmail_email)

        Raises:
            ValidationException: If Gmail not connected
            SystemOperationException: If refresh fails
        """
        credentials = await users_dao.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException(
                "Gmail not connected. Please connect your Gmail account first."
            )

        gmail_email = credentials["gmail_email"]
        expires_at = credentials["expires_at"]
        now = datetime.now()

        # Check if token is still valid (with 5 minute buffer)
        if expires_at and expires_at > now + timedelta(minutes=5):
            access_token = decrypt_token(credentials["access_token_encrypted"])
            return access_token, gmail_email

        # Token needs refresh
        app_logger.info(f"Refreshing Gmail access token for user: {user_id}")

        refresh_token = decrypt_token(credentials["refresh_token_encrypted"])
        new_tokens = await gmail_client.refresh_access_token(refresh_token)

        # Store refreshed token
        new_access_token_encrypted = encrypt_token(new_tokens["access_token"])
        await users_dao.update_gmail_access_token(
            user_id=user_id,
            access_token_encrypted=new_access_token_encrypted,
            expires_at=new_tokens["expires_at"]
        )

        return new_tokens["access_token"], gmail_email

    def _validate_resume_file(
        self,
        filename: str,
        content_type: str,
        size_bytes: int,
    ) -> None:
        """Validate resume file."""
        # Check file type
        allowed_types = [
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ]
        if content_type not in allowed_types:
            raise ValidationException("Only PDF and DOCX files are allowed")

        # Check file extension matches content type
        ext = filename.lower().split(".")[-1]
        if content_type == "application/pdf" and ext != "pdf":
            raise ValidationException("File extension does not match content type")
        if "wordprocessingml" in content_type and ext not in ["docx", "doc"]:
            raise ValidationException("File extension does not match content type")

    # ============================================
    # ACTIVITY TRACKING
    # ============================================

    async def get_user_usage_details(
        self,
        user_id: str,
        period: str = 'month'
    ) -> Dict[str, Any]:
        """
        Get detailed usage breakdown for a user across all services.

        Args:
            user_id: User UUID
            period: 'day', 'week', or 'month'

        Returns:
            {
                "apollo": {
                    "units_used": int,
                    "request_count": int,
                    "quota": {"user_remaining": int, "user_limit": int},
                    "operations": {
                        "operation_name": {"units": int, "requests": int},
                        ...
                    }
                },
                "gmail": {...},
                "openai": {...},
                "period": str,
                "period_value": str
            }
        """
        from datetime import datetime

        from melting.core.dao.api_usage_dao import api_usage_dao
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )
        from melting.core.usage_tracking.llm_usage_tracker import llm_usage_tracker

        now = datetime.now()

        if period == 'day':
            period_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            period_end = period_start.replace(hour=23, minute=59, second=59)
            period_value = now.strftime("%Y-%m-%d")
        elif period == 'week':
            # Start of week (Monday)
            days_since_monday = now.weekday()
            period_start = (now - timedelta(days=days_since_monday)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            period_end = period_start + timedelta(days=7)
            period_value = f"Week of {period_start.strftime('%b %d')}"
        else:
            period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            if now.month == 12:
                period_end = now.replace(year=now.year + 1, month=1, day=1)
            else:
                period_end = now.replace(month=now.month + 1, day=1)
            period_value = now.strftime("%Y-%m")

        # Get detailed usage from DAO
        usage_data = await api_usage_dao.get_detailed_usage_for_user(
            user_id, period_start, period_end
        )

        # Get quota info for Apollo (user quota only)
        apollo_quota = await apollo_usage_tracker.get_remaining_quota(user_id)

        # Get quota info for LLM (user quota only)
        llm_quota = await llm_usage_tracker.get_remaining_quota(user_id)

        return {
            "apollo": {
                **usage_data["apollo"],
                "quota": {
                    "user_remaining": apollo_quota["user_remaining"],
                    "user_limit": apollo_quota["user_limit"],
                }
            },
            "gmail": {
                **usage_data["gmail"],
                "quota": None
            },
            "openai": {
                **usage_data["openai"],
                "quota": {
                    "user_remaining": llm_quota["user_remaining"],
                    "user_limit": llm_quota["user_limit"],
                }
            },
            "period": period,
            "period_value": period_value
        }


# Singleton instance
user_manager = UserManager()
