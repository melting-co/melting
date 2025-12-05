"""Module tests for MessageManager"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta

from melting.core.message_manager import MessageManager
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class TestMessageManagerTemplates:
    """Tests for template-related methods"""

    @pytest.mark.asyncio
    async def test_get_templates(self):
        """Test getting all templates"""
        manager = MessageManager()

        mock_templates = [
            {"id": "cold_outreach", "name": "Cold Outreach", "category": "outreach"},
            {"id": "follow_up_1", "name": "First Follow-up", "category": "followup"}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_all_templates = AsyncMock(return_value=mock_templates)

            result = await manager.get_templates()

            assert result == mock_templates
            mock_dao.get_all_templates.assert_called_once_with(None)

    @pytest.mark.asyncio
    async def test_get_templates_with_category(self):
        """Test getting templates filtered by category"""
        manager = MessageManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_all_templates = AsyncMock(return_value=[])

            await manager.get_templates(category="outreach")

            mock_dao.get_all_templates.assert_called_once_with("outreach")

    @pytest.mark.asyncio
    async def test_get_template(self):
        """Test getting a specific template"""
        manager = MessageManager()

        mock_template = {
            "id": "cold_outreach",
            "name": "Cold Outreach",
            "subject_template": "Hello {{contact.first_name}}",
            "body_template": "Hi {{contact.first_name}}, I'm {{user.name}}."
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)

            result = await manager.get_template("cold_outreach")

            assert result == mock_template
            mock_dao.get_by_id.assert_called_once_with("cold_outreach")

    @pytest.mark.asyncio
    async def test_get_template_not_found(self):
        """Test getting non-existent template raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.get_template("nonexistent")

    @pytest.mark.asyncio
    async def test_get_template_empty_id(self):
        """Test getting template with empty ID raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException):
            await manager.get_template("")

    @pytest.mark.asyncio
    async def test_render_template(self):
        """Test template rendering with variable substitution"""
        manager = MessageManager()

        mock_template = {
            "id": "cold_outreach",
            "subject_template": "Hello from {{user.name}}",
            "body_template": "Hi {{contact.first_name}}, I'm reaching out about {{company.name}}."
        }

        mock_user = MagicMock()
        mock_user.username = "John Smith"

        mock_contact = {
            "first_name": "Jane",
            "last_name": "Doe",
            "company_id": "company-123"
        }

        mock_company = MagicMock()
        mock_company.name = "Acme Corp"

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.users_dao.users_dao") as mock_users, \
             patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts, \
             patch("melting.core.dao.companies_dao.companies_dao") as mock_companies:

            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_users.get_by_id = AsyncMock(return_value=mock_user)
            mock_contacts.get_by_id = AsyncMock(return_value=mock_contact)
            mock_companies.get_by_id = AsyncMock(return_value=mock_company)

            result = await manager.render_template(
                template_id="cold_outreach",
                user_id="user-123",
                contact_id="contact-123"
            )

            assert result["subject"] == "Hello from John Smith"
            assert "Jane" in result["body"]
            assert "Acme Corp" in result["body"]
            assert result["template_id"] == "cold_outreach"

    @pytest.mark.asyncio
    async def test_render_template_not_found(self):
        """Test rendering non-existent template raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.render_template(
                    template_id="nonexistent",
                    user_id="user-123"
                )


