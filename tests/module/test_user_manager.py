"""Module tests for UserManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock
from melting.core.users.user_manager import UserManager
from melting.core.exceptions import ValidationException


class TestUserManagerUploadResume:
    """Test resume upload functionality"""

    @pytest.mark.asyncio
    async def test_upload_resume_success(self):
        """Test successful resume upload flow"""
        # Create manager with mocked dependencies
        mock_doc_service = MagicMock()
        mock_doc_service.upload_resume = AsyncMock(return_value={
            "gcs_key": "users/123/resume_abc.pdf",
            "gcs_bucket": "test-bucket",
            "file_size_bytes": 1000,
        })
        mock_doc_service.get_download_url = AsyncMock(
            return_value="https://storage.example.com/signed-url"
        )
        mock_doc_service.delete_resume = AsyncMock()

        mock_parser = MagicMock()
        mock_parser.extract_text_from_bytes = AsyncMock(
            return_value="John Doe - Software Engineer"
        )

        manager = UserManager(
            doc_service=mock_doc_service,
            parser=mock_parser,
        )

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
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
            mock_doc_service.upload_resume.assert_called_once()

            # Verify text extraction was called
            mock_parser.extract_text_from_bytes.assert_called_once()

            # Verify DAO was called
            mock_dao.update_resume.assert_called_once()

    @pytest.mark.asyncio
    async def test_upload_resume_deletes_old_resume(self):
        """Test that uploading new resume deletes old one from GCS"""
        mock_doc_service = MagicMock()
        mock_doc_service.upload_resume = AsyncMock(return_value={
            "gcs_key": "users/123/resume_new.pdf",
            "gcs_bucket": "test-bucket",
            "file_size_bytes": 1000,
        })
        mock_doc_service.get_download_url = AsyncMock(return_value="https://url")
        mock_doc_service.delete_resume = AsyncMock()

        mock_parser = MagicMock()
        mock_parser.extract_text_from_bytes = AsyncMock(return_value="Text")

        manager = UserManager(doc_service=mock_doc_service, parser=mock_parser)

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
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
            mock_doc_service.delete_resume.assert_called_once_with(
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
        mock_doc_service = MagicMock()
        mock_doc_service.upload_resume = AsyncMock(return_value={
            "gcs_key": "users/123/resume.pdf",
            "gcs_bucket": "test-bucket",
            "file_size_bytes": 1000,
        })
        mock_doc_service.get_download_url = AsyncMock(return_value="https://url")

        mock_parser = MagicMock()
        mock_parser.extract_text_from_bytes = AsyncMock(
            side_effect=Exception("Extraction failed")
        )

        manager = UserManager(doc_service=mock_doc_service, parser=mock_parser)

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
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
        mock_doc_service = MagicMock()
        mock_doc_service.get_download_url = AsyncMock(
            return_value="https://signed-url"
        )

        manager = UserManager(doc_service=mock_doc_service)

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value={
                "resume_gcs_key": "users/123/resume.pdf"
            })

            url = await manager.get_resume_download_url("user-123")

            assert url == "https://signed-url"
            mock_doc_service.get_download_url.assert_called_once_with(
                "users/123/resume.pdf"
            )

    @pytest.mark.asyncio
    async def test_get_download_url_no_resume(self):
        """Test getting download URL when no resume exists"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value=None)

            url = await manager.get_resume_download_url("user-123")

            assert url is None


