"""Module tests for DocumentService validation methods"""

from unittest.mock import AsyncMock, patch

import pytest

from melting.core.users.document_service import DocumentService
from melting.core.exceptions import ValidationException


class TestDocumentServiceValidation:
    """Test validation methods (no GCS connection needed)"""

    def setup_method(self):
        """Create a fresh DocumentService for each test"""
        self.ds = DocumentService()

    # ==========================================
    # _validate_user_id tests
    # ==========================================

    def test_validate_user_id_valid_uuid(self):
        """Valid UUID should pass validation"""
        valid_uuids = [
            "12345678-1234-1234-1234-123456789abc",
            "00000000-0000-0000-0000-000000000000",
            "ffffffff-ffff-ffff-ffff-ffffffffffff",
            "ABCDEF12-3456-7890-ABCD-EF1234567890",  # uppercase
        ]
        for uuid in valid_uuids:
            # Should not raise
            self.ds._validate_user_id(uuid)

    def test_validate_user_id_invalid_format(self):
        """Invalid UUID format should raise ValidationException"""
        invalid_uuids = [
            "not-a-uuid",
            "12345678123412341234123456789abc",  # no dashes
            "12345678-1234-1234-1234",  # too short
            "12345678-1234-1234-1234-123456789abcdef",  # too long
            "",
            "12345678-1234-1234-1234-123456789xyz",  # invalid chars
        ]
        for uuid in invalid_uuids:
            with pytest.raises(ValidationException, match="Invalid user ID format"):
                self.ds._validate_user_id(uuid)

    # ==========================================
    # _validate_filename tests
    # ==========================================

    def test_validate_filename_valid(self):
        """Valid filenames should pass validation"""
        valid_filenames = [
            "resume.pdf",
            "my_resume_2024.pdf",
            "John Doe Resume.docx",
            "résumé.pdf",  # unicode
        ]
        for filename in valid_filenames:
            # Should not raise
            self.ds._validate_filename(filename)

    def test_validate_filename_path_traversal(self):
        """Path traversal attempts should raise ValidationException"""
        malicious_filenames = [
            "../../../etc/passwd",
            "..\\..\\windows\\system32",
            "resume/../secret.pdf",
            "/etc/passwd",
            "C:\\Windows\\System32\\config",
        ]
        for filename in malicious_filenames:
            with pytest.raises(ValidationException, match="Invalid filename"):
                self.ds._validate_filename(filename)

    def test_validate_filename_empty(self):
        """Empty filename should raise ValidationException"""
        with pytest.raises(ValidationException, match="Invalid filename length"):
            self.ds._validate_filename("")

    def test_validate_filename_too_long(self):
        """Filename over 255 chars should raise ValidationException"""
        long_filename = "a" * 256 + ".pdf"
        with pytest.raises(ValidationException, match="Invalid filename length"):
            self.ds._validate_filename(long_filename)

    # ==========================================
    # _validate_file_size tests
    # ==========================================

    def test_validate_file_size_within_limit(self):
        """File size within limit should pass validation"""
        # Default limit is 10MB
        self.ds._validate_file_size(1024)  # 1KB
        self.ds._validate_file_size(1024 * 1024)  # 1MB
        self.ds._validate_file_size(10 * 1024 * 1024)  # 10MB (exactly at limit)

    def test_validate_file_size_exceeds_limit(self):
        """File size over limit should raise ValidationException"""
        # Default limit is 10MB
        with pytest.raises(ValidationException, match="File size exceeds maximum"):
            self.ds._validate_file_size(11 * 1024 * 1024)  # 11MB

    # ==========================================
    # _build_gcs_key tests
    # ==========================================

    def test_build_gcs_key_pdf(self):
        """GCS key should follow expected format for PDF"""
        key = self.ds._build_gcs_key(
            user_id="user-123",
            resume_id="resume-456",
            filename="myresume.pdf"
        )
        assert key == "users/user-123/resume_resume-456.pdf"

    def test_build_gcs_key_docx(self):
        """GCS key should follow expected format for DOCX"""
        key = self.ds._build_gcs_key(
            user_id="user-123",
            resume_id="resume-456",
            filename="MyResume.DOCX"
        )
        assert key == "users/user-123/resume_resume-456.docx"

    def test_build_gcs_key_preserves_extension(self):
        """GCS key should preserve file extension (lowercase)"""
        key = self.ds._build_gcs_key(
            user_id="abc",
            resume_id="def",
            filename="file.PDF"
        )
        assert key.endswith(".pdf")


