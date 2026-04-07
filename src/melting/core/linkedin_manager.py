"""LinkedInManager — Orchestrates LinkedIn connect requests via browser extension."""

import re
import uuid
from typing import Any, Dict

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.outreach_messages_dao import outreach_messages_dao
from melting.core.exceptions import ValidationException
from melting.infra.extension_websocket import extension_connection_manager
from melting.infra.logging import app_logger

LINKEDIN_URL_PATTERN = re.compile(r"^(https?://)?(www\.)?linkedin\.com/in/[\w-]+/?$")
MAX_MESSAGE_LENGTH = 300
CONNECT_TIMEOUT_SECONDS = 60


class LinkedInManager:
    """Manages LinkedIn outreach via the Chrome extension."""

    async def send_connect_request(
        self,
        user_id: str,
        contact_id: str,
        linkedin_url: str,
        message: str,
    ) -> Dict[str, Any]:
        """Send a LinkedIn connect request via the Chrome extension."""
        if not LINKEDIN_URL_PATTERN.match(linkedin_url):
            raise ValidationException(
                "Invalid LinkedIn URL — must be a linkedin.com/in/ profile"
            )

        # Normalize to https://
        if not linkedin_url.startswith("http"):
            linkedin_url = f"https://{linkedin_url}"

        if len(message) > MAX_MESSAGE_LENGTH:
            raise ValidationException(
                f"Message exceeds {MAX_MESSAGE_LENGTH} character limit"
            )

        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ValidationException("Contact is not tracked")

        contact = await companies_dao.get_contact(contact_id)
        if not contact or not contact.linkedin_url:
            raise ValidationException("Contact has no LinkedIn URL")

        if not extension_connection_manager.is_connected(user_id):
            raise ValidationException("Chrome extension is not connected")

        command = {
            "type": "linkedin_connect",
            "correlation_id": str(uuid.uuid4()),
            "linkedin_url": linkedin_url,
            "message": message,
        }

        try:
            response = await extension_connection_manager.send_message_and_wait(
                user_id, command, CONNECT_TIMEOUT_SECONDS
            )
        except TimeoutError:
            raise ValidationException(
                "LinkedIn connect timed out. Please try again."
            )

        if not response["success"]:
            raise ValidationException(f"LinkedIn connect failed: {response['error']}")

        await outreach_messages_dao.create(
            user_id=user_id,
            contact_id=contact_id,
            body=message,
            channel="linkedin",
            direction="outbound",
            status="sent",
        )

        await contact_tracking_dao.mark_linkedin_connect_sent(
            user_id=user_id, contact_id=contact_id
        )

        app_logger.info(f"LinkedIn connect sent to contact {contact_id}")

        return {
            "success": True,
            "contact_id": contact_id,
            "status": "connect_sent",
        }


linkedin_manager = LinkedInManager()
