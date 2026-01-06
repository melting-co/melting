"""Module tests for InboxMonitoringService"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.exceptions import ValidationException


# Patch paths - patch where imports are USED, not where they're defined
# Module-level imports in inbox_monitoring.py need to be patched there
PATCH_CONTACT_LIFECYCLE = 'melting.core.outreach.inbox_monitoring.contact_lifecycle_manager'
PATCH_GMAIL_CLIENT = 'melting.core.outreach.inbox_monitoring.gmail_client'
PATCH_DECRYPT_TOKEN = 'melting.core.outreach.inbox_monitoring.decrypt_token'
# Local imports inside functions - patch at definition
PATCH_USERS_DAO = 'melting.core.dao.users_dao.users_dao'
PATCH_MESSAGES_DAO = 'melting.core.dao.messages_dao.messages_dao'
PATCH_NOTIFICATIONS_DAO = 'melting.core.dao.notifications_dao.notifications_dao'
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
def mock_contacts_to_monitor():
    """Sample contacts to monitor"""
    return {
        "waiting": [
            {
                "contact_id": "waiting-contact-1",
                "status": "waiting_for_response",
                "first_name": "John",
                "last_name": "Doe",
                "contact_email": "john@example.com",
                "company_id": "company-1",
                "company_name": "Acme Corp"
            }
        ],
        "needs_reply": [
            {
                "contact_id": "needs-reply-contact-1",
                "status": "needs_reply",
                "first_name": "Jane",
                "last_name": "Smith",
                "contact_email": "jane@example.com",
                "company_id": "company-2",
                "company_name": "Tech Inc"
            }
        ]
    }


@pytest.fixture
def mock_sent_messages():
    """Sample sent messages with thread IDs"""
    return [
        {
            "contact_id": "waiting-contact-1",
            "gmail_thread_id": "thread-123",
            "gmail_message_id": "msg-123",
            "sent_at": datetime.now() - timedelta(days=2)
        },
        {
            "contact_id": "needs-reply-contact-1",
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
    async def test_scan_user_inbox_no_contacts_to_monitor(
        self, mock_gmail_credentials
    ):
        """Test scan with no contacts returns empty report"""
        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value={"waiting": [], "needs_reply": []}
            )
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            assert result["user_id"] == "test-user-id"
            assert result["respondents"] == []
            assert result["need_follow_ups"] == []
            assert result["dead_leads"] == []

    @pytest.mark.asyncio
    async def test_scan_user_inbox_no_sent_messages(
        self, mock_gmail_credentials, mock_contacts_to_monitor
    ):
        """Test scan with no sent messages returns empty report"""
        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value=mock_contacts_to_monitor
            )
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=[]
            )
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            assert result["respondents"] == []
            assert result["need_follow_ups"] == []
            assert result["dead_leads"] == []

    @pytest.mark.asyncio
    async def test_scan_user_inbox_detects_response(
        self, mock_gmail_credentials, mock_contacts_to_monitor, mock_sent_messages
    ):
        """Test that inbox scan detects responses and updates contact status"""
        inbox_messages = [
            {"id": "inbox-msg-1", "threadId": "thread-123"}  # Response to waiting contact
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
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value=mock_contacts_to_monitor
            )
            mock_lifecycle.get_contacts_needing_followup = AsyncMock(
                return_value=[]
            )
            mock_lifecycle.get_contacts_for_dead_lead = AsyncMock(
                return_value=[]
            )
            mock_lifecycle.mark_responded = AsyncMock(return_value="needs_reply")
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
            assert len(result["respondents"]) == 1
            assert result["respondents"][0]["contact_id"] == "waiting-contact-1"
            assert result["respondents"][0]["new_status"] == "needs_reply"

            # Verify contact status was updated
            mock_lifecycle.mark_responded.assert_called_once_with(
                "test-user-id", "waiting-contact-1"
            )

            # Verify message was recorded
            mock_messages_dao.create_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_scan_user_inbox_skips_own_messages(
        self, mock_gmail_credentials, mock_contacts_to_monitor, mock_sent_messages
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
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value=mock_contacts_to_monitor
            )
            mock_lifecycle.get_contacts_needing_followup = AsyncMock(
                return_value=[]
            )
            mock_lifecycle.get_contacts_for_dead_lead = AsyncMock(
                return_value=[]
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
            assert len(result["respondents"]) == 0

    @pytest.mark.asyncio
    async def test_scan_user_inbox_skips_already_recorded_responses(
        self, mock_gmail_credentials, mock_contacts_to_monitor, mock_sent_messages
    ):
        """Test that scan skips responses we already recorded"""
        inbox_messages = [
            {"id": "inbox-msg-1", "threadId": "thread-123"}
        ]

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value=mock_contacts_to_monitor
            )
            mock_lifecycle.get_contacts_needing_followup = AsyncMock(
                return_value=[]
            )
            mock_lifecycle.get_contacts_for_dead_lead = AsyncMock(
                return_value=[]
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
            assert len(result["respondents"]) == 0

    @pytest.mark.asyncio
    async def test_scan_user_inbox_includes_need_follow_ups(
        self, mock_gmail_credentials, mock_contacts_to_monitor, mock_sent_messages
    ):
        """Test that scan includes contacts needing follow-up"""
        need_followup_contacts = [
            {
                "contact_id": "waiting-contact-1",
                "status": "waiting_for_response",
                "first_name": "John",
                "last_name": "Doe",
                "company_name": "Acme Corp",
                "days_since_activity": 4,
                "followup_count": 1,
                "last_activity_date": datetime.now() - timedelta(days=4)
            }
        ]

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value=mock_contacts_to_monitor
            )
            mock_lifecycle.get_contacts_needing_followup = AsyncMock(
                return_value=need_followup_contacts
            )
            mock_lifecycle.get_contacts_for_dead_lead = AsyncMock(
                return_value=[]
            )
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=mock_sent_messages
            )
            mock_gmail.list_messages = AsyncMock(return_value=[])
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            assert len(result["need_follow_ups"]) == 1
            assert result["need_follow_ups"][0]["contact_id"] == "waiting-contact-1"
            assert result["need_follow_ups"][0]["days_since_activity"] == 4
            assert result["need_follow_ups"][0]["followup_count"] == 1

    @pytest.mark.asyncio
    async def test_scan_user_inbox_processes_dead_leads(
        self, mock_gmail_credentials, mock_contacts_to_monitor, mock_sent_messages
    ):
        """Test that scan marks dead leads"""
        dead_lead_contacts = [
            {
                "contact_id": "waiting-contact-1",
                "status": "waiting_for_response",
                "first_name": "John",
                "last_name": "Doe",
                "company_name": "Acme Corp",
                "followup_count": 3,
                "last_activity_date": datetime.now() - timedelta(days=10)
            }
        ]

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value=mock_contacts_to_monitor
            )
            mock_lifecycle.get_contacts_needing_followup = AsyncMock(
                return_value=[]
            )
            mock_lifecycle.get_contacts_for_dead_lead = AsyncMock(
                return_value=dead_lead_contacts
            )
            mock_lifecycle.mark_dead_lead = AsyncMock(return_value=None)
            mock_messages_dao.get_sent_messages_with_thread_ids = AsyncMock(
                return_value=mock_sent_messages
            )
            mock_gmail.list_messages = AsyncMock(return_value=[])
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            assert len(result["dead_leads"]) == 1
            assert result["dead_leads"][0]["contact_id"] == "waiting-contact-1"
            assert result["dead_leads"][0]["followup_count"] == 3

            # Verify mark_dead_lead was called
            mock_lifecycle.mark_dead_lead.assert_called_once_with(
                "test-user-id", "waiting-contact-1"
            )

    @pytest.mark.asyncio
    async def test_scan_user_inbox_excludes_respondents_from_follow_ups(
        self, mock_gmail_credentials, mock_contacts_to_monitor, mock_sent_messages
    ):
        """Test that contacts who responded are excluded from need_follow_ups"""
        inbox_messages = [
            {"id": "inbox-msg-1", "threadId": "thread-123"}
        ]
        full_message = {
            "id": "inbox-msg-1",
            "threadId": "thread-123",
            "payload": {
                "headers": [
                    {"name": "From", "value": "john@example.com"},
                    {"name": "Subject", "value": "Re: Hello"}
                ]
            }
        }
        # Contact that responded but is also in need_follow_ups list
        need_followup_contacts = [
            {
                "contact_id": "waiting-contact-1",  # Same as respondent
                "status": "waiting_for_response",
                "first_name": "John",
                "last_name": "Doe",
                "company_name": "Acme Corp",
                "days_since_activity": 4,
                "followup_count": 1,
                "last_activity_date": datetime.now() - timedelta(days=4)
            }
        ]

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_MESSAGES_DAO) as mock_messages_dao, \
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=mock_gmail_credentials
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value=mock_contacts_to_monitor
            )
            mock_lifecycle.get_contacts_needing_followup = AsyncMock(
                return_value=need_followup_contacts
            )
            mock_lifecycle.get_contacts_for_dead_lead = AsyncMock(
                return_value=[]
            )
            mock_lifecycle.mark_responded = AsyncMock(return_value="needs_reply")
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
                return_value="Thanks!"
            )
            mock_decrypt.return_value = "decrypted_token"

            result = await inbox_monitoring.scan_user_inbox("test-user-id")

            # Contact should be in respondents, NOT in need_follow_ups
            assert len(result["respondents"]) == 1
            assert len(result["need_follow_ups"]) == 0

    @pytest.mark.asyncio
    async def test_scan_user_inbox_refreshes_expired_token(self, mock_contacts_to_monitor):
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
             patch(PATCH_CONTACT_LIFECYCLE) as mock_lifecycle, \
             patch(PATCH_GMAIL_CLIENT) as mock_gmail, \
             patch(PATCH_DECRYPT_TOKEN) as mock_decrypt, \
             patch(PATCH_ENCRYPT_TOKEN) as mock_encrypt:

            mock_users_dao.get_gmail_credentials = AsyncMock(
                return_value=expired_credentials
            )
            mock_users_dao.update_gmail_access_token = AsyncMock(
                return_value=None
            )
            mock_lifecycle.get_contacts_to_monitor = AsyncMock(
                return_value={"waiting": [], "needs_reply": []}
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


class TestRunDailyInboxScan:
    """Tests for run_daily_inbox_scan method"""

    @pytest.mark.asyncio
    async def test_run_daily_inbox_scan_no_users(self):
        """Test daily scan with no users with Gmail connected"""
        with patch(PATCH_USERS_DAO) as mock_users_dao:
            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=[])

            result = await inbox_monitoring.run_daily_inbox_scan()

            assert result["users_processed"] == 0
            assert result["users_failed"] == 0
            assert result["total_respondents"] == 0

    @pytest.mark.asyncio
    async def test_run_daily_inbox_scan_multiple_users(self, mock_gmail_credentials):
        """Test daily scan processes multiple users"""
        users = [
            {"id": "user-1"},
            {"id": "user-2"}
        ]
        user_report = {
            "user_id": "test",
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": [],
            "need_follow_ups": [],
            "dead_leads": []
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch.object(inbox_monitoring, 'scan_user_inbox') as mock_scan:

            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=users)
            mock_scan.return_value = user_report

            result = await inbox_monitoring.run_daily_inbox_scan()

            assert result["users_processed"] == 2
            assert mock_scan.call_count == 2

    @pytest.mark.asyncio
    async def test_run_daily_inbox_scan_creates_notification_with_activity(
        self, mock_gmail_credentials
    ):
        """Test that notification is created when there's activity"""
        users = [{"id": "user-1"}]
        user_report = {
            "user_id": "user-1",
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": [{"contact_id": "contact-1"}],
            "need_follow_ups": [],
            "dead_leads": []
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_NOTIFICATIONS_DAO) as mock_notifications, \
             patch.object(inbox_monitoring, 'scan_user_inbox') as mock_scan:

            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=users)
            mock_scan.return_value = user_report
            mock_notifications.create = AsyncMock(return_value=None)

            result = await inbox_monitoring.run_daily_inbox_scan()

            # Verify notification was created
            mock_notifications.create.assert_called_once()
            call_kwargs = mock_notifications.create.call_args[1]
            assert call_kwargs["user_id"] == "user-1"
            assert call_kwargs["notification_type"] == "daily_outreach_report"
            assert "1 response(s)" in call_kwargs["message"]
            assert result["users_with_activity"] == 1

    @pytest.mark.asyncio
    async def test_run_daily_inbox_scan_no_notification_without_activity(
        self, mock_gmail_credentials
    ):
        """Test that no notification is created when there's no activity"""
        users = [{"id": "user-1"}]
        user_report = {
            "user_id": "user-1",
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": [],
            "need_follow_ups": [],
            "dead_leads": []
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_NOTIFICATIONS_DAO) as mock_notifications, \
             patch.object(inbox_monitoring, 'scan_user_inbox') as mock_scan:

            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=users)
            mock_scan.return_value = user_report
            mock_notifications.create = AsyncMock(return_value=None)

            result = await inbox_monitoring.run_daily_inbox_scan()

            # Verify no notification was created
            mock_notifications.create.assert_not_called()
            assert result["users_with_activity"] == 0

    @pytest.mark.asyncio
    async def test_run_daily_inbox_scan_continues_on_user_failure(self, mock_gmail_credentials):
        """Test that scan continues even if one user fails"""
        users = [
            {"id": "user-1"},
            {"id": "user-2"},
            {"id": "user-3"}
        ]
        user_report = {
            "user_id": "test",
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": [],
            "need_follow_ups": [],
            "dead_leads": []
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch.object(inbox_monitoring, 'scan_user_inbox') as mock_scan:

            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=users)
            # First user fails, others succeed
            mock_scan.side_effect = [
                Exception("Gmail API error"),
                user_report,
                user_report
            ]

            result = await inbox_monitoring.run_daily_inbox_scan()

            # Should have processed 2 users successfully
            assert result["users_processed"] == 2
            assert result["users_failed"] == 1
            assert mock_scan.call_count == 3

    @pytest.mark.asyncio
    async def test_run_daily_inbox_scan_aggregates_totals(self, mock_gmail_credentials):
        """Test that daily scan aggregates totals across users"""
        users = [
            {"id": "user-1"},
            {"id": "user-2"}
        ]
        report_1 = {
            "user_id": "user-1",
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": [{"contact_id": "c1"}, {"contact_id": "c2"}],
            "need_follow_ups": [{"contact_id": "c3"}],
            "dead_leads": []
        }
        report_2 = {
            "user_id": "user-2",
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": [{"contact_id": "c4"}],
            "need_follow_ups": [],
            "dead_leads": [{"contact_id": "c5"}, {"contact_id": "c6"}]
        }

        with patch(PATCH_USERS_DAO) as mock_users_dao, \
             patch(PATCH_NOTIFICATIONS_DAO) as mock_notifications, \
             patch.object(inbox_monitoring, 'scan_user_inbox') as mock_scan:

            mock_users_dao.get_users_with_gmail_connected = AsyncMock(return_value=users)
            mock_scan.side_effect = [report_1, report_2]
            mock_notifications.create = AsyncMock(return_value=None)

            result = await inbox_monitoring.run_daily_inbox_scan()

            assert result["total_respondents"] == 3
            assert result["total_need_followups"] == 1
            assert result["total_dead_leads"] == 2
            assert result["users_with_activity"] == 2


class TestEmptyReport:
    """Tests for _empty_report helper method"""

    def test_empty_report_structure(self):
        """Test that empty report has correct structure"""
        result = inbox_monitoring._empty_report("test-user-id")

        assert result["user_id"] == "test-user-id"
        assert "scan_date" in result
        assert result["respondents"] == []
        assert result["need_follow_ups"] == []
        assert result["dead_leads"] == []
