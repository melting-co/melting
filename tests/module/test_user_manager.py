"""Module tests for UserManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock, mock_open
from melting.core.users.user_manager import UserManager
from melting.core.exceptions import ValidationException, SystemOperationException
from melting.core.matching.models import UserProfile, Function, Seniority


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


# ============================================
# PROFILE MANAGEMENT TESTS
# ============================================


class TestUserManagerGetProfile:
    """Test get_profile functionality"""

    @pytest.mark.asyncio
    async def test_get_profile_success(self):
        """Test getting existing profile"""
        manager = UserManager()

        mock_profile = {
            "summary": "I am a software engineer",
            "function": "engineering",
            "seniority": "senior",
            "years_experience": 8,
            "years_in_function": 6,
            "skills": [{"name": "Python", "proficiency": "expert", "description": "8 years"}],
        }

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=mock_profile)

            result = await manager.get_profile("user-123")

            assert result == mock_profile
            assert result["function"] == "engineering"
            mock_dao.get_profile.assert_called_once_with("user-123")

    @pytest.mark.asyncio
    async def test_get_profile_no_profile(self):
        """Test getting profile when none exists"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=None)

            result = await manager.get_profile("user-123")

            assert result is None


class TestUserManagerGenerateProfile:
    """Test generate_profile functionality"""

    @pytest.mark.asyncio
    async def test_generate_profile_success(self):
        """Test successful profile generation from resume"""
        manager = UserManager()

        mock_profile = UserProfile(
            summary="I am a senior software engineer with 8 years of experience.",
            function=Function.ENGINEERING,
            seniority=Seniority.SENIOR,
            years_experience=8,
            years_in_function=6,
            skills=[],
            goals=[],
            values=[],
            passions=[],
        )

        with patch('melting.core.users.user_manager.users_dao') as mock_dao, \
             patch('melting.core.llm.llm_manager') as mock_llm, \
             patch('aiofiles.open', create=True) as mock_aiofiles:

            # Mock file read
            mock_file = AsyncMock()
            mock_file.__aenter__.return_value.read = AsyncMock(
                return_value="Profile generation prompt template"
            )
            mock_aiofiles.return_value = mock_file

            # Mock LLM
            mock_llm.structured = AsyncMock(return_value=mock_profile)
            mock_dao.update_profile = AsyncMock()

            result = await manager.generate_profile(
                user_id="user-123",
                resume_text="John Doe - Senior Software Engineer with 8 years of experience at Google and Meta. "
                           "Expert in Python, distributed systems, and machine learning infrastructure. "
                           "Led teams of 5-10 engineers building scalable data pipelines.",
                preferences={"goals": [{"goal": "Join AI startup", "timeframe": "short_term"}]},
                anything_else="Looking for remote roles",
            )

            assert result.function == Function.ENGINEERING
            assert result.seniority == Seniority.SENIOR
            assert result.years_experience == 8
            assert result.generated_at is not None
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_profile_no_resume(self):
        """Test generate_profile fails without resume"""
        manager = UserManager()

        with pytest.raises(ValidationException, match="Resume text is required"):
            await manager.generate_profile(
                user_id="user-123",
                resume_text="",
            )

    @pytest.mark.asyncio
    async def test_generate_profile_resume_too_short(self):
        """Test generate_profile fails with short resume"""
        manager = UserManager()

        with pytest.raises(ValidationException, match="must be at least 100 characters"):
            await manager.generate_profile(
                user_id="user-123",
                resume_text="Too short",
            )


