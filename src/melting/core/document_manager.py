"""
Document storage manager using Google Cloud Storage.

Handles upload, download, deletion of user documents in GCS.
"""

import os
import re
from datetime import timedelta
from typing import Optional
from uuid import uuid4

from google.cloud import storage

from melting.core.common.logging import setup_logger
from melting.core.exceptions import SystemOperationException, ValidationException

logger = setup_logger(__name__)


class DocumentManager:
    """
    Manages user documents in GCS.

    Features:
    - Upload files to GCS
    - Generate signed URLs for downloads
    - Delete files from GCS
    """

    def __init__(
        self,
        bucket_name: Optional[str] = None,
        project_id: Optional[str] = None,
    ):
        self.bucket_name = bucket_name or os.getenv(
            "GCS_BUCKET_NAME", "melting-io-user-data"
        )
        self.project_id = project_id or os.getenv("GCP_PROJECT_ID")

        # Lazy initialization - don't connect until needed
        self._storage_client: Optional[storage.Client] = None
        self._bucket: Optional[storage.Bucket] = None

    def _get_client(self) -> storage.Client:
        """Get or create GCS client (lazy initialization)."""
        if self._storage_client is None:
            try:
                # Uses GOOGLE_APPLICATION_CREDENTIALS env var for auth
                self._storage_client = storage.Client(project=self.project_id)
            except Exception as e:
                raise SystemOperationException("Failed to initialize GCS client", e)
        return self._storage_client

    def _get_bucket(self) -> storage.Bucket:
        """Get or create bucket reference (lazy initialization)."""
        if self._bucket is None:
            self._bucket = self._get_client().bucket(self.bucket_name)
        return self._bucket

    async def upload_resume(
        self,
        user_id: str,
        file_content: bytes,
        filename: str,
        content_type: str,
    ) -> dict:
        """
        Upload resume to GCS.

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
            SystemOperationException: GCS upload failed
        """
        # Validate inputs
        self._validate_user_id(user_id)
        self._validate_filename(filename)
        self._validate_file_size(len(file_content))

        # Generate unique GCS key
        resume_id = str(uuid4())
        gcs_key = self._build_gcs_key(user_id, resume_id, filename)

        # Upload to GCS
        try:
            blob = self._get_bucket().blob(gcs_key)
            blob.upload_from_string(file_content, content_type=content_type)

            # Set metadata
            blob.metadata = {"user_id": user_id, "original_filename": filename}
            blob.patch()

            logger.info(f"Uploaded resume to GCS: {gcs_key}")

        except Exception as e:
            raise SystemOperationException("Failed to upload resume to GCS", e)

        return {
            "gcs_key": gcs_key,
            "gcs_bucket": self.bucket_name,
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
            gcs_key: GCS object name
            expires_in: Expiry time in seconds (default from env)

        Returns:
            Signed URL (valid for expires_in seconds)

        Raises:
            SystemOperationException: Failed to generate URL
        """
        if expires_in is None:
            expires_in = int(os.getenv("SIGNED_URL_EXPIRY_SECONDS", "3600"))

        try:
            blob = self._get_bucket().blob(gcs_key)
            url = blob.generate_signed_url(
                version="v4",
                expiration=timedelta(seconds=expires_in),
                method="GET",
            )
            logger.info(f"Generated signed URL for: {gcs_key}")
            return url

        except Exception as e:
            raise SystemOperationException("Failed to generate download URL", e)

    async def delete_resume(self, gcs_key: str) -> None:
        """
        Delete resume from GCS.

        Args:
            gcs_key: GCS object name

        Raises:
            SystemOperationException: GCS deletion failed
        """
        try:
            blob = self._get_bucket().blob(gcs_key)
            blob.delete()
            logger.info(f"Deleted resume from GCS: {gcs_key}")

        except Exception as e:
            raise SystemOperationException("Failed to delete resume from GCS", e)

    async def check_resume_exists(self, gcs_key: str) -> bool:
        """Check if resume exists in GCS."""
        try:
            blob = self._get_bucket().blob(gcs_key)
            return blob.exists()
        except Exception:
            return False

    # Private helper methods
    def _build_gcs_key(
        self,
        user_id: str,
        resume_id: str,
        filename: str,
    ) -> str:
        """
        Build GCS object name.

        Format: users/{user_id}/resume_{uuid}.pdf
        Example: users/123/resume_abc123.pdf
        """
        # Get file extension
        ext = filename.lower().split(".")[-1]
        return f"users/{user_id}/resume_{resume_id}.{ext}"

    def _validate_user_id(self, user_id: str) -> None:
        """Validate user_id format (UUID only)."""
        uuid_pattern = (
            r"^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$"
        )
        if not re.match(uuid_pattern, user_id.lower()):
            raise ValidationException("Invalid user ID format")

    def _validate_filename(self, filename: str) -> None:
        """Validate filename (no path traversal)."""
        if not filename or len(filename) > 255:
            raise ValidationException("Invalid filename length")

        # Check for path traversal attempts
        if ".." in filename or "/" in filename or "\\" in filename:
            raise ValidationException("Invalid filename characters")

    def _validate_file_size(self, size_bytes: int) -> None:
        """Validate file size."""
        max_size = int(os.getenv("MAX_RESUME_SIZE_MB", "10")) * 1024 * 1024
        if size_bytes > max_size:
            raise ValidationException(
                f"File size exceeds maximum ({max_size // 1024 // 1024}MB)"
            )


# Singleton instance - lazy initialization, won't fail on import
document_manager = DocumentManager()