@pytest.fixture
def mock_gcs_client():
    """Mock the gcs_client singleton"""
    with patch("melting.core.users.document_service.gcs_client") as mock:
        mock.upload_blob = AsyncMock()
        mock.get_signed_url = AsyncMock(return_value="https://example.com/signed")
        mock.delete_blob = AsyncMock()
        mock.bucket_name = "test-bucket"
        yield mock


class TestDocumentServiceAsync:
    """Test async methods with mocked gcs_client"""

    @pytest.mark.asyncio
    async def test_upload_resume_success(self, mock_gcs_client):
        """upload_resume should validate, generate key, and call gcs_client"""
        service = DocumentService()

        result = await service.upload_resume(
            user_id="12345678-1234-1234-1234-123456789012",
            file_content=b"test content",
            filename="resume.pdf",
            content_type="application/pdf",
        )

        assert result["gcs_bucket"] == "test-bucket"
        assert "gcs_key" in result
        assert result["gcs_key"].startswith("users/12345678-1234-1234-1234-123456789012/resume_")
        assert result["gcs_key"].endswith(".pdf")
        assert result["file_size_bytes"] == len(b"test content")
        mock_gcs_client.upload_blob.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_resume_validates_user_id(self, mock_gcs_client):
        """upload_resume should reject invalid user_id"""
        service = DocumentService()

        with pytest.raises(ValidationException, match="Invalid user ID"):
            await service.upload_resume(
                user_id="invalid",
                file_content=b"test",
                filename="resume.pdf",
                content_type="application/pdf",
            )

        mock_gcs_client.upload_blob.assert_not_called()

    @pytest.mark.asyncio
    async def test_upload_resume_validates_filename(self, mock_gcs_client):
        """upload_resume should reject invalid filename"""
        service = DocumentService()

        with pytest.raises(ValidationException, match="Invalid filename"):
            await service.upload_resume(
                user_id="12345678-1234-1234-1234-123456789012",
                file_content=b"test",
                filename="../../../etc/passwd",
                content_type="application/pdf",
            )

        mock_gcs_client.upload_blob.assert_not_called()

    @pytest.mark.asyncio
    async def test_upload_resume_validates_file_size(self, mock_gcs_client):
        """upload_resume should reject oversized files"""
        service = DocumentService()
        service.max_file_size_mb = 1  # Set to 1MB for test

        with pytest.raises(ValidationException, match="File size exceeds maximum"):
            await service.upload_resume(
                user_id="12345678-1234-1234-1234-123456789012",
                file_content=b"x" * (2 * 1024 * 1024),  # 2MB
                filename="resume.pdf",
                content_type="application/pdf",
            )

        mock_gcs_client.upload_blob.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_download_url_success(self, mock_gcs_client):
        """get_download_url should call gcs_client.get_signed_url"""
        service = DocumentService()

        url = await service.get_download_url(gcs_key="users/123/resume.pdf")

        assert url == "https://example.com/signed"
        mock_gcs_client.get_signed_url.assert_called_once_with(
            key="users/123/resume.pdf",
            expires_in_seconds=service.signed_url_expiry,
        )

    @pytest.mark.asyncio
    async def test_get_download_url_custom_expiry(self, mock_gcs_client):
        """get_download_url should use custom expiry when provided"""
        service = DocumentService()

        await service.get_download_url(gcs_key="users/123/resume.pdf", expires_in=7200)

        mock_gcs_client.get_signed_url.assert_called_once_with(
            key="users/123/resume.pdf",
            expires_in_seconds=7200,
        )

    @pytest.mark.asyncio
    async def test_delete_resume_success(self, mock_gcs_client):
        """delete_resume should call gcs_client.delete_blob"""
        service = DocumentService()

        await service.delete_resume(gcs_key="users/123/resume.pdf")

        mock_gcs_client.delete_blob.assert_called_once_with("users/123/resume.pdf")