class TestMessageManagerSending:
    """Tests for email sending methods"""

    @pytest.mark.asyncio
    async def test_send_email(self):
        """Test sending email via Gmail"""
        manager = MessageManager()

        mock_gmail_result = {
            "gmail_message_id": "msg_123",
            "gmail_thread_id": "thread_123",
            "labels": ["SENT"]
        }

        mock_message = {
            "id": "message-uuid",
            "user_id": "user-123",
            "to_email": "recipient@example.com",
            "subject": "Test Subject"
        }

        with patch.object(manager, "_get_valid_access_token", new_callable=AsyncMock) as mock_token, \
             patch.object(manager, "get_gmail_email", new_callable=AsyncMock) as mock_email, \
             patch("melting.connectors.gmail_client.gmail_client") as mock_gmail, \
             patch("melting.core.dao.messages_dao.messages_dao") as mock_dao, \
             patch("melting.core.message_manager.gmail_usage_tracker") as mock_tracker:

            mock_token.return_value = "valid_access_token"
            mock_email.return_value = "sender@gmail.com"
            mock_gmail.send_email = AsyncMock(return_value=mock_gmail_result)
            mock_dao.create_message = AsyncMock(return_value=mock_message)
            mock_tracker.track_usage = AsyncMock()

            result = await manager.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="Test Subject",
                body="Test body"
            )

            assert result == mock_message
            mock_gmail.send_email.assert_called_once()
            mock_dao.create_message.assert_called_once()
            mock_tracker.track_usage.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_email_missing_to_email(self):
        """Test sending email without recipient raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Recipient email"):
            await manager.send_email(
                user_id="user-123",
                to_email="",
                subject="Test",
                body="Body"
            )

    @pytest.mark.asyncio
    async def test_send_email_missing_subject(self):
        """Test sending email without subject raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Subject"):
            await manager.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="",
                body="Body"
            )

    @pytest.mark.asyncio
    async def test_send_email_missing_body(self):
        """Test sending email without body raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="body"):
            await manager.send_email(
                user_id="user-123",
                to_email="recipient@example.com",
                subject="Test",
                body=""
            )

    @pytest.mark.asyncio
    async def test_send_template_email(self):
        """Test sending email using template"""
        manager = MessageManager()

        mock_contact = {
            "id": "contact-123",
            "email": "jane@example.com",
            "first_name": "Jane",
            "company_id": "company-123"
        }

        mock_rendered = {
            "subject": "Hello Jane",
            "body": "Hi Jane, this is a test.",
            "template_id": "cold_outreach"
        }

        mock_message = {"id": "message-uuid"}

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_contacts, \
             patch.object(manager, "render_template", new_callable=AsyncMock) as mock_render, \
             patch.object(manager, "send_email", new_callable=AsyncMock) as mock_send:

            mock_contacts.get_by_id = AsyncMock(return_value=mock_contact)
            mock_render.return_value = mock_rendered
            mock_send.return_value = mock_message

            result = await manager.send_template_email(
                user_id="user-123",
                contact_id="contact-123",
                template_id="cold_outreach"
            )

            assert result == mock_message
            mock_render.assert_called_once()
            mock_send.assert_called_once_with(
                user_id="user-123",
                to_email="jane@example.com",
                subject="Hello Jane",
                body="Hi Jane, this is a test.",
                contact_id="contact-123",
                company_id="company-123",
                template_id="cold_outreach"
            )

    @pytest.mark.asyncio
    async def test_send_template_email_contact_not_found(self):
        """Test sending template email to non-existent contact raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.send_template_email(
                    user_id="user-123",
                    contact_id="nonexistent",
                    template_id="cold_outreach"
                )

    @pytest.mark.asyncio
    async def test_send_template_email_contact_no_email(self):
        """Test sending template email to contact without email raises error"""
        manager = MessageManager()

        mock_contact = {
            "id": "contact-123",
            "email": None,
            "first_name": "Jane"
        }

        with patch("melting.core.dao.contacts_dao.contacts_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_contact)

            with pytest.raises(ValidationException, match="email address"):
                await manager.send_template_email(
                    user_id="user-123",
                    contact_id="contact-123",
                    template_id="cold_outreach"
                )


class TestMessageManagerRetrieval:
    """Tests for message retrieval methods"""

    @pytest.mark.asyncio
    async def test_get_message(self):
        """Test getting a message by ID"""
        manager = MessageManager()

        mock_message = {
            "id": "message-123",
            "user_id": "user-123",
            "subject": "Test"
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            result = await manager.get_message(
                user_id="user-123",
                message_id="message-123"
            )

            assert result == mock_message

    @pytest.mark.asyncio
    async def test_get_message_not_found(self):
        """Test getting non-existent message raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.get_message(
                    user_id="user-123",
                    message_id="nonexistent"
                )

    @pytest.mark.asyncio
    async def test_get_message_wrong_user(self):
        """Test getting message belonging to different user raises error"""
        manager = MessageManager()

        mock_message = {
            "id": "message-123",
            "user_id": "other-user",
            "subject": "Test"
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            with pytest.raises(ResourceNotFoundException):
                await manager.get_message(
                    user_id="user-123",
                    message_id="message-123"
                )

    @pytest.mark.asyncio
    async def test_get_messages(self):
        """Test getting messages with filters"""
        manager = MessageManager()

        mock_messages = [
            {"id": "msg-1", "subject": "Test 1"},
            {"id": "msg-2", "subject": "Test 2"}
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_user_messages = AsyncMock(return_value=mock_messages)

            result = await manager.get_messages(
                user_id="user-123",
                direction="sent",
                limit=10
            )

            assert result["messages"] == mock_messages
            assert result["count"] == 2
            assert result["limit"] == 10
            mock_dao.get_user_messages.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_conversation(self):
        """Test getting conversation with contact"""
        manager = MessageManager()

        mock_messages = [
            {"id": "msg-1", "direction": "sent"},
            {"id": "msg-2", "direction": "received"}
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_conversation_with_contact = AsyncMock(return_value=mock_messages)

            result = await manager.get_conversation(
                user_id="user-123",
                contact_id="contact-123"
            )

            assert result == mock_messages

    @pytest.mark.asyncio
    async def test_get_conversation_empty_contact_id(self):
        """Test getting conversation with empty contact ID raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException):
            await manager.get_conversation(
                user_id="user-123",
                contact_id=""
            )


class TestMessageManagerUserTemplates:
    """Tests for user template management methods"""

    @pytest.mark.asyncio
    async def test_list_all_templates(self):
        """Test listing all templates (user + system)"""
        manager = MessageManager()

        mock_user_templates = [
            {"id": "user-1", "name": "My Template", "is_system": False}
        ]
        mock_system_templates = [
            {"id": "cold_outreach", "name": "Cold Outreach", "is_system": True}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_user_templates = AsyncMock(return_value=mock_user_templates)
            mock_dao.get_system_templates = AsyncMock(return_value=mock_system_templates)

            result = await manager.list_all_templates(user_id="user-123")

            assert result["user_templates"] == mock_user_templates
            assert result["system_templates"] == mock_system_templates
            assert result["total_user"] == 1
            assert result["total_system"] == 1

    @pytest.mark.asyncio
    async def test_list_all_templates_favorites_only(self):
        """Test listing only favorited templates"""
        manager = MessageManager()

        mock_user_templates = [
            {"id": "user-1", "name": "Favorite", "is_favorite": True},
            {"id": "user-2", "name": "Not Favorite", "is_favorite": False}
        ]
        mock_system_templates = [
            {"id": "sys-1", "name": "Sys Fav", "is_favorite": True}
        ]

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_user_templates = AsyncMock(return_value=mock_user_templates)
            mock_dao.get_system_templates = AsyncMock(return_value=mock_system_templates)

            result = await manager.list_all_templates(
                user_id="user-123",
                favorites_only=True
            )

            # Should only have favorites
            assert len(result["user_templates"]) == 1
            assert result["user_templates"][0]["name"] == "Favorite"

    @pytest.mark.asyncio
    async def test_create_user_template(self):
        """Test creating a user template"""
        manager = MessageManager()

        mock_template = {
            "id": "new-template-id",
            "name": "My New Template",
            "subject_template": "Hello {{contact.first_name}}",
            "body_template": "Message body",
            "category": "outreach"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.check_name_exists = AsyncMock(return_value=False)
            mock_dao.create_template = AsyncMock(return_value=mock_template)

            result = await manager.create_user_template(
                user_id="user-123",
                name="My New Template",
                subject_template="Hello {{contact.first_name}}",
                body_template="Message body",
                category="outreach"
            )

            assert result == mock_template
            mock_dao.create_template.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_user_template_empty_name(self):
        """Test creating template with empty name raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="name is required"):
            await manager.create_user_template(
                user_id="user-123",
                name="",
                subject_template="Subject",
                body_template="Body"
            )

    @pytest.mark.asyncio
    async def test_create_user_template_invalid_category(self):
        """Test creating template with invalid category raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Invalid category"):
            await manager.create_user_template(
                user_id="user-123",
                name="Template",
                subject_template="Subject",
                body_template="Body",
                category="invalid_category"
            )

    @pytest.mark.asyncio
    async def test_create_user_template_invalid_placeholder(self):
        """Test creating template with invalid placeholder raises error"""
        manager = MessageManager()

        with pytest.raises(ValidationException, match="Invalid placeholders"):
            await manager.create_user_template(
                user_id="user-123",
                name="Template",
                subject_template="Hello {{invalid.placeholder}}",
                body_template="Body"
            )

    @pytest.mark.asyncio
    async def test_create_user_template_duplicate_name(self):
        """Test creating template with duplicate name raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.check_name_exists = AsyncMock(return_value=True)

            with pytest.raises(ValidationException, match="already exists"):
                await manager.create_user_template(
                    user_id="user-123",
                    name="Existing Template",
                    subject_template="Subject",
                    body_template="Body"
                )

    @pytest.mark.asyncio
    async def test_update_user_template(self):
        """Test updating a user template"""
        manager = MessageManager()

        mock_existing = {
            "id": "template-id",
            "user_id": "user-123",
            "is_system": False
        }
        mock_updated = {
            "id": "template-id",
            "name": "Updated Name",
            "subject_template": "Updated Subject"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_existing)
            mock_dao.update_template = AsyncMock(return_value=mock_updated)

            result = await manager.update_user_template(
                user_id="user-123",
                template_id="template-id",
                name="Updated Name"
            )

            assert result == mock_updated

    @pytest.mark.asyncio
    async def test_update_system_template_requires_admin(self):
        """Test that updating system template requires admin"""
        manager = MessageManager()

        mock_system_template = {
            "id": "system-id",
            "user_id": None,
            "is_system": True
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_system_template)

            with pytest.raises(ValidationException, match="Only admins"):
                await manager.update_user_template(
                    user_id="user-123",
                    template_id="system-id",
                    is_admin=False,
                    name="Hacked Name"
                )

    @pytest.mark.asyncio
    async def test_update_system_template_as_admin(self):
        """Test that admin can update system template"""
        manager = MessageManager()

        mock_system_template = {
            "id": "system-id",
            "user_id": None,
            "is_system": True
        }
        mock_updated = {
            "id": "system-id",
            "name": "Updated System Template"
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_system_template)
            mock_dao.update_template = AsyncMock(return_value=mock_updated)

            result = await manager.update_user_template(
                user_id="admin-123",
                template_id="system-id",
                is_admin=True,
                name="Updated System Template"
            )

            assert result == mock_updated
            # Should call with user_id=None for system template
            mock_dao.update_template.assert_called_once()
            call_args = mock_dao.update_template.call_args
            assert call_args.kwargs["user_id"] is None

    @pytest.mark.asyncio
    async def test_delete_or_hide_user_template(self):
        """Test deleting a user template"""
        manager = MessageManager()

        mock_template = {
            "id": "user-template",
            "user_id": "user-123",
            "is_system": False
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_template)
            mock_dao.delete_template = AsyncMock(return_value=True)

            result = await manager.delete_or_hide_template(
                user_id="user-123",
                template_id="user-template"
            )

            assert result["action"] == "deleted"
            assert result["template_id"] == "user-template"

    @pytest.mark.asyncio
    async def test_delete_or_hide_system_template(self):
        """Test hiding a system template"""
        manager = MessageManager()

        mock_template = {
            "id": "system-template",
            "user_id": None,
            "is_system": True
        }

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.user_template_preferences_dao.user_template_preferences_dao") as mock_prefs:
            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_prefs.set_hidden = AsyncMock(return_value={"is_hidden": True})

            result = await manager.delete_or_hide_template(
                user_id="user-123",
                template_id="system-template"
            )

            assert result["action"] == "hidden"
            mock_prefs.set_hidden.assert_called_once_with("user-123", "system-template", is_hidden=True)

    @pytest.mark.asyncio
    async def test_duplicate_template(self):
        """Test duplicating a template"""
        manager = MessageManager()

        mock_source = {"id": "source-id", "name": "Original"}
        mock_duplicate = {"id": "new-id", "name": "Original (Copy)"}

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_source)
            mock_dao.duplicate_template = AsyncMock(return_value=mock_duplicate)

            result = await manager.duplicate_template(
                user_id="user-123",
                template_id="source-id"
            )

            assert result == mock_duplicate

    @pytest.mark.asyncio
    async def test_duplicate_template_not_found(self):
        """Test duplicating non-existent template raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await manager.duplicate_template(
                    user_id="user-123",
                    template_id="nonexistent"
                )

    @pytest.mark.asyncio
    async def test_toggle_template_favorite(self):
        """Test toggling template favorite status"""
        manager = MessageManager()

        mock_template = {"id": "template-id"}
        mock_pref = {"is_favorite": True}

        with patch("melting.core.dao.templates_dao.templates_dao") as mock_templates, \
             patch("melting.core.dao.user_template_preferences_dao.user_template_preferences_dao") as mock_prefs:
            mock_templates.get_by_id = AsyncMock(return_value=mock_template)
            mock_prefs.toggle_favorite = AsyncMock(return_value=mock_pref)

            result = await manager.toggle_template_favorite(
                user_id="user-123",
                template_id="template-id"
            )

            assert result["is_favorite"] is True

    @pytest.mark.asyncio
    async def test_preview_template_content_with_sample_data(self):
        """Test previewing template with sample data"""
        manager = MessageManager()

        result = await manager.preview_template_content(
            user_id="user-123",
            subject_template="Hello {{contact.first_name}}",
            body_template="You work at {{company.name}}",
            use_sample_data=True
        )

        assert "Jane" in result["subject"]  # Sample contact.first_name
        assert "Acme" in result["body"]  # Sample company.name

    @pytest.mark.asyncio
    async def test_get_available_placeholders(self):
        """Test getting list of available placeholders"""
        manager = MessageManager()

        placeholders = manager.get_available_placeholders()

        assert len(placeholders) > 0
        # Check structure
        placeholder = placeholders[0]
        assert "key" in placeholder
        assert "description" in placeholder
        assert "sample_value" in placeholder
        assert "category" in placeholder
        # Check that key is in object.field format (without braces - frontend adds them)
        assert "." in placeholder["key"]
        assert not placeholder["key"].startswith("{{")

    @pytest.mark.asyncio
    async def test_get_template_categories(self):
        """Test getting list of allowed categories"""
        manager = MessageManager()

        categories = manager.get_template_categories()

        assert "outreach" in categories
        assert "followup" in categories
        assert "thank_you" in categories
        assert "general" in categories

    @pytest.mark.asyncio
    async def test_validate_template_placeholders_valid(self):
        """Test validating valid placeholders"""
        manager = MessageManager()

        result = manager.validate_template_placeholders(
            subject_template="Hello {{contact.first_name}}",
            body_template="From {{user.name}} at {{company.name}}"
        )

        assert result["valid"] is True
        assert result["invalid_placeholders"] == []

    @pytest.mark.asyncio
    async def test_validate_template_placeholders_invalid(self):
        """Test validating invalid placeholders"""
        manager = MessageManager()

        result = manager.validate_template_placeholders(
            subject_template="Hello {{invalid.field}}",
            body_template="Also {{wrong.placeholder}}"
        )

        assert result["valid"] is False
        assert "{{invalid.field}}" in result["invalid_placeholders"]
        assert "{{wrong.placeholder}}" in result["invalid_placeholders"]

    @pytest.mark.asyncio
    async def test_sanitize_placeholder_value(self):
        """Test that placeholder values are sanitized"""
        manager = MessageManager()

        # Test HTML escaping
        result = manager._sanitize_placeholder_value("<script>alert('xss')</script>")
        assert "<script>" not in result
        assert "&lt;script&gt;" in result

        # Test control character stripping (but keeps newlines/tabs)
        result = manager._sanitize_placeholder_value("Hello\nWorld\tHere\x00")
        assert "Hello\nWorld\tHere" == result


class TestMessageManagerTokenManagement:
    """Tests for token management methods"""

    @pytest.mark.asyncio
    async def test_get_valid_access_token_not_expired(self):
        """Test getting valid access token when not expired"""
        manager = MessageManager()

        mock_credentials = {
            "access_token_encrypted": b"encrypted_token",
            "refresh_token_encrypted": b"encrypted_refresh",
            "expires_at": datetime.now() + timedelta(hours=1),
            "gmail_email": "user@gmail.com"
        }

        with patch("melting.core.dao.users_dao.users_dao") as mock_users, \
             patch("melting.core.message_manager.decrypt_token") as mock_decrypt:

            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)
            mock_decrypt.return_value = "decrypted_access_token"

            result = await manager._get_valid_access_token("user-123")

            assert result == "decrypted_access_token"
            mock_decrypt.assert_called_once_with(b"encrypted_token")

    @pytest.mark.asyncio
    async def test_get_valid_access_token_expired_refreshes(self):
        """Test that expired token triggers refresh"""
        manager = MessageManager()

        mock_credentials = {
            "access_token_encrypted": b"encrypted_token",
            "refresh_token_encrypted": b"encrypted_refresh",
            "expires_at": datetime.now() - timedelta(minutes=1),  # Expired
            "gmail_email": "user@gmail.com"
        }

        mock_new_tokens = {
            "access_token": "new_access_token",
            "expires_at": datetime.now() + timedelta(hours=1)
        }

        with patch("melting.core.dao.users_dao.users_dao") as mock_users, \
             patch("melting.connectors.gmail_client.gmail_client") as mock_gmail, \
             patch("melting.core.message_manager.decrypt_token") as mock_decrypt, \
             patch("melting.core.message_manager.encrypt_token") as mock_encrypt:

            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)
            mock_users.update_gmail_access_token = AsyncMock()
            mock_gmail.refresh_access_token = AsyncMock(return_value=mock_new_tokens)
            mock_decrypt.return_value = "decrypted_refresh_token"
            mock_encrypt.return_value = b"new_encrypted_token"

            result = await manager._get_valid_access_token("user-123")

            assert result == "new_access_token"
            mock_gmail.refresh_access_token.assert_called_once_with("decrypted_refresh_token")
            mock_users.update_gmail_access_token.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_valid_access_token_not_connected(self):
        """Test getting token when Gmail not connected raises error"""
        manager = MessageManager()

        with patch("melting.core.dao.users_dao.users_dao") as mock_users:
            mock_users.get_gmail_credentials = AsyncMock(return_value=None)

            with pytest.raises(ValidationException, match="Gmail not connected"):
                await manager._get_valid_access_token("user-123")

    @pytest.mark.asyncio
    async def test_get_gmail_email(self):
        """Test getting Gmail email address"""
        manager = MessageManager()

        mock_credentials = {
            "gmail_email": "user@gmail.com"
        }

        with patch("melting.core.dao.users_dao.users_dao") as mock_users:
            mock_users.get_gmail_credentials = AsyncMock(return_value=mock_credentials)

            result = await manager.get_gmail_email("user-123")

            assert result == "user@gmail.com"

    @pytest.mark.asyncio
    async def test_get_gmail_email_not_connected(self):
        """Test getting Gmail email when not connected returns None"""
        manager = MessageManager()

        with patch("melting.core.dao.users_dao.users_dao") as mock_users:
            mock_users.get_gmail_credentials = AsyncMock(return_value=None)

            result = await manager.get_gmail_email("user-123")

            assert result is None