class TestUserManagerDeleteResume:
    """Test resume deletion"""

    @pytest.mark.asyncio
    async def test_delete_resume_success(self):
        """Test deleting existing resume"""
        mock_doc_service = MagicMock()
        mock_doc_service.delete_resume = AsyncMock()

        manager = UserManager(doc_service=mock_doc_service)

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value={
                "resume_gcs_key": "users/123/resume.pdf"
            })
            mock_dao.delete_resume = AsyncMock()

            await manager.delete_resume("user-123")

            # Verify GCS delete was called
            mock_doc_service.delete_resume.assert_called_once_with(
                "users/123/resume.pdf"
            )
            # Verify DAO delete was called
            mock_dao.delete_resume.assert_called_once_with("user-123")

    @pytest.mark.asyncio
    async def test_delete_resume_no_resume(self):
        """Test deleting when no resume exists (no error)"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_resume_metadata = AsyncMock(return_value=None)

            # Should not raise
            await manager.delete_resume("user-123")


class TestUserManagerGetContext:
    """Test getting user context"""

    @pytest.mark.asyncio
    async def test_get_user_context(self):
        """Test getting full user context"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_user_context = AsyncMock(return_value={
                "resume_text": "John Doe",
                "preferences": {"job": {"remote": True}}
            })

            result = await manager.get_user_context("user-123")

            assert result["resume_text"] == "John Doe"
            assert result["preferences"]["job"]["remote"] is True


