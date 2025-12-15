"""
Document manager - business logic for document operations.

Uses gcs_client for GCS I/O. No direct GCS SDK usage.
"""

import os
import re
from typing import Optional
from uuid import uuid4

from melting.connectors.gcs_client import gcs_client
from melting.core.exceptions import ValidationException


class DocumentManager:
    """
    Document business logic. Uses gcs_client for I/O.

    Handles:
    - Input validation (user_id, filename, file_size)
    - GCS key generation
    - Orchestrating upload/download/delete via gcs_client
    """

    def __init__(self):
        self.max_file_size_mb = int(os.getenv("MAX_RESUME_SIZE_MB", "10"))
        self.signed_url_expiry = int(os.getenv("SIGNED_URL_EXPIRY_SECONDS", "3600"))

    async def upload_resume(
        self,
        user_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
    ) -> dict:
        """
        Upload resume for user.

        Args:
            user_id: User UUID
            file_content: File bytes
            filename: Original filename
            content_type: MIME type (e.g., 'application/pdf')

        Returns:
            {
                "gcs_key": "users/123/resume_uuid.pdf",
                "gcs_bucket": "melting-io-user-data",
                "file_size_bytes": 12345
            }

        Raises:
            ValidationException: Invalid input
            SystemOperationException: Upload failed
        """
        # Business logic: validation
        self._validate_user_id(user_id)
        self._validate_filename(filename)
        self._validate_file_size(len(file_content))

        # Business logic: key generation
        resume_id = str(uuid4())
        gcs_key = self._build_gcs_key(user_id, resume_id, filename)

        # Delegate I/O to connector
        await gcs_client.upload_blob(
            key=gcs_key,
            content=file_content,
            content_type=content_type,
            metadata={"user_id": user_id, "original_filename": filename},
        )

        return {
            "gcs_key": gcs_key,
            "gcs_bucket": gcs_client.bucket_name,
            "file_size_bytes": len(file_content),
        }

    async def get_download_url(
        self,
        gcs_key: str,
        expires_in: Optional[int] = None,
    ) -> str:
        """
        Generate signed URL for downloading resume.

        Args:
            gcs_key: GCS object key
            expires_in: Expiry time in seconds (default from env)

        Returns:
            Signed URL

        Raises:
            SystemOperationException: URL generation failed
        """
        if expires_in is None:
            expires_in = self.signed_url_expiry

        return await gcs_client.get_signed_url(
            key=gcs_key,
            expires_in_seconds=expires_in,
        )

    async def delete_resume(self, gcs_key: str) -> None:
        """
        Delete resume from storage.

        Args:
            gcs_key: GCS object key

        Raises:
            SystemOperationException: Deletion failed
        """
        await gcs_client.delete_blob(gcs_key)

    # ============================================
    # BUSINESS LOGIC HELPERS
    # ============================================

    def _build_gcs_key(
        self,
        user_id: str,
        resume_id: str,
        filename: str,
    ) -> str:
        """
        Build GCS object key.

        Format: users/{user_id}/resume_{uuid}.{ext}
        """
        ext = filename.lower().split(".")[-1]
        return f"users/{user_id}/resume_{resume_id}.{ext}"

    def _validate_user_id(self, user_id: str) -> None:
        """Validate user_id is a valid UUID."""
        uuid_pattern = (
            r"^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$"
        )
        if not re.match(uuid_pattern, user_id.lower()):
            raise ValidationException("Invalid user ID format")

    def _validate_filename(self, filename: str) -> None:
        """Validate filename (no path traversal)."""
        if not filename or len(filename) > 255:
            raise ValidationException("Invalid filename length")

        if ".." in filename or "/" in filename or "\\" in filename:
            raise ValidationException("Invalid filename characters")

    def _validate_file_size(self, size_bytes: int) -> None:
        """Validate file size against maximum."""
        max_size = self.max_file_size_mb * 1024 * 1024
        if size_bytes > max_size:
            raise ValidationException(
                f"File size exceeds maximum ({self.max_file_size_mb}MB)"
            )


# Singleton instance
document_manager = DocumentManager()
