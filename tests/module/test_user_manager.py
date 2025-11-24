"""Module tests for UserManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock
from melting.core.user_manager import UserManager
from melting.core.exceptions import ValidationException


class TestUserManagerUploadResume:
    """Test resume upload functionality"""

    @pytest.mark.asyncio
    async def test_upload_resume_success(self):
        """Test successful resume upload flow"""
        # Create manager with mocked dependencies
        mock_doc_manager = MagicMock()
        mock_doc_manager.upload_resume = AsyncMock(return_value={
            "gcs_key": "users/123/resume_abc.pdf",
            "gcs_bucket": "test-bucket",
            "file_size_bytes": 1000,
        })
        mock_doc_manager.get_download_url = AsyncMock(
            return_value="https://storage.example.com/signed-url"
        )
        mock_doc_manager.delete_resume = AsyncMock()

        mock_parser = MagicMock()
        mock_parser.extract_text_from_bytes = AsyncMock(
            return_value="John Doe - Software Engineer"
        )

        manager = UserManager(
            doc_manager=mock_doc_manager,
            parser=mock_parser,
        )

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value=None)
            mock_dao.update_resume = AsyncMock()
            mock_dao.get_resume_metadata = AsyncMock(return_value={
                "resume_gcs_key": "users/123/resume_abc.pdf",
                "resume_gcs_bucket": "test-bucket",
                "resume_filename": "resume.pdf",
                "resume_size_bytes": 1000,
                "resume_uploaded_at": datetime.now(),
            })

            result = await manager.upload_resume(
                user_id="12345678-1234-1234-1234-123456789abc",
                file_content=b"PDF content",
                filename="resume.pdf",
                content_type="application/pdf",
            )

            assert result["filename"] == "resume.pdf"
            assert result["file_size_bytes"] == 1000
            assert result["extracted_chars"] == len("John Doe - Software Engineer")
            assert result["download_url"] == "https://storage.example.com/signed-url"

            # Verify GCS upload was called
            mock_doc_manager.upload_resume.assert_called_once()

            # Verify text extraction was called
            mock_parser.extract_text_from_bytes.assert_called_once()

            # Verify DAO was called
            mock_dao.update_resume.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_resume_deletes_old_resume(self):
        """Test that uploading new resume deletes old one from GCS"""
        mock_doc_manager = MagicMock()
        mock_doc_manager.upload_resume = AsyncMock(return_value={
            "gcs_key": "users/123/resume_new.pdf",
            "gcs_bucket": "test-bucket",
            "file_size_bytes": 1000,
        })
        mock_doc_manager.get_download_url = AsyncMock(return_value="https://url")
        mock_doc_manager.delete_resume = AsyncMock()

        mock_parser = MagicMock()
        mock_parser.extract_text_from_bytes = AsyncMock(return_value="Text")

        manager = UserManager(doc_manager=mock_doc_manager, parser=mock_parser)

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            # Simulate existing resume
            mock_dao.get_resume_metadata = AsyncMock(side_effect=[
                {"resume_gcs_key": "users/123/resume_old.pdf"},  # First call: old exists
                {"resume_uploaded_at": datetime.now()},  # Second call: after update
            ])
            mock_dao.update_resume = AsyncMock()

            await manager.upload_resume(
                user_id="12345678-1234-1234-1234-123456789abc",
                file_content=b"PDF content",
                filename="resume.pdf",
                content_type="application/pdf",
            )

            # Verify old resume was deleted
            mock_doc_manager.delete_resume.assert_called_once_with(
                "users/123/resume_old.pdf"
            )

    @pytest.mark.asyncio
    async def test_upload_resume_invalid_file_type(self):
        """Test that invalid file type raises ValidationException"""
        manager = UserManager()

        with pytest.raises(ValidationException, match="Only PDF and DOCX files"):
            await manager.upload_resume(
                user_id="12345678-1234-1234-1234-123456789abc",
                file_content=b"text content",
                filename="resume.txt",
                content_type="text/plain",
            )

    @pytest.mark.asyncio
    async def test_upload_resume_text_extraction_fails_continues(self):
        """Test that text extraction failure doesn't fail the upload"""
        mock_doc_manager = MagicMock()
        mock_doc_manager.upload_resume = AsyncMock(return_value={
            "gcs_key": "users/123/resume.pdf",
            "gcs_bucket": "test-bucket",
            "file_size_bytes": 1000,
        })
        mock_doc_manager.get_download_url = AsyncMock(return_value="https://url")

        mock_parser = MagicMock()
        mock_parser.extract_text_from_bytes = AsyncMock(
            side_effect=Exception("Extraction failed")
        )

        manager = UserManager(doc_manager=mock_doc_manager, parser=mock_parser)

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            # Use side_effect to return different values on successive calls
            mock_dao.get_resume_metadata = AsyncMock(side_effect=[
                None,  # First call: no existing resume
                {"resume_uploaded_at": datetime.now()},  # Second call: after update
            ])
            mock_dao.update_resume = AsyncMock()

            result = await manager.upload_resume(
                user_id="12345678-1234-1234-1234-123456789abc",
                file_content=b"PDF content",
                filename="resume.pdf",
                content_type="application/pdf",
            )

            # Upload should still succeed with empty text
            assert result["extracted_chars"] == 0