class TestUserManagerUpdateProfile:
    """Test update_profile functionality"""

    @pytest.mark.asyncio
    async def test_update_profile_success(self):
        """Test updating existing profile fields"""
        manager = UserManager()

        existing_profile = {
            "summary": "Old summary",
            "function": "engineering",
            "seniority": "senior",
            "years_experience": 8,
            "years_in_function": 6,
            "skills": [],
            "goals": [],
            "values": [],
            "passions": [],
            "secondary_functions": [],
            "target_titles": [],
            "industries": [],
            "preferred_stages": [],
            "preferred_sizes": [],
            "preferred_industries": [],
            "locations": [],
            "generated_at": "2025-01-01T00:00:00Z",
        }

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=existing_profile)
            mock_dao.update_profile = AsyncMock()

            result = await manager.update_profile(
                user_id="user-123",
                updates={"summary": "New summary", "seniority": "staff"},
            )

            assert result.summary == "New summary"
            assert result.seniority == Seniority.STAFF
            assert result.last_edited_at is not None
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_profile_no_profile(self):
        """Test update_profile fails when no profile exists"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="No profile exists"):
                await manager.update_profile(
                    user_id="user-123",
                    updates={"summary": "New summary"},
                )


class TestUserManagerSkillMethods:
    """Test skill CRUD methods"""

    def _get_mock_profile(self):
        """Helper to create mock profile with skills"""
        return {
            "summary": "Engineer",
            "function": "engineering",
            "seniority": "senior",
            "years_experience": 8,
            "years_in_function": 6,
            "skills": [
                {"name": "Python", "proficiency": "expert", "description": "8 years", "years": 8}
            ],
            "goals": [],
            "values": [],
            "passions": [],
            "secondary_functions": [],
            "target_titles": [],
            "industries": [],
            "preferred_stages": [],
            "preferred_sizes": [],
            "preferred_industries": [],
            "locations": [],
            "generated_at": "2025-01-01T00:00:00Z",
        }

    @pytest.mark.asyncio
    async def test_add_skill_success(self):
        """Test adding a new skill"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            result = await manager.add_skill(
                user_id="user-123",
                name="JavaScript",
                proficiency="advanced",
                description="5 years frontend development",
                years=5,
            )

            assert result["skill"]["name"] == "JavaScript"
            assert result["skill"]["proficiency"] == "advanced"
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_add_skill_duplicate(self):
        """Test adding duplicate skill fails"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())

            with pytest.raises(ValidationException, match="already exists"):
                await manager.add_skill(
                    user_id="user-123",
                    name="Python",  # Already exists
                    proficiency="expert",
                    description="Duplicate",
                )

    @pytest.mark.asyncio
    async def test_update_skill_success(self):
        """Test updating existing skill"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            result = await manager.update_skill(
                user_id="user-123",
                name="Python",
                updates={"proficiency": "advanced", "years": 10},
            )

            assert result["skill"]["proficiency"] == "advanced"
            assert result["skill"]["years"] == 10

    @pytest.mark.asyncio
    async def test_update_skill_not_found(self):
        """Test updating non-existent skill fails"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())

            with pytest.raises(ValidationException, match="not found"):
                await manager.update_skill(
                    user_id="user-123",
                    name="NonExistent",
                    updates={"proficiency": "advanced"},
                )

    @pytest.mark.asyncio
    async def test_remove_skill_success(self):
        """Test removing existing skill"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            await manager.remove_skill(user_id="user-123", name="Python")

            # Verify update was called with empty skills list
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_skill_not_found(self):
        """Test removing non-existent skill fails"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())

            with pytest.raises(ValidationException, match="not found"):
                await manager.remove_skill(user_id="user-123", name="NonExistent")


class TestUserManagerPassionMethods:
    """Test passion CRUD methods"""

    def _get_mock_profile(self):
        """Helper to create mock profile with passions"""
        return {
            "summary": "Engineer",
            "function": "engineering",
            "seniority": "senior",
            "years_experience": 8,
            "years_in_function": 6,
            "skills": [],
            "goals": [],
            "values": [],
            "passions": [
                {"topic": "AI Agents", "description": "Building agentic systems"}
            ],
            "secondary_functions": [],
            "target_titles": [],
            "industries": [],
            "preferred_stages": [],
            "preferred_sizes": [],
            "preferred_industries": [],
            "locations": [],
            "generated_at": "2025-01-01T00:00:00Z",
        }

    @pytest.mark.asyncio
    async def test_add_passion_success(self):
        """Test adding a new passion"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            result = await manager.add_passion(
                user_id="user-123",
                topic="Developer Tooling",
                description="Building tools that improve developer productivity",
            )

            assert result["passion"]["topic"] == "Developer Tooling"
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_passion_success(self):
        """Test removing existing passion"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            await manager.remove_passion(user_id="user-123", topic="AI Agents")

            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_passion_not_found(self):
        """Test removing non-existent passion fails"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())

            with pytest.raises(ValidationException, match="not found"):
                await manager.remove_passion(user_id="user-123", topic="NonExistent")


