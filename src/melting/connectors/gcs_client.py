"""
Google Cloud Storage client.

Pure I/O wrapper for GCS operations. No business logic.
"""

import os
from datetime import timedelta
from typing import Optional

import google.auth
from google.cloud import storage

from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger


class GCSClient:
    """
    Pure GCS operations. No business logic.

    Handles:
    - Client/bucket initialization (lazy)
    - Blob upload
    - Signed URL generation (with IAM signing for Cloud Run)
    - Blob deletion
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
        self._signing_credentials = None
        self._service_account_email = None
        self._signer = None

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

    def _get_signing_credentials(self):
        """
        Get credentials and service account email for signing URLs.

        On Cloud Run, default credentials can't sign URLs directly.
        We set up IAM signing credentials using the service account email.

        Returns:
            Tuple of (credentials, service_account_email, signer)
            - signer is None for local dev with service account key
            - signer is set for Cloud Run with Compute Engine credentials
        """
        if self._signing_credentials is not None:
            return self._signing_credentials, self._service_account_email, self._signer

        credentials, project = google.auth.default()

        # Get service account email - available on Cloud Run
        service_account_email = getattr(credentials, 'service_account_email', None)

        if service_account_email:
            # Cloud Run: Use IAM signing (requires iam.serviceAccounts.signBlob permission)
            from google.auth import iam
            from google.auth.transport import requests as auth_requests

            auth_request = auth_requests.Request()
            credentials.refresh(auth_request)

            signer = iam.Signer(
                auth_request,
                credentials,
                service_account_email,
            )
            self._signing_credentials = credentials
            self._service_account_email = service_account_email
            self._signer = signer
        else:
            # Local development with service account key - can sign directly
            self._signing_credentials = credentials
            self._service_account_email = None
            self._signer = None

        return self._signing_credentials, self._service_account_email, self._signer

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
        try:
            blob = self._get_bucket().blob(key)
            credentials, service_account_email, signer = self._get_signing_credentials()

            if signer:
                # Cloud Run: Use IAM signing with service account
                url = blob.generate_signed_url(
                    version="v4",
                    expiration=timedelta(seconds=expires_in_seconds),
                    method="GET",
                    service_account_email=service_account_email,
                    access_token=credentials.token,
                )
            else:
                # Local development: Use credentials directly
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
        try:
            blob = self._get_bucket().blob(key)
            blob.delete()
            app_logger.info(f"Deleted blob from GCS: {key}")

        except Exception as e:
            raise SystemOperationException("Failed to delete from GCS", e)


# Singleton instance
gcs_client = GCSClient()
