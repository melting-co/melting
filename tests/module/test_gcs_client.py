"""Module tests for GCSClient"""

from unittest.mock import MagicMock, patch

import pytest

from melting.connectors.gcs_client import GCSClient
from melting.core.exceptions import SystemOperationException


@pytest.fixture
def mock_storage():
    """Mock the google.cloud.storage module"""
    with patch("melting.connectors.gcs_client.storage") as mock:
        yield mock


class TestGCSClient:
    """Test GCSClient methods"""

    @pytest.mark.asyncio
    async def test_upload_blob_success(self, mock_storage):
        """Upload should call GCS SDK correctly"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")
        mock_blob = MagicMock()
        mock_storage.Client.return_value.bucket.return_value.blob.return_value = (
            mock_blob
        )

        await client.upload_blob(
            key="test/key.pdf",
            content=b"test content",
            content_type="application/pdf",
        )

        mock_blob.upload_from_string.assert_called_once_with(
            b"test content", content_type="application/pdf"
        )

    @pytest.mark.asyncio
    async def test_upload_blob_with_metadata(self, mock_storage):
        """Upload with metadata should set blob metadata"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")
        mock_blob = MagicMock()
        mock_storage.Client.return_value.bucket.return_value.blob.return_value = (
            mock_blob
        )

        await client.upload_blob(
            key="test/key.pdf",
            content=b"test content",
            content_type="application/pdf",
            metadata={"user_id": "123", "original_filename": "resume.pdf"},
        )

        assert mock_blob.metadata == {
            "user_id": "123",
            "original_filename": "resume.pdf",
        }
        mock_blob.patch.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_blob_failure(self, mock_storage):
        """Upload failure should raise SystemOperationException"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")
        mock_blob = MagicMock()
        mock_blob.upload_from_string.side_effect = Exception("GCS error")
        mock_storage.Client.return_value.bucket.return_value.blob.return_value = (
            mock_blob
        )

        with pytest.raises(SystemOperationException, match="Failed to upload to GCS"):
            await client.upload_blob(
                key="test/key.pdf",
                content=b"test content",
                content_type="application/pdf",
            )

    @pytest.mark.asyncio
    async def test_get_signed_url_success(self, mock_storage):
        """get_signed_url should return URL from GCS"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")
        mock_blob = MagicMock()
        mock_blob.generate_signed_url.return_value = "https://signed-url.example.com"
        mock_storage.Client.return_value.bucket.return_value.blob.return_value = (
            mock_blob
        )

        url = await client.get_signed_url(key="test/key.pdf", expires_in_seconds=3600)

        assert url == "https://signed-url.example.com"
        mock_blob.generate_signed_url.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_signed_url_failure(self, mock_storage):
        """get_signed_url failure should raise SystemOperationException"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")
        mock_blob = MagicMock()
        mock_blob.generate_signed_url.side_effect = Exception("GCS error")
        mock_storage.Client.return_value.bucket.return_value.blob.return_value = (
            mock_blob
        )

        with pytest.raises(
            SystemOperationException, match="Failed to generate signed URL"
        ):
            await client.get_signed_url(key="test/key.pdf", expires_in_seconds=3600)

    @pytest.mark.asyncio
    async def test_delete_blob_success(self, mock_storage):
        """delete_blob should call GCS delete"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")
        mock_blob = MagicMock()
        mock_storage.Client.return_value.bucket.return_value.blob.return_value = (
            mock_blob
        )

        await client.delete_blob(key="test/key.pdf")

        mock_blob.delete.assert_called_once()

    @pytest.mark.asyncio
    async def test_delete_blob_failure(self, mock_storage):
        """delete_blob failure should raise SystemOperationException"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")
        mock_blob = MagicMock()
        mock_blob.delete.side_effect = Exception("GCS error")
        mock_storage.Client.return_value.bucket.return_value.blob.return_value = (
            mock_blob
        )

        with pytest.raises(
            SystemOperationException, match="Failed to delete from GCS"
        ):
            await client.delete_blob(key="test/key.pdf")

    def test_lazy_client_initialization(self, mock_storage):
        """Client should not initialize until first use"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")

        # Client not created yet
        mock_storage.Client.assert_not_called()

        # Trigger initialization
        client._get_client()

        # Now client is created
        mock_storage.Client.assert_called_once_with(project="test-project")

    def test_client_reused(self, mock_storage):
        """Client should be reused on subsequent calls"""
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")

        client._get_client()
        client._get_client()
        client._get_client()

        # Should only create once
        mock_storage.Client.assert_called_once()

    def test_client_initialization_failure(self, mock_storage):
        """Client initialization failure should raise SystemOperationException"""
        mock_storage.Client.side_effect = Exception("Auth error")
        client = GCSClient(bucket_name="test-bucket", project_id="test-project")

        with pytest.raises(
            SystemOperationException, match="Failed to initialize GCS client"
        ):
            client._get_client()
