"""
Inbox Response Monitoring Service

Scans users' Gmail inboxes for responses from contacts in active sequences.
When a response is detected:
1. Records the message in email_messages
2. Sets sequence_enrollments.status = RESPONDED

Called by sequence_processing task before generating drafts to ensure enrollments are current.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, Set

from melting.connectors.gmail_client import gmail_client
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.utils.encryption import decrypt_token


class InboxMonitoringService:
    """
    Service for monitoring Gmail inboxes for contact responses.

    Detects responses from contacts in active sequences and updates enrollment status.
    """

    async def scan_user_inbox(self, user_id: str) -> Dict[str, Any]:
        """
        Scan single user's Gmail for responses and update enrollment statuses.

        Algorithm:
        1. Get active sequence enrollments (contacts in sequences)
        2. Get sent messages with gmail_thread_id for those contacts
        3. Search Gmail inbox for responses in those threads
        4. Update enrollment status to RESPONDED when response detected

        Args:
            user_id: User UUID

        Returns:
            Stats dict: {"responses_detected": N}

        Raises:
            ValidationException: If Gmail not connected
        """
        from melting.core.dao.messages_dao import messages_dao
        from melting.core.dao.sequences_dao import sequences_dao
        from melting.core.dao.users_dao import users_dao

        app_logger.info(f"Starting inbox scan for user {user_id}")

        # Get user's Gmail credentials
        credentials = await users_dao.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException("Gmail not connected")

        # Get valid access token
        access_token = await self._get_valid_access_token(user_id, credentials)

        # Get active enrollments (contacts in sequences that could respond)
        active_enrollments = await sequences_dao.get_active_enrollments_for_user(user_id)

        if not active_enrollments:
            app_logger.info(f"User {user_id} has no active sequence enrollments to monitor")
            return {"responses_detected": 0}

        # Build contact lookup by ID (convert to str to handle asyncpg UUID vs str mismatch)
        contact_lookup = {str(e["contact_id"]): e for e in active_enrollments}
        contact_ids = list(contact_lookup.keys())

        # Get sent messages with thread IDs for these contacts
        sent_messages = await messages_dao.get_sent_messages_with_thread_ids(
            user_id, contact_ids
        )

        if not sent_messages:
            app_logger.info(f"User {user_id} has no sent messages with thread IDs")
            return {"responses_detected": 0}

        # Build thread_id -> enrollment mapping
        thread_to_enrollment = {}
        for msg in sent_messages:
            thread_id = msg["gmail_thread_id"]
            contact_id = str(msg["contact_id"]) if msg["contact_id"] else None
            if thread_id and contact_id and contact_id in contact_lookup:
                thread_to_enrollment[thread_id] = {
                    "contact_id": contact_id,
                    "enrollment": contact_lookup[contact_id],
                }

        # Search Gmail inbox for responses (4h buffer for 3h scheduler)
        responded_contact_ids: Set[str] = set()
        responses_detected = 0

        inbox_messages = await gmail_client.list_messages(
            access_token=access_token,
            query="in:inbox newer_than:4h",
            max_results=200
        )

        # Find messages that match our sent threads
        our_thread_ids = set(thread_to_enrollment.keys())
        matching_messages = [
            m for m in inbox_messages
            if m.get("threadId") in our_thread_ids
        ]

        user_gmail = credentials["gmail_email"]

        # Process responses
        for msg_meta in matching_messages:
            thread_id = msg_meta["threadId"]
            enrollment_info = thread_to_enrollment[thread_id]
            contact_id = enrollment_info["contact_id"]
            enrollment = enrollment_info["enrollment"]

            # Skip if we already processed this contact in this scan
            if contact_id in responded_contact_ids:
                continue

            # Check if we already recorded this specific message
            gmail_message_id = msg_meta["id"]
            already_recorded = await messages_dao.has_received_message_by_gmail_id(
                user_id, gmail_message_id
            )
            if already_recorded:
                continue

            # Get message details
            full_msg = await gmail_client.get_message(access_token, msg_meta["id"])
            headers = gmail_client.parse_message_headers(full_msg)
            body = gmail_client.parse_message_body(full_msg)

            from_addr = headers.get("from") or ""
            subject = headers.get("subject") or ""

            # Verify this is actually a response (not our sent message)
            if user_gmail.lower() in from_addr.lower():
                continue

            # Record the response message
            response_time = datetime.now()
            await messages_dao.create_message({
                "user_id": user_id,
                "contact_id": contact_id,
                "company_id": enrollment.get("company_id"),
                "from_email": from_addr,
                "to_email": user_gmail,
                "subject": subject,
                "body_text": body[:5000] if body else "",
                "gmail_message_id": msg_meta["id"],
                "gmail_thread_id": thread_id,
                "direction": "received",
                "status": "received",
                "received_at": response_time
            })

            # Mark enrollment as engaged (handles draft clearing, status update, notification)
            from melting.core.outreach.sequence_manager import (
                AdvanceReason,
                sequence_manager,
            )
            await sequence_manager.advance_enrollment(
                enrollment_id=enrollment["enrollment_id"],
                reason=AdvanceReason.RESPONSE_RECEIVED,
                contact_info={
                    "first_name": enrollment.get("first_name", ""),
                    "last_name": enrollment.get("last_name", ""),
                    "company_name": enrollment.get("company_name", ""),
                },
            )

            responded_contact_ids.add(contact_id)
            responses_detected += 1
            app_logger.info(
                f"Detected response from contact {contact_id} for user {user_id}"
            )

        app_logger.info(f"Inbox scan complete for user {user_id}: {responses_detected} responses")

        return {"responses_detected": responses_detected}

    async def _get_valid_access_token(
        self,
        user_id: str,
        credentials: Dict[str, Any]
    ) -> str:
        """
        Get valid Gmail access token, refreshing if needed.

        Raises:
            SystemOperationException: If token refresh fails
        """
        from melting.core.dao.users_dao import users_dao
        from melting.core.utils.encryption import encrypt_token

        access_token = decrypt_token(credentials["access_token_encrypted"])
        expires_at = credentials["expires_at"]
        now = datetime.now()

        # Check if token needs refresh (with 5 min buffer)
        if not expires_at or expires_at <= now + timedelta(minutes=5):
            app_logger.info(f"Refreshing Gmail token for user {user_id}")
            refresh_token = decrypt_token(credentials["refresh_token_encrypted"])
            new_tokens = await gmail_client.refresh_access_token(refresh_token)
            access_token = new_tokens["access_token"]

            # Update stored token
            await users_dao.update_gmail_access_token(
                user_id=user_id,
                access_token_encrypted=encrypt_token(access_token),
                expires_at=new_tokens["expires_at"]
            )

        return access_token


# Singleton instance
inbox_monitoring = InboxMonitoringService()
