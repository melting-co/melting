"""Module tests for OutreachManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.outreach.outreach_manager import OutreachManager
from melting.core.dao.models import Message, Template
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


def create_mock_user(user_id: str = "user-123") -> MagicMock:
    """Create a mock User object for testing"""
    user = MagicMock()
    user.id = user_id
    user.model_dump = MagicMock(return_value={"id": user_id, "name": "Test User"})
    return user


def create_mock_contact(
    contact_id: str = "contact-123",
    email: str = "contact@company.com",
    first_name: str = "John",
    last_name: str = "Doe",
    title: str = "Recruiter",
    company_id: str = "company-123",
) -> dict:
    """Create a mock contact dict for testing"""
    return {
        "id": contact_id,
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "title": title,
        "company_id": company_id,
    }


def create_mock_message(
    message_id: str = "message-123",
    user_id: str = "user-123",
    status: str = "draft",
    direction: str = "sent",
) -> Message:
    """Create a mock Message model object for testing"""
    now = datetime.now()
    return Message(
        id=message_id,
        user_id=user_id,
        status=status,
        direction=direction,
        subject="Test Subject",
        body_text="Test body",
        from_email="user@test.com",
        to_email="contact@company.com",
        contact_id="contact-123",
        company_id="company-123",
        created_at=now,
        updated_at=now,
    )


def create_mock_template(
    template_id: str = "template-123",
    name: str = "Test Template",
    category: str = "outreach",
) -> Template:
    """Create a mock Template model object for testing"""
    now = datetime.now()
    return Template(
        id=template_id,
        name=name,
        subject_template="Hello {{contact.first_name}}",
        body_template="Hi there",
        category=category,
        is_system=True,
        is_favorite=False,
        user_id=None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )


class TestOutreachManagerFindMessages:
    """Test find_messages functionality"""

    @pytest.mark.asyncio
    async def test_find_messages_success(self):
        """Test finding messages for a company"""
        manager = OutreachManager()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.list_messages_for_company = AsyncMock(return_value=[
                create_mock_message(status="draft"),
                create_mock_message(message_id="msg-2", status="sent"),
            ])

            result = await manager.find_messages("user-123", "company-123")

            assert result["count"] == 2
            assert result["drafts_count"] == 1
            assert result["sent_count"] == 1

    @pytest.mark.asyncio
    async def test_find_messages_empty(self):
        """Test finding messages when none exist"""
        manager = OutreachManager()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.list_messages_for_company = AsyncMock(return_value=[])

            result = await manager.find_messages("user-123", "company-123")

            assert result["count"] == 0
            assert result["drafts_count"] == 0
            assert result["sent_count"] == 0


class TestOutreachManagerGetMessage:
    """Test get_message functionality"""

    @pytest.mark.asyncio
    async def test_get_message_success(self):
        """Test getting a specific message"""
        manager = OutreachManager()
        mock_message = create_mock_message()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            result = await manager.get_message("user-123", "message-123")

            assert result.id == "message-123"

    @pytest.mark.asyncio
    async def test_get_message_not_found(self):
        """Test getting non-existent message raises ResourceNotFoundException"""
        manager = OutreachManager()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Message not found"):
                await manager.get_message("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_get_message_wrong_user(self):
        """Test getting message belonging to different user"""
        manager = OutreachManager()
        mock_message = create_mock_message(user_id="other-user")

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            with pytest.raises(ResourceNotFoundException, match="Message not found"):
                await manager.get_message("user-123", "message-123")

    @pytest.mark.asyncio
    async def test_get_message_empty_id(self):
        """Test getting with empty message ID raises ValidationException"""
        manager = OutreachManager()

        with pytest.raises(ValidationException, match="Message ID is required"):
            await manager.get_message("user-123", "")


class TestOutreachManagerSendMessage:
    """Test send_message functionality"""

    @pytest.mark.asyncio
    async def test_send_message_success(self):
        """Test sending a message"""
        manager = OutreachManager()
        mock_contact = create_mock_contact()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.outreach.email_service.email_service") as mock_email:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_email.send_email = AsyncMock(return_value={"id": "message-123", "status": "sent"})

            result = await manager.send_message(
                user_id="user-123",
                contact_id="contact-123",
                subject="Hello",
                body="Test message",
            )

            assert result["status"] == "sent"
            mock_email.send_email.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_message_contact_not_found(self):
        """Test sending to non-existent contact raises ResourceNotFoundException"""
        manager = OutreachManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact not found"):
                await manager.send_message(
                    user_id="user-123",
                    contact_id="nonexistent",
                    subject="Hello",
                    body="Test",
                )

    @pytest.mark.asyncio
    async def test_send_message_no_email(self):
        """Test sending to contact without email raises ValidationException"""
        manager = OutreachManager()
        mock_contact = create_mock_contact(email=None)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_contact)

            with pytest.raises(ValidationException, match="does not have an email"):
                await manager.send_message(
                    user_id="user-123",
                    contact_id="contact-123",
                    subject="Hello",
                    body="Test",
                )


class TestOutreachManagerSendDraft:
    """Test send_draft functionality"""

    @pytest.mark.asyncio
    async def test_send_draft_success(self):
        """Test sending a draft message"""
        manager = OutreachManager()
        mock_draft = create_mock_message(status="draft")

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.core.outreach.email_service.email_service") as mock_email:
            mock_messages_dao.get_by_id = AsyncMock(return_value=mock_draft)
            mock_email.send_email = AsyncMock(return_value={"id": "message-123", "status": "sent"})

            result = await manager.send_draft("user-123", "message-123")

            assert result["status"] == "sent"

    @pytest.mark.asyncio
    async def test_send_draft_not_a_draft(self):
        """Test sending already-sent message raises ValidationException"""
        manager = OutreachManager()
        mock_message = create_mock_message(status="sent")

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            with pytest.raises(ValidationException, match="not a draft"):
                await manager.send_draft("user-123", "message-123")


class TestOutreachManagerFindBestContacts:
    """Test find_best_contacts functionality"""

    @pytest.mark.asyncio
    async def test_find_best_contacts_success(self):
        """Test finding best contacts at a company"""
        manager = OutreachManager()
        mock_user = create_mock_user()
        mock_contacts = [
            create_mock_contact("contact-1", title="Recruiter"),
            create_mock_contact("contact-2", title="Engineer"),
        ]

        with patch("melting.core.dao.users_dao.users_dao") as mock_users_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.matching.matching_manager.matching_manager") as mock_matching:

            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_contacts_dao.get_by_company = AsyncMock(return_value=mock_contacts)
            mock_contacts_dao.get_user_contacts = AsyncMock(return_value=[])
            mock_matching.score_contacts = MagicMock(return_value=[
                {**c, "match_score": 0.0, "match_breakdown": {}} for c in mock_contacts
            ])

            result = await manager.find_best_contacts("user-123", "company-123", limit=5)

            assert len(result) == 2

    @pytest.mark.asyncio
    async def test_find_best_contacts_user_not_found(self):
        """Test finding contacts for non-existent user raises ResourceNotFoundException"""
        manager = OutreachManager()

        with patch("melting.core.dao.users_dao.users_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="User not found"):
                await manager.find_best_contacts("nonexistent", "company-123")

    @pytest.mark.asyncio
    async def test_find_best_contacts_no_contacts(self):
        """Test finding contacts when none exist returns empty list"""
        manager = OutreachManager()
        mock_user = create_mock_user()

        with patch("melting.core.dao.users_dao.users_dao") as mock_users_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao:

            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_contacts_dao.get_by_company = AsyncMock(return_value=[])

            result = await manager.find_best_contacts("user-123", "company-123")

            assert result == []


class TestOutreachManagerInboxMonitoring:
    """Test inbox monitoring functionality"""

    @pytest.mark.asyncio
    async def test_record_outreach_success(self):
        """Test recording outreach sent"""
        manager = OutreachManager()

        with patch("melting.core.pipeline_manager.pipeline_manager") as mock_pipeline:
            mock_pipeline.update_contact_tracking = AsyncMock(return_value={
                "status": "waiting_for_response",
            })

            result = await manager.record_outreach("user-123", "contact-123")

            assert result["status"] == "waiting_for_response"

    @pytest.mark.asyncio
    async def test_get_contacts_to_monitor(self):
        """Test getting contacts to monitor for responses"""
        manager = OutreachManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_tracked_contacts_by_statuses = AsyncMock(side_effect=[
                [{"contact_id": "c1", "status": "waiting_for_response"}],
                [{"contact_id": "c2", "status": "needs_reply"}],
            ])

            result = await manager.get_contacts_to_monitor("user-123")

            assert len(result["waiting"]) == 1
            assert len(result["needs_reply"]) == 1

    @pytest.mark.asyncio
    async def test_get_contacts_to_monitor_empty_user_id(self):
        """Test getting contacts to monitor with empty user ID"""
        manager = OutreachManager()

        with pytest.raises(ValidationException, match="User ID is required"):
            await manager.get_contacts_to_monitor("")

    @pytest.mark.asyncio
    async def test_mark_responded_success(self):
        """Test marking contact as responded"""
        manager = OutreachManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_tracking_status = AsyncMock()
            mock_dao.update_last_activity_date = AsyncMock()
            mock_dao.reset_followup_count = AsyncMock()

            result = await manager.mark_responded("user-123", "contact-123")

            assert result == "needs_reply"
            mock_dao.reset_followup_count.assert_called_once()

    @pytest.mark.asyncio
    async def test_mark_dead_lead_success(self):
        """Test marking contact as dead lead"""
        manager = OutreachManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_tracking_status = AsyncMock(return_value={
                "status": "dead_lead"
            })

            result = await manager.mark_dead_lead("user-123", "contact-123")

            assert result["status"] == "dead_lead"

    @pytest.mark.asyncio
    async def test_mark_dead_lead_not_found(self):
        """Test marking non-tracked contact as dead lead"""
        manager = OutreachManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.update_tracking_status = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Contact tracking not found"):
                await manager.mark_dead_lead("user-123", "nonexistent")


class TestOutreachManagerGetConversation:
    """Test get_conversation functionality"""

    @pytest.mark.asyncio
    async def test_get_conversation_success(self):
        """Test getting conversation with a contact"""
        manager = OutreachManager()
        mock_messages = [
            create_mock_message(message_id="msg-1", direction="sent"),
            create_mock_message(message_id="msg-2", direction="received"),
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_conversation_with_contact = AsyncMock(return_value=mock_messages)

            result = await manager.get_conversation("user-123", "contact-123")

            assert len(result) == 2
            mock_dao.get_conversation_with_contact.assert_called_once_with(
                user_id="user-123", contact_id="contact-123"
            )

    @pytest.mark.asyncio
    async def test_get_conversation_empty_contact_id(self):
        """Test getting conversation with empty contact ID raises ValidationException"""
        manager = OutreachManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.get_conversation("user-123", "")

    @pytest.mark.asyncio
    async def test_get_conversation_whitespace_contact_id(self):
        """Test getting conversation with whitespace contact ID raises ValidationException"""
        manager = OutreachManager()

        with pytest.raises(ValidationException, match="Contact ID is required"):
            await manager.get_conversation("user-123", "   ")


class TestOutreachManagerSendFromTemplate:
    """Test send_from_template functionality"""

    @pytest.mark.asyncio
    async def test_send_from_template_success(self):
        """Test sending email from template"""
        manager = OutreachManager()

        with patch("melting.core.outreach.email_service.email_service") as mock_email:
            mock_email.send_from_template = AsyncMock(return_value={
                "id": "message-123",
                "status": "sent",
            })

            result = await manager.send_from_template(
                user_id="user-123",
                contact_id="contact-123",
                template_id="template-123",
                company_id="company-123",
            )

            assert result["status"] == "sent"
            mock_email.send_from_template.assert_called_once_with(
                user_id="user-123",
                contact_id="contact-123",
                template_id="template-123",
                company_id="company-123",
            )


class TestOutreachManagerDraftCRUD:
    """Test draft create/update/delete functionality"""

    @pytest.mark.asyncio
    async def test_create_draft_success(self):
        """Test creating a draft message"""
        manager = OutreachManager()

        with patch("melting.core.outreach.email_service.email_service") as mock_email:
            mock_email.create_or_update_draft = AsyncMock(return_value={
                "draft": {"id": "draft-123", "status": "draft"},
                "action": "created",
            })

            result = await manager.create_draft(
                user_id="user-123",
                company_id="company-123",
                contact_id="contact-123",
                subject="Hello",
                body="Test body",
                message_type="cold_outreach",
            )

            assert result["action"] == "created"
            assert result["draft"]["status"] == "draft"

    @pytest.mark.asyncio
    async def test_update_draft_success(self):
        """Test updating a draft message"""
        manager = OutreachManager()

        with patch("melting.core.outreach.email_service.email_service") as mock_email:
            mock_email.update_draft = AsyncMock(return_value={
                "id": "draft-123",
                "subject": "Updated Subject",
                "status": "draft",
            })

            result = await manager.update_draft(
                user_id="user-123",
                message_id="draft-123",
                data={"subject": "Updated Subject"},
            )

            assert result["subject"] == "Updated Subject"
            mock_email.update_draft.assert_called_once_with(
                user_id="user-123",
                message_id="draft-123",
                data={"subject": "Updated Subject"},
            )

    @pytest.mark.asyncio
    async def test_delete_draft_success(self):
        """Test deleting a draft message"""
        manager = OutreachManager()

        with patch("melting.core.outreach.email_service.email_service") as mock_email:
            mock_email.delete_draft = AsyncMock(return_value=True)

            result = await manager.delete_draft("user-123", "draft-123")

            assert result is True
            mock_email.delete_draft.assert_called_once_with(
                user_id="user-123", message_id="draft-123"
            )


class TestOutreachManagerGetOutreachStrategy:
    """Test get_outreach_strategy functionality"""

    @pytest.mark.asyncio
    async def test_get_outreach_strategy_success(self):
        """Test generating outreach strategy for a company"""
        manager = OutreachManager()
        mock_company = MagicMock()
        mock_company.model_dump = MagicMock(return_value={
            "id": "company-123",
            "name": "Acme Corp",
        })

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.core.dao.templates_dao.templates_dao") as mock_templates_dao, \
             patch("melting.core.dao.users_dao.users_dao") as mock_users_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.matching.matching_manager.matching_manager") as mock_matching:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_companies_dao.get_company_tracking = AsyncMock(return_value={
                "status": "researching",
            })
            mock_messages_dao.list_messages_for_company = AsyncMock(return_value=[
                create_mock_message(status="sent"),
            ])
            mock_templates_dao.get_system_templates = AsyncMock(return_value=[
                create_mock_template(template_id="t1", category="cold_outreach", name="Intro"),
                create_mock_template(template_id="t2", category="followup", name="Follow-up"),
            ])
            # For find_best_contacts
            mock_user = create_mock_user()
            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_contacts_dao.get_by_company = AsyncMock(return_value=[
                create_mock_contact("c1", title="Recruiter"),
            ])
            mock_contacts_dao.get_user_contacts = AsyncMock(return_value=[])
            mock_matching.score_contacts = MagicMock(return_value=[
                {**create_mock_contact("c1"), "match_score": 0.8, "match_breakdown": {}},
            ])

            result = await manager.get_outreach_strategy("user-123", "company-123")

            assert result["company"]["name"] == "Acme Corp"
            assert result["tracking"]["status"] == "researching"
            assert result["stats"]["sent_count"] == 1
            assert result["stats"]["drafts_count"] == 0
            assert len(result["best_contacts"]) == 1

    @pytest.mark.asyncio
    async def test_get_outreach_strategy_company_not_found(self):
        """Test strategy for non-existent company raises ResourceNotFoundException"""
        manager = OutreachManager()

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException, match="Company not found"):
                await manager.get_outreach_strategy("user-123", "nonexistent")

    @pytest.mark.asyncio
    async def test_get_outreach_strategy_recommends_cold_templates_when_no_outreach(self):
        """Test that cold templates are recommended when no messages sent yet"""
        manager = OutreachManager()
        mock_company = MagicMock()
        mock_company.model_dump = MagicMock(return_value={"id": "company-123", "name": "Acme"})

        with patch("melting.core.dao.companies_dao.companies_dao") as mock_companies_dao, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_messages_dao, \
             patch("melting.core.dao.templates_dao.templates_dao") as mock_templates_dao, \
             patch("melting.core.dao.users_dao.users_dao") as mock_users_dao, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts_dao, \
             patch("melting.core.matching.matching_manager.matching_manager") as mock_matching:

            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_companies_dao.get_company_tracking = AsyncMock(return_value=None)
            mock_messages_dao.list_messages_for_company = AsyncMock(return_value=[])  # No messages
            mock_templates_dao.get_system_templates = AsyncMock(return_value=[
                create_mock_template(template_id="t1", category="cold_outreach", name="Cold Intro"),
                create_mock_template(template_id="t2", category="followup", name="Follow-up"),
            ])
            mock_user = create_mock_user()
            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)
            mock_contacts_dao.get_by_company = AsyncMock(return_value=[])
            mock_contacts_dao.get_user_contacts = AsyncMock(return_value=[])

            result = await manager.get_outreach_strategy("user-123", "company-123")

            # Should recommend cold templates since no messages sent
            assert len(result["recommended_templates"]) == 1
            assert result["recommended_templates"][0].category == "cold_outreach"


class TestOutreachManagerContactsNeedingFollowup:
    """Test get_contacts_needing_followup_by_days functionality"""

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_success(self):
        """Test getting contacts that need follow-up"""
        manager = OutreachManager()
        # Contact with last activity 5 business days ago (needs followup)
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 1,
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5  # 5 business days since last activity

            result = await manager.get_contacts_needing_followup_by_days("user-123")

            assert len(result) == 1
            assert result[0]["id"] == "contact-1"
            assert result[0]["days_since_activity"] == 5

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_excludes_max_attempts(self):
        """Test that contacts with max followup attempts are excluded"""
        manager = OutreachManager()
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 3,  # Max attempts reached
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5

            result = await manager.get_contacts_needing_followup_by_days("user-123")

            assert len(result) == 0  # Excluded due to max attempts

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_excludes_recent(self):
        """Test that contacts with recent activity are excluded"""
        manager = OutreachManager()
        recent_activity = datetime.now()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": recent_activity,
                    "followup_count": 0,
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 1  # Only 1 business day

            result = await manager.get_contacts_needing_followup_by_days("user-123")

            assert len(result) == 0  # Excluded due to recent activity

    @pytest.mark.asyncio
    async def test_get_contacts_needing_followup_empty_user_id(self):
        """Test with empty user ID raises ValidationException"""
        manager = OutreachManager()

        with pytest.raises(ValidationException, match="User ID is required"):
            await manager.get_contacts_needing_followup_by_days("")


class TestOutreachManagerContactsForDeadLead:
    """Test get_contacts_for_dead_lead functionality"""

    @pytest.mark.asyncio
    async def test_get_contacts_for_dead_lead_success(self):
        """Test getting contacts that should be marked as dead leads"""
        manager = OutreachManager()
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 3,  # Max attempts reached
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5  # Threshold met

            result = await manager.get_contacts_for_dead_lead("user-123")

            assert len(result) == 1
            assert result[0]["id"] == "contact-1"
            assert result[0]["days_since_activity"] == 5

    @pytest.mark.asyncio
    async def test_get_contacts_for_dead_lead_excludes_under_max_attempts(self):
        """Test contacts under max followup attempts are excluded"""
        manager = OutreachManager()
        old_activity = datetime(2024, 1, 1, 12, 0, 0)

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao, \
             patch("melting.core.utils.datetime_utils.calculate_business_days_since") as mock_days:

            mock_dao.get_contacts_with_tracking_info = AsyncMock(return_value=[
                {
                    "id": "contact-1",
                    "last_activity_date": old_activity,
                    "followup_count": 2,  # Under max
                    "status": "waiting_for_response",
                },
            ])
            mock_days.return_value = 5

            result = await manager.get_contacts_for_dead_lead("user-123")

            assert len(result) == 0

    @pytest.mark.asyncio
    async def test_get_contacts_for_dead_lead_empty_user_id(self):
        """Test with empty user ID raises ValidationException"""
        manager = OutreachManager()

        with pytest.raises(ValidationException, match="User ID is required"):
            await manager.get_contacts_for_dead_lead("")


class TestOutreachManagerGetOutreachReports:
    """Test get_outreach_reports functionality"""

    @pytest.mark.asyncio
    async def test_get_outreach_reports_success(self):
        """Test getting recent outreach reports"""
        manager = OutreachManager()

        with patch("melting.core.dao.notifications_dao.notifications_dao") as mock_dao:
            mock_dao.get_recent_by_type = AsyncMock(return_value=[
                {"id": "report-1", "type": "daily_outreach_report", "data": {}},
                {"id": "report-2", "type": "daily_outreach_report", "data": {}},
            ])

            result = await manager.get_outreach_reports("user-123", days=7)

            assert len(result) == 2
            mock_dao.get_recent_by_type.assert_called_once_with(
                user_id="user-123",
                notification_type="daily_outreach_report",
                days=7,
            )