class TestUserManagerGoalMethods:
    """Test goal CRUD methods"""

    def _get_mock_profile(self):
        """Helper to create mock profile with goals"""
        return {
            "summary": "Engineer",
            "function": "engineering",
            "seniority": "senior",
            "years_experience": 8,
            "years_in_function": 6,
            "skills": [],
            "goals": [
                {"goal": "Join AI startup", "timeframe": "short_term", "description": None}
            ],
            "values": [],
            "passions": [],
            "secondary_functions": [],
            "target_titles": [],
            "industries": [],
            "preferred_stages": [],
            "preferred_sizes": [],
            "preferred_industries": [],
            "locations": [],
            "generated_at": "2025-01-01T00:00:00Z",
        }

    @pytest.mark.asyncio
    async def test_add_goal_success(self):
        """Test adding a new goal"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            result = await manager.add_goal(
                user_id="user-123",
                goal="Become engineering manager",
                timeframe="mid_term",
                description="Transition to leadership",
            )

            assert result["goal"]["goal"] == "Become engineering manager"
            assert result["goal"]["timeframe"] == "mid_term"
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_goal_success(self):
        """Test removing existing goal"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            await manager.remove_goal(user_id="user-123", goal="Join AI startup")

            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_goal_not_found(self):
        """Test removing non-existent goal fails"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())

            with pytest.raises(ValidationException, match="not found"):
                await manager.remove_goal(user_id="user-123", goal="NonExistent")


class TestUserManagerValueMethods:
    """Test value CRUD methods"""

    def _get_mock_profile(self):
        """Helper to create mock profile with values"""
        return {
            "summary": "Engineer",
            "function": "engineering",
            "seniority": "senior",
            "years_experience": 8,
            "years_in_function": 6,
            "skills": [],
            "goals": [],
            "values": [
                {"value": "Autonomy", "description": "I thrive with ownership"}
            ],
            "passions": [],
            "secondary_functions": [],
            "target_titles": [],
            "industries": [],
            "preferred_stages": [],
            "preferred_sizes": [],
            "preferred_industries": [],
            "locations": [],
            "generated_at": "2025-01-01T00:00:00Z",
        }

    @pytest.mark.asyncio
    async def test_add_value_success(self):
        """Test adding a new value"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            result = await manager.add_value(
                user_id="user-123",
                value="Impact",
                description="I want my work to matter",
            )

            assert result["value"]["value"] == "Impact"
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_value_success(self):
        """Test removing existing value"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            await manager.remove_value(user_id="user-123", value="Autonomy")

            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_value_not_found(self):
        """Test removing non-existent value fails"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())

            with pytest.raises(ValidationException, match="not found"):
                await manager.remove_value(user_id="user-123", value="NonExistent")


