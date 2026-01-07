"""Module tests for InboxMonitoringService"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.exceptions import ValidationException


# Patch paths - patch where imports are USED, not where they're defined
PATCH_GMAIL_CLIENT = 'melting.core.outreach.inbox_monitoring.gmail_client'
PATCH_DECRYPT_TOKEN = 'melting.core.outreach.inbox_monitoring.decrypt_token'
# Local imports inside functions - patch at definition
PATCH_USERS_DAO = 'melting.core.dao.users_dao.users_dao'
PATCH_MESSAGES_DAO = 'melting.core.dao.messages_dao.messages_dao'
PATCH_CONTACTS_DAO = 'melting.core.dao.contacts_dao.contacts_dao'
PATCH_SEQUENCES_DAO = 'melting.core.dao.sequences_dao.sequences_dao'
PATCH_SEQUENCE_MANAGER = 'melting.core.outreach.sequence_manager.sequence_manager'
PATCH_ENCRYPT_TOKEN = 'melting.core.utils.encryption.encrypt_token'


@pytest.fixture
def mock_gmail_credentials():
    """Sample Gmail credentials for testing"""
    return {
        "gmail_email": "user@gmail.com",
        "access_token_encrypted": "encrypted_token",
        "refresh_token_encrypted": "encrypted_refresh",
        "expires_at": datetime.now() + timedelta(hours=1)
    }


@pytest.fixture
def mock_active_enrollments():
    """Sample active enrollments from sequences"""
    return [
        {
            "enrollment_id": "enrollment-1",
            "sequence_id": "sequence-1",
            "contact_id": "contact-1",
            "enrollment_status": "active",
            "current_step": 1,
            "company_id": "company-1",
            "user_id": "test-user-id",
            "first_name": "John",
            "last_name": "Doe",
            "contact_email": "john@example.com",
            "company_name": "Acme Corp"
        },
        {
            "enrollment_id": "enrollment-2",
            "sequence_id": "sequence-1",
            "contact_id": "contact-2",
            "enrollment_status": "draft_pending",
            "current_step": 2,
            "company_id": "company-2",
            "user_id": "test-user-id",
            "first_name": "Jane",
            "last_name": "Smith",
            "contact_email": "jane@example.com",
            "company_name": "Tech Inc"
        }
    ]


@pytest.fixture
def mock_sent_messages():
    """Sample sent messages with thread IDs"""
    return [
        {
            "contact_id": "contact-1",
            "gmail_thread_id": "thread-123",
            "gmail_message_id": "msg-123",
            "sent_at": datetime.now() - timedelta(days=2)
        },
        {
            "contact_id": "contact-2",
            "gmail_thread_id": "thread-456",
            "gmail_message_id": "msg-456",
            "sent_at": datetime.now() - timedelta(days=3)
        }
    ]


class TestScanUserInbox:
    """Tests for scan_user_inbox method"""

    @pytest.mark.asyncio
    async def test_scan_user_inbox_no_gmail_connected(self):
        """Test that scan fails if Gmail not connected"""
        with patch(PATCH_USERS_DAO) as mock_users_dao:
            mock_users_dao.get_gmail_credentials = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="Gmail not connected"):
                await inbox_monitoring.scan_user_inbox("test-user-id")

    @pytest.mark.asyncio
    async def test_scan_user_inbox_no_active_enrollments(
        self, mock_gmail_credentials
    ):
        """Test scan with no active enrollments returns zero responses"""
        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_SEQUENCES_DAO) as mock_sequences_dao, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_sequences_dao.get_active_enrollments_for_user = AsyncMock(
                return_value=[]
            )
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            assert result["responses_detected"] == 0

    @pytest.mark.asyncio
    async def test_scan_user_inbox_no_sent_messages(
        self, mock_gmail_credentials, mock_active_enrollments
    ):
        """Test scan with no sent messages returns zero responses"""
        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_SEQUENCES_DAO) as mock_sequences_dao, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_sequences_dao.get_active_enrollments_for_user = AsyncMock(
                return_value=mock_active_enrollments
            )
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=[]
            )
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            assert result["responses_detected"] == 0

    @pytest.mark.asyncio
    async def test_scan_user_inbox_detects_response(
        self, mock_gmail_credentials, mock_active_enrollments, mock_sent_messages
    ):
        """Test that inbox scan detects responses and updates enrollment status"""
        inbox_messages = [
            {"id": "inbox-msg-1", "threadId": "thread-123"}  # Response to contact-1
        ]
        full_message = {
            "id": "inbox-msg-1",
            "threadId": "thread-123",
            "payload": {
                "headers": [
                    {"name": "From", "value": "john@example.com"},
                    {"name": "Subject", "value": "Re: Hello"}
                ],
                "body": {"data": "VGhhbmtzIGZvciByZWFjaGluZyBvdXQh"}
            }
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_CONTACTS_DAO) as mock_contacts_dao, \
             patch(PATCH_SEQUENCES_DAO) as mock_sequences_dao, \
             patch(PATCH_SEQUENCE_MANAGER) as mock_sequence_manager, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_sequences_dao.get_active_enrollments_for_user = AsyncMock(
                return_value=mock_active_enrollments
            )
            mock_sequence_manager.mark_enrollment_responded = AsyncMock(return_value=True)
            mock_contacts_dao.set_last_response_at = AsyncMock(return_value=None)
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=mock_sent_messages
            )
            mock_messages_dao.has_received_message_by_gmail_id = AsyncMock(
                return_value=False
            )
            mock_messages_dao.create_message = AsyncMock(return_value=None)
            mock_gmail.list_messages = AsyncMock(return_value=inbox_messages)
            mock_gmail.get_message = AsyncMock(return_value=full_message)
            mock_gmail.parse_message_headers = MagicMock(
                return_value={"from": "john@example.com", "subject": "Re: Hello"}
            )
            mock_gmail.parse_message_body = MagicMock(
                return_value="Thanks for reaching out!"
            )
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            # Verify response was detected
            assert result["responses_detected"] == 1

            # Verify enrollment was marked as responded
            mock_sequence_manager.mark_enrollment_responded.assert_called_once_with(
                "enrollment-1"
            )

            # Verify last_response_at was set
            mock_contacts_dao.set_last_response_at.assert_called_once()

            # Verify message was recorded
            mock_messages_dao.create_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_scan_user_inbox_skips_own_messages(
        self, mock_gmail_credentials, mock_active_enrollments, mock_sent_messages
    ):
        """Test that inbox scan skips messages sent by the user themselves"""
        inbox_messages = [
            {"id": "inbox-msg-1", "threadId": "thread-123"}
        ]
        full_message = {
            "id": "inbox-msg-1",
            "threadId": "thread-123",
            "payload": {
                "headers": [
                    {"name": "From", "value": "user@gmail.com"},  # Same as user email
                    {"name": "Subject", "value": "Re: Hello"}
                ]
            }
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_SEQUENCES_DAO) as mock_sequences_dao, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_sequences_dao.get_active_enrollments_for_user = AsyncMock(
                return_value=mock_active_enrollments
            )
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=mock_sent_messages
            )
            mock_messages_dao.has_received_message_by_gmail_id = AsyncMock(
                return_value=False
            )
            mock_gmail.list_messages = AsyncMock(return_value=inbox_messages)
            mock_gmail.get_message = AsyncMock(return_value=full_message)
            mock_gmail.parse_message_headers = MagicMock(
                return_value={"from": "user@gmail.com", "subject": "Re: Hello"}
            )
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            # No responses should be detected (message was from self)
            assert result["responses_detected"] == 0

    @pytest.mark.asyncio
    async def test_scan_user_inbox_skips_already_recorded_responses(
        self, mock_gmail_credentials, mock_active_enrollments, mock_sent_messages
    ):
        """Test that scan skips responses we already recorded"""
        inbox_messages = [
            {"id": "inbox-msg-1", "threadId": "thread-123"}
        ]

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_SEQUENCES_DAO) as mock_sequences_dao, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_sequences_dao.get_active_enrollments_for_user = AsyncMock(
                return_value=mock_active_enrollments
            )
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=mock_sent_messages
            )
            # Already recorded this response
            mock_messages_dao.has_received_message_by_gmail_id = AsyncMock(
                return_value=True
            )
            mock_gmail.list_messages = AsyncMock(return_value=inbox_messages)
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            # No new responses should be detected
            assert result["responses_detected"] == 0

    @pytest.mark.asyncio
    async def test_scan_user_inbox_refreshes_expired_token(self, mock_active_enrollments):
        """Test that expired tokens are refreshed"""
        expired_credentials = {
            "gmail_email": "user@gmail.com",
            "access_token_encrypted": "encrypted_token",
            "refresh_token_encrypted": "encrypted_refresh",
            "expires_at": datetime.now() - timedelta(hours=1)  # Expired
        }
        new_tokens = {
            "access_token": "new_access_token",
            "expires_at": datetime.now() + timedelta(hours=1)
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_SEQUENCES_DAO) as mock_sequences_dao, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt, \
             patch(PATCH_ENCRYPT_TOKEN) as mock_encrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=expired_credentials
            )
            mock_users_dao.update_gmail_access_token = AsyncMock(
                return_value=None
            )
            mock_sequences_dao.get_active_enrollments_for_user = AsyncMock(
                return_value=[]
            )
            mock_gmail.refresh_access_token = AsyncMock(
                return_value=new_tokens
            )
            mock_decrypt.return_value = "decrypted_refresh_token"
            mock_encrypt.return_value = "encrypted_new_token"

            await inbox_monitoring.scan_user_inbox("test-user-id")

            # Verify token was refreshed
            mock_gmail.refresh_access_token.assert_called_once()
            mock_users_dao.update_gmail_access_token.assert_called_once()

    @pytest.mark.asyncio
    async def test_scan_user_inbox_multiple_responses(
        self, mock_gmail_credentials, mock_active_enrollments, mock_sent_messages
    ):
        """Test that scan counts multiple responses correctly"""
        inbox_messages = [
            {"id": "inbox-msg-1", "threadId": "thread-123"},  # Response from contact 1
            {"id": "inbox-msg-2", "threadId": "thread-456"},  # Response from contact 2
        ]

        def make_full_message(msg_id, from_addr):
            return {
                "id": msg_id,
                "payload": {
                    "headers": [
                        {"name": "From", "value": from_addr},
                        {"name": "Subject", "value": "Re: Hello"}
                    ]
                }
            }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_CONTACTS_DAO) as mock_contacts_dao, \
             patch(PATCH_SEQUENCES_DAO) as mock_sequences_dao, \
             patch(PATCH_SEQUENCE_MANAGER) as mock_sequence_manager, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_sequences_dao.get_active_enrollments_for_user = AsyncMock(
                return_value=mock_active_enrollments
            )
            mock_sequence_manager.mark_enrollment_responded = AsyncMock(return_value=True)
            mock_contacts_dao.set_last_response_at = AsyncMock(return_value=None)
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=mock_sent_messages
            )
            mock_messages_dao.has_received_message_by_gmail_id = AsyncMock(
                return_value=False
            )
            mock_messages_dao.create_message = AsyncMock(return_value=None)
            mock_gmail.list_messages = AsyncMock(return_value=inbox_messages)
            mock_gmail.get_message = AsyncMock(
                side_effect=[
                    make_full_message("inbox-msg-1", "john@example.com"),
                    make_full_message("inbox-msg-2", "jane@example.com"),
                ]
            )
            mock_gmail.parse_message_headers = MagicMock(
                side_effect=[
                    {"from": "john@example.com", "subject": "Re: Hello"},
                    {"from": "jane@example.com", "subject": "Re: Hello"},
                ]
            )
            mock_gmail.parse_message_body = MagicMock(return_value="Thanks!")
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            # Should detect 2 responses
            assert result["responses_detected"] == 2
            assert mock_sequence_manager.mark_enrollment_responded.call_count == 2