class TestUserManagerGetDownloadUrl:
    """Test resume download URL generation"""

    @pytest.mark.asyncio
    async def test_get_download_url_success(self):
        """Test getting download URL when resume exists"""
        mock_doc_manager = MagicMock()
        mock_doc_manager.get_download_url = AsyncMock(
            return_value="https://signed-url"
        )

        manager = UserManager(doc_manager=mock_doc_manager)

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value={
                "resume_gcs_key": "users/123/resume.pdf"
            })

            url = await manager.get_resume_download_url("user-123")

            assert url == "https://signed-url"
            mock_doc_manager.get_download_url.assert_called_once_with(
                "users/123/resume.pdf"
            )

    @pytest.mark.asyncio
    async def test_get_download_url_no_resume(self):
        """Test getting download URL when no resume exists"""
        manager = UserManager()

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value=None)

            url = await manager.get_resume_download_url("user-123")

            assert url is None


class TestUserManagerDeleteResume:
    """Test resume deletion"""

    @pytest.mark.asyncio
    async def test_delete_resume_success(self):
        """Test deleting existing resume"""
        mock_doc_manager = MagicMock()
        mock_doc_manager.delete_resume = AsyncMock()

        manager = UserManager(doc_manager=mock_doc_manager)

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value={
                "resume_gcs_key": "users/123/resume.pdf"
            })
            mock_dao.delete_resume = AsyncMock()

            await manager.delete_resume("user-123")

            # Verify GCS delete was called
            mock_doc_manager.delete_resume.assert_called_once_with(
                "users/123/resume.pdf"
            )
            # Verify DAO delete was called
            mock_dao.delete_resume.assert_called_once_with("user-123")

    @pytest.mark.asyncio
    async def test_delete_resume_no_resume(self):
        """Test deleting when no resume exists (no error)"""
        manager = UserManager()

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value=None)

            # Should not raise
            await manager.delete_resume("user-123")


class TestUserManagerPreferences:
    """Test preferences management"""

    @pytest.mark.asyncio
    async def test_update_preferences_success(self):
        """Test updating preferences"""
        manager = UserManager()

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            mock_dao.update_preferences = AsyncMock(return_value={
                "job_preferences": {"remote_only": True}
            })

            result = await manager.update_preferences(
                user_id="user-123",
                preferences={"job_preferences": {"remote_only": True}}
            )

            assert result["job_preferences"]["remote_only"] is True
            mock_dao.update_preferences.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_preferences_invalid_type(self):
        """Test that non-dict preferences raises ValidationException"""
        manager = UserManager()

        with pytest.raises(ValidationException, match="must be a dictionary"):
            await manager.update_preferences(
                user_id="user-123",
                preferences="not a dict"
            )

        with pytest.raises(ValidationException, match="must be a dictionary"):
            await manager.update_preferences(
                user_id="user-123",
                preferences=["list", "not", "dict"]
            )


class TestUserManagerGetContext:
    """Test getting user context"""

    @pytest.mark.asyncio
    async def test_get_user_context(self):
        """Test getting full user context"""
        manager = UserManager()

        with patch('melting.core.user_manager.users_dao') as mock_dao:
            mock_dao.get_user_context = AsyncMock(return_value={
                "resume_text": "John Doe",
                "preferences": {"job": {"remote": True}}
            })

            result = await manager.get_user_context("user-123")

            assert result["resume_text"] == "John Doe"
            assert result["preferences"]["job"]["remote"] is True