class TestUserManagerSummaryMethods:
    """Test summary update/regenerate methods"""

    def _get_mock_profile(self):
        """Helper to create mock profile"""
        return {
            "summary": "Old summary",
            "function": "engineering",
            "seniority": "senior",
            "years_experience": 8,
            "years_in_function": 6,
            "skills": [{"name": "Python", "proficiency": "expert", "description": "8 years", "years": 8}],
            "goals": [{"goal": "Join AI startup", "timeframe": "short_term", "description": None}],
            "values": [{"value": "Autonomy", "description": "I thrive with ownership"}],
            "passions": [{"topic": "AI Agents", "description": "Building agentic systems"}],
            "secondary_functions": [],
            "target_titles": [],
            "industries": [],
            "preferred_stages": [],
            "preferred_sizes": [],
            "preferred_industries": [],
            "locations": [],
            "generated_at": "2025-01-01T00:00:00Z",
        }

    @pytest.mark.asyncio
    async def test_update_summary_success(self):
        """Test updating summary directly"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()

            await manager.update_summary(
                user_id="user-123",
                summary="New compelling summary about my career journey.",
            )

            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_summary_no_profile(self):
        """Test update_summary fails when no profile exists"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="No profile exists"):
                await manager.update_summary(
                    user_id="user-123",
                    summary="New summary",
                )

    @pytest.mark.asyncio
    async def test_regenerate_summary_success(self):
        """Test regenerating summary via LLM"""
        manager = UserManager()

        mock_llm_response = MagicMock()
        mock_llm_response.content = "Regenerated compelling summary."

        with patch('melting.core.users.user_manager.users_dao') as mock_dao, \
             patch('melting.core.llm.llm_manager') as mock_llm:

            mock_dao.get_profile = AsyncMock(return_value=self._get_mock_profile())
            mock_dao.update_profile = AsyncMock()
            mock_llm.complete = AsyncMock(return_value=mock_llm_response)

            result = await manager.regenerate_summary(
                user_id="user-123",
                focus_areas=["AI experience", "leadership"],
            )

            assert result == "Regenerated compelling summary."
            mock_llm.complete.assert_called_once()
            mock_dao.update_profile.assert_called_once()

    @pytest.mark.asyncio
    async def test_regenerate_summary_no_profile(self):
        """Test regenerate_summary fails when no profile exists"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="No profile exists"):
                await manager.regenerate_summary(user_id="user-123")


class TestUserManagerRequireProfile:
    """Test _require_profile helper"""

    @pytest.mark.asyncio
    async def test_require_profile_exists(self):
        """Test _require_profile returns profile when exists"""
        manager = UserManager()

        mock_profile = {"summary": "Test", "function": "engineering"}

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=mock_profile)

            result = await manager._require_profile("user-123")

            assert result == mock_profile

    @pytest.mark.asyncio
    async def test_require_profile_not_exists(self):
        """Test _require_profile raises when no profile"""
        manager = UserManager()

        with patch('melting.core.users.user_manager.users_dao') as mock_dao:
            mock_dao.get_profile = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="No profile exists"):
                await manager._require_profile("user-123")


class TestUserManagerFormatProfilePreferences:
    """Test _format_profile_preferences helper"""

    def test_format_preferences_full(self):
        """Test formatting all preference types"""
        manager = UserManager()

        preferences = {
            "goals": [
                {"goal": "Join AI startup", "timeframe": "short_term", "description": "As founding engineer"}
            ],
            "values": [
                {"value": "Autonomy", "description": "I need ownership"}
            ],
            "passions": [
                {"topic": "AI Agents", "description": "Building agentic systems"}
            ],
            "preferred_stages": ["seed", "series_a"],
            "preferred_sizes": ["1-10", "11-50"],
            "preferred_industries": ["AI/ML", "Developer Tools"],
            "remote_preference": "remote",
            "locations": ["San Francisco", "New York"],
            "min_salary": 200000,
            "target_titles": ["Staff Engineer", "Principal Engineer"],
        }

        result = manager._format_profile_preferences(preferences)

        assert "Join AI startup" in result
        assert "Autonomy" in result
        assert "AI Agents" in result
        assert "seed, series_a" in result
        assert "1-10, 11-50" in result
        assert "AI/ML, Developer Tools" in result
        assert "remote" in result
        assert "San Francisco, New York" in result
        assert "$200,000" in result
        assert "Staff Engineer, Principal Engineer" in result

    def test_format_preferences_empty(self):
        """Test formatting empty preferences"""
        manager = UserManager()

        result = manager._format_profile_preferences({})

        assert result == "None provided"

    def test_format_preferences_partial(self):
        """Test formatting partial preferences"""
        manager = UserManager()

        preferences = {
            "remote_preference": "hybrid",
            "min_salary": 150000,
        }

        result = manager._format_profile_preferences(preferences)

        assert "hybrid" in result
        assert "$150,000" in result
        assert "Goals:" not in result
