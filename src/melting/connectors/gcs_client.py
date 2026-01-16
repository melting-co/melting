"""
Google Cloud Storage client.

Pure I/O wrapper for GCS operations. No business logic.

Google Cloud Storage Limits:
- ~1,000 writes/second per bucket
- ~5,000 reads/second per bucket
- Auto-scales with usage

We use conservative rate limiting for cost protection and to prevent runaway operations.
"""

import os
from datetime import timedelta
from typing import Optional

from google.cloud import storage

from melting.core.exceptions import SystemOperationException
from melting.infra.client_rate_limiter import InMemoryRateLimiter
from melting.infra.logging import app_logger


class GCSClient:
    """
    Pure GCS operations. No business logic.

    Handles:
    - Client/bucket initialization (lazy)
    - Blob upload
    - Signed URL generation
    - Blob deletion

    Rate limited to prevent runaway operations and cost spikes.
    Google limits are high (~1000 writes/sec, ~5000 reads/sec) but
    we use conservative limits for safety.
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

        # Lazy initialization
        self._client: Optional[storage.Client] = None
        self._bucket: Optional[storage.Bucket] = None

        # Rate limiting for cost protection
        # Conservative: 100 ops/minute (well under Google's ~1000 writes/sec limit)
        # This prevents runaway loops while allowing normal user operations
        self._rate_limiter = InMemoryRateLimiter(
            max_requests_per_window=100,
            window_seconds=60
        )

    def _get_client(self) -> storage.Client:
        """Get or create GCS client (lazy initialization)."""
        if self._client is None:
            try:
                self._client = storage.Client(project=self.project_id)
            except Exception as e:
                raise SystemOperationException("Failed to initialize GCS client", e)
        return self._client

    def _get_bucket(self) -> storage.Bucket:
        """Get or create bucket reference (lazy initialization)."""
        if self._bucket is None:
            self._bucket = self._get_client().bucket(self.bucket_name)
        return self._bucket

    async def upload_blob(
        self,
        key: str,
        content: bytes,
        content_type: str,
        metadata: Optional[dict] = None,
    ) -> None:
        """
        Upload bytes to GCS.

        Args:
            key: GCS object key (path)
            content: File bytes
            content_type: MIME type
            metadata: Optional metadata dict

        Raises:
            SystemOperationException: Upload failed
        """
        await self._rate_limiter.acquire()
        try:
            blob = self._get_bucket().blob(key)
            blob.upload_from_string(content, content_type=content_type)

            if metadata:
                blob.metadata = metadata
                blob.patch()

            app_logger.info(f"Uploaded blob to GCS: {key}")

        except Exception as e:
            raise SystemOperationException("Failed to upload to GCS", e)

    async def get_signed_url(
        self,
        key: str,
        expires_in_seconds: int,
    ) -> str:
        """
        Generate signed URL for downloading blob.

        Args:
            key: GCS object key
            expires_in_seconds: URL expiry time

        Returns:
            Signed URL string

        Raises:
            SystemOperationException: URL generation failed
        """
        await self._rate_limiter.acquire()
        try:
            blob = self._get_bucket().blob(key)
            url = blob.generate_signed_url(
                version="v4",
                expiration=timedelta(seconds=expires_in_seconds),
                method="GET",
            )
            return url

        except Exception as e:
            raise SystemOperationException("Failed to generate signed URL", e)

    async def delete_blob(self, key: str) -> None:
        """
        Delete blob from GCS.

        Args:
            key: GCS object key

        Raises:
            SystemOperationException: Deletion failed
        """
        await self._rate_limiter.acquire()
        try:
            blob = self._get_bucket().blob(key)
            blob.delete()
            app_logger.info(f"Deleted blob from GCS: {key}")

        except Exception as e:
            raise SystemOperationException("Failed to delete from GCS", e)

    async def download_blob(self, key: str) -> bytes:
        """
        Download blob content from GCS.

        Args:
            key: GCS object key

        Returns:
            File content as bytes

        Raises:
            SystemOperationException: Download failed
        """
        await self._rate_limiter.acquire()
        try:
            blob = self._get_bucket().blob(key)
            content = blob.download_as_bytes()
            app_logger.info(f"Downloaded blob from GCS: {key}")
            return content

        except Exception as e:
            raise SystemOperationException("Failed to download from GCS", e)

    async def get_blob_metadata(self, key: str) -> Optional[dict]:
        """
        Get blob metadata from GCS.

        Args:
            key: GCS object key

        Returns:
            Metadata dict with content_type, size, etc. or None if not found

        Raises:
            SystemOperationException: Failed to get metadata
        """
        await self._rate_limiter.acquire()
        try:
            blob = self._get_bucket().blob(key)
            blob.reload()  # Fetch metadata from GCS
            return {
                "content_type": blob.content_type,
                "size": blob.size,
                "metadata": blob.metadata or {},
            }

        except Exception as e:
            raise SystemOperationException("Failed to get blob metadata from GCS", e)


# Singleton instance
gcs_client = GCSClient()