class TestUserManagerUsageDetails:
    """Test getting user usage details"""

    @pytest.mark.asyncio
    async def test_get_usage_details_success(self):
        """Test getting detailed usage with all services"""
        manager = UserManager()

        with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao, \
             patch('melting.core.usage_tracking.apollo_usage_tracker.apollo_usage_tracker') as mock_apollo, \
             patch('melting.core.usage_tracking.llm_usage_tracker.llm_usage_tracker') as mock_llm:

            # Mock DAO response
            mock_dao.get_detailed_usage_for_user = AsyncMock(return_value={
                "apollo": {
                    "units_used": 150,
                    "request_count": 15,
                    "operations": {
                        "enrich_organization": {"units": 80, "requests": 8},
                        "search_people": {"units": 70, "requests": 7}
                    }
                },
                "gmail": {
                    "units_used": 45,
                    "request_count": 45,
                    "operations": {
                        "send_email": {"units": 30, "requests": 30},
                        "list_messages": {"units": 15, "requests": 15}
                    }
                },
                "openai": {
                    "units_used": 15000,
                    "request_count": 10,
                    "operations": {
                        "chat_completion": {"units": 15000, "requests": 10}
                    }
                }
            })

            # Mock quota responses
            mock_apollo.get_remaining_quota = AsyncMock(return_value={
                "global_remaining": 850,
                "user_remaining": 50,
                "global_limit": 1000,
                "user_limit": 200,
                "global_used": 150,
                "user_used": 150,
                "period": "month"
            })

            mock_llm.get_remaining_quota = AsyncMock(return_value={
                "global_remaining": 85000,
                "user_remaining": 5000,
                "global_limit": 100000,
                "user_limit": 20000,
                "global_used": 15000,
                "user_used": 15000,
                "period": "day"
            })

            result = await manager.get_user_usage_details("user-123")

            # Verify Apollo section
            assert result["apollo"]["units_used"] == 150
            assert result["apollo"]["request_count"] == 15
            assert result["apollo"]["quota"]["user_remaining"] == 50
            assert result["apollo"]["quota"]["user_limit"] == 200
            assert result["apollo"]["operations"]["enrich_organization"]["units"] == 80
            assert result["apollo"]["operations"]["enrich_organization"]["requests"] == 8

            # Verify Gmail section (no quota)
            assert result["gmail"]["units_used"] == 45
            assert result["gmail"]["request_count"] == 45
            assert result["gmail"]["quota"] is None
            assert result["gmail"]["operations"]["send_email"]["units"] == 30

            # Verify OpenAI section
            assert result["openai"]["units_used"] == 15000
            assert result["openai"]["request_count"] == 10
            assert result["openai"]["quota"]["user_remaining"] == 5000
            assert result["openai"]["quota"]["user_limit"] == 20000

            # Verify period info
            assert result["period"] == "month"
            assert "period_value" in result

    @pytest.mark.asyncio
    async def test_get_usage_details_empty_usage(self):
        """Test usage details when user has no usage"""
        manager = UserManager()

        with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao, \
             patch('melting.core.usage_tracking.apollo_usage_tracker.apollo_usage_tracker') as mock_apollo, \
             patch('melting.core.usage_tracking.llm_usage_tracker.llm_usage_tracker') as mock_llm:

            # DAO returns zero usage
            mock_dao.get_detailed_usage_for_user = AsyncMock(return_value={
                "apollo": {"units_used": 0, "request_count": 0, "operations": {}},
                "gmail": {"units_used": 0, "request_count": 0, "operations": {}},
                "openai": {"units_used": 0, "request_count": 0, "operations": {}}
            })

            mock_apollo.get_remaining_quota = AsyncMock(return_value={
                "global_remaining": 1000, "user_remaining": 200,
                "global_limit": 1000, "user_limit": 200,
                "global_used": 0, "user_used": 0, "period": "month"
            })

            mock_llm.get_remaining_quota = AsyncMock(return_value={
                "global_remaining": 100000, "user_remaining": 20000,
                "global_limit": 100000, "user_limit": 20000,
                "global_used": 0, "user_used": 0, "period": "day"
            })

            result = await manager.get_user_usage_details("new-user")

            # Verify all services have zero usage
            assert result["apollo"]["units_used"] == 0
            assert result["apollo"]["operations"] == {}
            assert result["gmail"]["units_used"] == 0
            assert result["gmail"]["operations"] == {}
            assert result["openai"]["units_used"] == 0
            assert result["openai"]["operations"] == {}

    @pytest.mark.asyncio
    async def test_get_usage_details_with_day_period(self):
        """Test usage details with day period parameter"""
        manager = UserManager()

        with patch('melting.core.dao.api_usage_dao.api_usage_dao') as mock_dao, \
             patch('melting.core.usage_tracking.apollo_usage_tracker.apollo_usage_tracker') as mock_apollo, \
             patch('melting.core.usage_tracking.llm_usage_tracker.llm_usage_tracker') as mock_llm:

            mock_dao.get_detailed_usage_for_user = AsyncMock(return_value={
                "apollo": {"units_used": 0, "request_count": 0, "operations": {}},
                "gmail": {"units_used": 0, "request_count": 0, "operations": {}},
                "openai": {"units_used": 0, "request_count": 0, "operations": {}}
            })

            mock_apollo.get_remaining_quota = AsyncMock(return_value={
                "user_remaining": 200, "user_limit": 200,
                "global_remaining": 1000, "global_limit": 1000
            })

            mock_llm.get_remaining_quota = AsyncMock(return_value={
                "user_remaining": 20000, "user_limit": 20000,
                "global_remaining": 100000, "global_limit": 100000
            })

            result = await manager.get_user_usage_details("user-123", period='day')

            # Verify period is day
            assert result["period"] == "day"
            # period_value should be in YYYY-MM-DD format
            assert len(result["period_value"]) == 10


