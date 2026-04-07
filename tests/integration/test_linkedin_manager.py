"""Tests for LinkedInManager — LinkedIn connect request orchestration."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from melting.core.exceptions import ValidationException

MODULE = "melting.core.linkedin_manager"


@pytest.fixture
def mock_deps():
    """Patch all external dependencies for LinkedInManager tests."""
    with (
        patch(f"{MODULE}.extension_connection_manager") as mock_ext,
        patch(f"{MODULE}.companies_dao") as mock_companies,
        patch(f"{MODULE}.contact_tracking_dao") as mock_ct_dao,
        patch(f"{MODULE}.outreach_messages_dao") as mock_om_dao,
    ):
        yield {
            "ext": mock_ext,
            "companies": mock_companies,
            "ct_dao": mock_ct_dao,
            "om_dao": mock_om_dao,
        }


@pytest.fixture
def manager():
    from melting.core.linkedin_manager import LinkedInManager
    return LinkedInManager()


@pytest.fixture
def mock_contact():
    contact = MagicMock()
    contact.id = "contact-1"
    contact.linkedin_url = "https://linkedin.com/in/jsmith"
    contact.first_name = "John"
    contact.last_name = "Smith"
    return contact


@pytest.fixture
def mock_tracking():
    tracking = MagicMock()
    tracking.user_id = "user-1"
    tracking.contact_id = "contact-1"
    return tracking


@pytest.fixture
def mock_outreach_message():
    msg = MagicMock()
    msg.id = "msg-1"
    return msg


class TestValidation:
    """Validation failures should raise ValidationException."""

    @pytest.mark.asyncio
    async def test_invalid_linkedin_url(self, mock_deps, manager):
        with pytest.raises(ValidationException, match="Invalid LinkedIn URL"):
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url="https://example.com/profile",
                message="Hi there",
            )

    @pytest.mark.asyncio
    async def test_message_too_long(self, mock_deps, manager):
        with pytest.raises(ValidationException, match="300 character"):
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url="https://linkedin.com/in/jsmith",
                message="x" * 301,
            )

    @pytest.mark.asyncio
    async def test_contact_not_tracked(self, mock_deps, manager):
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="not tracked"):
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url="https://linkedin.com/in/jsmith",
                message="Hi there",
            )

    @pytest.mark.asyncio
    async def test_contact_no_linkedin_url(self, mock_deps, manager, mock_tracking):
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=mock_tracking)
        no_linkedin = MagicMock()
        no_linkedin.linkedin_url = None
        mock_deps["companies"].get_contact = AsyncMock(return_value=no_linkedin)

        with pytest.raises(ValidationException, match="no LinkedIn URL"):
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url="https://linkedin.com/in/jsmith",
                message="Hi there",
            )

    @pytest.mark.asyncio
    async def test_extension_not_connected(self, mock_deps, manager, mock_tracking, mock_contact):
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=mock_tracking)
        mock_deps["companies"].get_contact = AsyncMock(return_value=mock_contact)
        mock_deps["ext"].is_connected.return_value = False

        with pytest.raises(ValidationException, match="not connected"):
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url="https://linkedin.com/in/jsmith",
                message="Hi there",
            )


class TestSendConnectRequest:
    """Test the full send flow."""

    @pytest.mark.asyncio
    async def test_success(self, mock_deps, manager, mock_tracking, mock_contact, mock_outreach_message):
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=mock_tracking)
        mock_deps["companies"].get_contact = AsyncMock(return_value=mock_contact)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "type": "linkedin_connect_result",
            "success": True,
        })
        mock_deps["om_dao"].create = AsyncMock(return_value=mock_outreach_message)
        mock_deps["ct_dao"].mark_linkedin_connect_sent = AsyncMock(return_value=mock_tracking)

        result = await manager.send_connect_request(
            user_id="user-1",
            contact_id="contact-1",
            linkedin_url="https://linkedin.com/in/jsmith",
            message="Hi there",
        )

        assert result["success"] is True
        assert result["contact_id"] == "contact-1"
        assert result["status"] == "connect_sent"

        # Verify outreach message created with correct params
        mock_deps["om_dao"].create.assert_called_once()
        call_kwargs = mock_deps["om_dao"].create.call_args.kwargs
        assert call_kwargs["channel"] == "linkedin"
        assert call_kwargs["status"] == "sent"
        assert call_kwargs["body"] == "Hi there"

        # Verify contact tracking updated
        mock_deps["ct_dao"].mark_linkedin_connect_sent.assert_called_once_with(
            user_id="user-1", contact_id="contact-1"
        )

    @pytest.mark.asyncio
    async def test_extension_failure(self, mock_deps, manager, mock_tracking, mock_contact):
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=mock_tracking)
        mock_deps["companies"].get_contact = AsyncMock(return_value=mock_contact)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={
            "type": "linkedin_connect_result",
            "success": False,
            "error": "already_connected",
        })

        with pytest.raises(ValidationException, match="already_connected"):
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url="https://linkedin.com/in/jsmith",
                message="Hi there",
            )

        # Verify no DB writes on failure
        mock_deps["om_dao"].create.assert_not_called()
        mock_deps["ct_dao"].mark_linkedin_connect_sent.assert_not_called()

    @pytest.mark.asyncio
    async def test_timeout(self, mock_deps, manager, mock_tracking, mock_contact):
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=mock_tracking)
        mock_deps["companies"].get_contact = AsyncMock(return_value=mock_contact)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(side_effect=TimeoutError("timed out"))

        with pytest.raises(ValidationException, match="timed out"):
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url="https://linkedin.com/in/jsmith",
                message="Hi there",
            )

    @pytest.mark.asyncio
    async def test_valid_linkedin_url_variants(self, mock_deps, manager, mock_tracking, mock_contact, mock_outreach_message):
        """Various valid LinkedIn URL formats should be accepted."""
        mock_deps["ct_dao"].get_tracked_contact = AsyncMock(return_value=mock_tracking)
        mock_deps["companies"].get_contact = AsyncMock(return_value=mock_contact)
        mock_deps["ext"].is_connected.return_value = True
        mock_deps["ext"].send_message_and_wait = AsyncMock(return_value={"success": True})
        mock_deps["om_dao"].create = AsyncMock(return_value=mock_outreach_message)
        mock_deps["ct_dao"].mark_linkedin_connect_sent = AsyncMock(return_value=mock_tracking)

        valid_urls = [
            "https://linkedin.com/in/jsmith",
            "https://www.linkedin.com/in/jsmith",
            "https://linkedin.com/in/jsmith/",
            "https://www.linkedin.com/in/john-smith-123/",
            "linkedin.com/in/jsmith",
            "www.linkedin.com/in/jsmith",
        ]

        for url in valid_urls:
            await manager.send_connect_request(
                user_id="user-1",
                contact_id="contact-1",
                linkedin_url=url,
                message="Hi",
            )
