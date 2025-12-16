"""Module tests for MessageRepository"""

import pytest
from unittest.mock import AsyncMock, patch

from melting.core.repositories.messages import message_repository
from melting.core.exceptions import ValidationException, ResourceNotFoundException


class TestMessageRepositoryRetrieval:
    """Tests for message retrieval methods"""

    @pytest.mark.asyncio
    async def test_get_message(self):
        """Test getting a message by ID"""
        mock_message = {
            "id": "message-123",
            "user_id": "user-123",
            "subject": "Test"
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            result = await message_repository.get(
                user_id="user-123",
                message_id="message-123"
            )

            assert result == mock_message

    @pytest.mark.asyncio
    async def test_get_message_not_found(self):
        """Test getting non-existent message raises error"""
        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=None)

            with pytest.raises(ResourceNotFoundException):
                await message_repository.get(
                    user_id="user-123",
                    message_id="nonexistent"
                )

    @pytest.mark.asyncio
    async def test_get_message_wrong_user(self):
        """Test getting message belonging to different user raises error"""
        mock_message = {
            "id": "message-123",
            "user_id": "other-user",
            "subject": "Test"
        }

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_by_id = AsyncMock(return_value=mock_message)

            with pytest.raises(ResourceNotFoundException):
                await message_repository.get(
                    user_id="user-123",
                    message_id="message-123"
                )

    @pytest.mark.asyncio
    async def test_list_by_user(self):
        """Test getting messages with filters"""
        mock_messages = [
            {"id": "msg-1", "subject": "Test 1"},
            {"id": "msg-2", "subject": "Test 2"}
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_user_messages = AsyncMock(return_value=mock_messages)

            result = await message_repository.list_by_user(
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
        mock_messages = [
            {"id": "msg-1", "direction": "sent"},
            {"id": "msg-2", "direction": "received"}
        ]

        with patch("melting.core.dao.messages_dao.messages_dao") as mock_dao:
            mock_dao.get_conversation_with_contact = AsyncMock(return_value=mock_messages)

            result = await message_repository.get_conversation(
                user_id="user-123",
                contact_id="contact-123"
            )

            assert result == mock_messages

    @pytest.mark.asyncio
    async def test_get_conversation_empty_contact_id(self):
        """Test getting conversation with empty contact ID raises error"""
        with pytest.raises(ValidationException):
            await message_repository.get_conversation(
                user_id="user-123",
                contact_id=""
            )