class TestUserManagerGetDashboardStats:
    """Test get_dashboard_stats functionality"""

    @pytest.mark.asyncio
    async def test_get_dashboard_stats_success(self):
        """Test getting dashboard stats returns aggregated data"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.pipeline_dao') as mock_dao:
            mock_dao.get_companies_by_status = AsyncMock(return_value={
                "researching": 5,
                "applied": 3,
                "interviewing": 2,
            })
            mock_dao.get_jobs_by_status = AsyncMock(return_value={
                "interested": 10,
                "applied": 5,
            })
            mock_dao.get_contacts_by_status = AsyncMock(return_value={
                "researching": 8,
                "waiting_for_response": 4,
            })
            mock_dao.get_messages_by_status = AsyncMock(return_value={
                "sent": 15,
                "draft": 3,
            })
            mock_dao.get_recent_activity = AsyncMock(return_value=[
                {"type": "company", "action": "tracked", "name": "Acme Corp"},
                {"type": "job", "action": "applied", "title": "Engineer"},
            ])

            result = await manager.get_dashboard_stats("user-123")

            assert result["companies"]["total"] == 10
            assert result["companies"]["by_status"]["researching"] == 5
            assert result["jobs"]["total"] == 15
            assert result["contacts"]["total"] == 12
            assert result["messages"]["total"] == 18
            assert len(result["recent_activity"]) == 2

    @pytest.mark.asyncio
    async def test_get_dashboard_stats_empty(self):
        """Test getting dashboard stats for user with no activity"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.pipeline_dao') as mock_dao:
            mock_dao.get_companies_by_status = AsyncMock(return_value={})
            mock_dao.get_jobs_by_status = AsyncMock(return_value={})
            mock_dao.get_contacts_by_status = AsyncMock(return_value={})
            mock_dao.get_messages_by_status = AsyncMock(return_value={})
            mock_dao.get_recent_activity = AsyncMock(return_value=[])

            result = await manager.get_dashboard_stats("user-123")

            assert result["companies"]["total"] == 0
            assert result["jobs"]["total"] == 0
            assert result["contacts"]["total"] == 0
            assert result["messages"]["total"] == 0
            assert result["recent_activity"] == []


class TestUserManagerGetValidGmailCredentials:
    """Test get_valid_gmail_credentials functionality"""

    @pytest.mark.asyncio
    async def test_get_valid_credentials_returns_cached(self):
        """Test returns cached token when not expired"""
        from datetime import datetime, timedelta
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao, \
             patch('melting.core.users.user_manager.decrypt_token') as mock_decrypt:

            # Token expires in 1 hour (still valid)
            mock_dao.get_gmail_credentials = AsyncMock(return_value={
                "access_token_encrypted": b"encrypted_token",
                "refresh_token_encrypted": b"encrypted_refresh",
                "expires_at": datetime.now() + timedelta(hours=1),
                "gmail_email": "user@gmail.com",
            })
            mock_decrypt.return_value = "access_token_123"

            access_token, email = await manager.get_valid_gmail_credentials("user-123")

            assert access_token == "access_token_123"
            assert email == "user@gmail.com"
            mock_decrypt.assert_called_once_with(b"encrypted_token")

    @pytest.mark.asyncio
    async def test_get_valid_credentials_refreshes_expired(self):
        """Test refreshes token when expired"""
        from datetime import datetime, timedelta
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao, \
             patch('melting.core.users.user_manager.decrypt_token') as mock_decrypt, \
             patch('melting.core.users.user_manager.encrypt_token') as mock_encrypt, \
             patch('melting.core.users.user_manager.gmail_client') as mock_gmail:

            # Token expired 1 hour ago
            mock_dao.get_gmail_credentials = AsyncMock(return_value={
                "access_token_encrypted": b"old_encrypted",
                "refresh_token_encrypted": b"refresh_encrypted",
                "expires_at": datetime.now() - timedelta(hours=1),
                "gmail_email": "user@gmail.com",
            })
            mock_decrypt.return_value = "old_refresh_token"
            mock_gmail.refresh_access_token = AsyncMock(return_value={
                "access_token": "new_access_token",
                "expires_at": datetime.now() + timedelta(hours=1),
            })
            mock_encrypt.return_value = b"new_encrypted"
            mock_dao.update_gmail_access_token = AsyncMock()

            access_token, email = await manager.get_valid_gmail_credentials("user-123")

            assert access_token == "new_access_token"
            assert email == "user@gmail.com"
            mock_gmail.refresh_access_token.assert_called_once()
            mock_dao.update_gmail_access_token.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_valid_credentials_not_connected(self):
        """Test raises ValidationException when Gmail not connected"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_gmail_credentials = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="Gmail not connected"):
                await manager.get_valid_gmail_credentials("user-123")
