"""
Inbox Response Monitoring Service

Scans users' Gmail inboxes for responses from contacts they've reached out to.
Produces a daily report with respondents, need_follow_ups, and dead_leads.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Set

from melting.connectors.gmail_client import gmail_client
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.outreach.contact_lifecycle_manager import contact_lifecycle_manager
from melting.core.utils.encryption import decrypt_token


class InboxMonitoringService:
    """
    Service for monitoring Gmail inboxes for contact responses.

    Runs as a daily cron job to:
    1. Detect responses from contacts
    2. Identify contacts needing follow-up
    3. Mark dead leads (no response after max follow-ups)
    4. Create daily report notifications
    """

    async def scan_user_inbox(self, user_id: str) -> Dict[str, Any]:
        """
        Scan single user's Gmail and produce daily report.

        Algorithm:
        1. Get contacts to monitor (cold + warm)
        2. Get sent messages with gmail_thread_id for those contacts
        3. Search Gmail inbox for responses in those threads
        4. Categorize contacts into respondents, need_follow_ups, dead_leads
        5. Update contact statuses

        Args:
            user_id: User UUID

        Returns:
            Daily report dict with respondents, need_follow_ups, dead_leads

        Raises:
            ValidationException: If Gmail not connected
            SystemOperationException: If Gmail API operations fail
        """
        from melting.core.dao.messages_dao import messages_dao
        from melting.core.dao.users_dao import users_dao

        app_logger.info(f"Starting inbox scan for user {user_id}")

        # Get user's Gmail credentials
        credentials = await users_dao.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException("Gmail not connected. Please reconnect your Gmail account.")

        # Get valid access token
        access_token = await self._get_valid_access_token(user_id, credentials)

        # Get contacts to monitor
        contacts_to_monitor = await contact_lifecycle_manager.get_contacts_to_monitor(user_id)
        waiting_contacts = contacts_to_monitor["waiting"]
        needs_reply_contacts = contacts_to_monitor["needs_reply"]
        all_contacts = waiting_contacts + needs_reply_contacts

        if not all_contacts:
            app_logger.info(f"User {user_id} has no contacts to monitor")
            return self._empty_report(user_id)

        # Build contact lookup by ID
        contact_lookup = {c["contact_id"]: c for c in all_contacts}
        contact_ids = list(contact_lookup.keys())

        # Get sent messages with thread IDs for these contacts
        sent_messages = await messages_dao.get_sent_messages_with_thread_ids(
            user_id, contact_ids
        )

        if not sent_messages:
            app_logger.info(f"User {user_id} has no sent messages with thread IDs")
            return self._empty_report(user_id)

        # Build thread_id -> contact mapping
        thread_to_contact = {}
        for msg in sent_messages:
            thread_id = msg["gmail_thread_id"]
            contact_id = msg["contact_id"]
            if thread_id and contact_id:
                thread_to_contact[thread_id] = {
                    "contact_id": contact_id,
                    "contact_info": contact_lookup[contact_id],
                    "sent_message": msg
                }

        # Search Gmail inbox for responses
        respondents = []
        responded_contact_ids: Set[str] = set()

        # Get inbox messages from last 24 hours (daily scan)
        inbox_messages = await gmail_client.list_messages(
            access_token=access_token,
            query="in:inbox newer_than:1d",
            max_results=200
        )

        # Find messages that match our sent threads
        our_thread_ids = set(thread_to_contact.keys())
        matching_messages = [
            m for m in inbox_messages
            if m.get("threadId") in our_thread_ids
        ]

        user_gmail = credentials["gmail_email"]

        # Process responses
        for msg_meta in matching_messages:
            thread_id = msg_meta["threadId"]
            thread_info = thread_to_contact[thread_id]
            contact_id = thread_info["contact_id"]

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

            # parse_message_headers returns dict with lowercase keys for found headers
            # Keys may not exist if header wasn't present in the email
            from_addr = headers.get("from") or ""
            subject = headers.get("subject") or ""

            # Verify this is actually a response (not our sent message)
            if user_gmail.lower() in from_addr.lower():
                # This is our own message, not a response
                continue

            # Record the response
            contact_info = thread_info["contact_info"]

            # Create received message record
            await messages_dao.create_message({
                "user_id": user_id,
                "contact_id": contact_id,
                "company_id": contact_info.get("company_id"),
                "from_email": from_addr,
                "to_email": user_gmail,
                "subject": subject,
                "body_text": body[:5000] if body else "",  # Limit body size
                "gmail_message_id": msg_meta["id"],
                "gmail_thread_id": thread_id,
                "direction": "received",
                "status": "received",
                "received_at": datetime.now()
            })

            # Update contact status to needs_reply
            new_status = await contact_lifecycle_manager.mark_responded(user_id, contact_id)

            # Build contact name from first_name and last_name
            first_name = contact_info.get("first_name") or ""
            last_name = contact_info.get("last_name") or ""
            contact_name = f"{first_name} {last_name}".strip()

            # Add to respondents list
            respondents.append({
                "contact_id": contact_id,
                "contact_name": contact_name,
                "company_id": contact_info.get("company_id"),
                "company_name": contact_info.get("company_name") or "",
                "new_status": new_status,
                "message_preview": body[:150] if body else ""
            })

            responded_contact_ids.add(contact_id)
            app_logger.info(
                f"Detected response from contact {contact_id} for user {user_id}"
            )

        # Get contacts needing follow-up (exclude those who responded)
        need_follow_ups = await self._get_need_follow_ups(user_id, responded_contact_ids)

        # Get and process dead leads
        dead_leads = await self._process_dead_leads(user_id, responded_contact_ids)

        # Build report
        report = {
            "user_id": user_id,
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": respondents,
            "need_follow_ups": need_follow_ups,
            "dead_leads": dead_leads
        }

        app_logger.info(
            f"Inbox scan complete for user {user_id}: "
            f"{len(respondents)} responses, {len(need_follow_ups)} need follow-up, "
            f"{len(dead_leads)} dead leads"
        )

        return report

    async def run_daily_inbox_scan(self) -> Dict[str, Any]:
        """
        Run inbox scan for all users with Gmail connected.

        Called by scheduler daily at 7 AM.

        Returns:
            Aggregate stats across all users
        """
        from melting.core.dao.notifications_dao import notifications_dao
        from melting.core.dao.users_dao import users_dao

        app_logger.info("Starting daily inbox scan for all users")

        users = await users_dao.get_users_with_gmail_connected()
        app_logger.info(f"Found {len(users)} users with Gmail connected")

        total_respondents = 0
        total_need_followups = 0
        total_dead_leads = 0
        users_processed = 0
        users_with_activity = 0
        users_failed = 0

        for user in users:
            user_id = str(user["id"])
            try:
                report = await self.scan_user_inbox(user_id)

                respondents = report["respondents"]
                need_follow_ups = report["need_follow_ups"]
                dead_leads = report["dead_leads"]

                # Create notification if there's any activity
                if respondents or need_follow_ups or dead_leads:
                    await notifications_dao.create(
                        user_id=user_id,
                        notification_type="daily_outreach_report",
                        title="Daily Outreach Report",
                        message=(
                            f"{len(respondents)} response(s), "
                            f"{len(need_follow_ups)} need follow-up, "
                            f"{len(dead_leads)} marked inactive"
                        ),
                        metadata={
                            "scan_date": report["scan_date"],
                            "respondents": respondents,
                            "need_follow_ups": need_follow_ups,
                            "dead_leads": dead_leads
                        }
                    )
                    users_with_activity += 1

                total_respondents += len(respondents)
                total_need_followups += len(need_follow_ups)
                total_dead_leads += len(dead_leads)
                users_processed += 1

            except Exception as e:
                # Log error but continue with other users - one user's failure
                # shouldn't prevent processing others in a batch job
                app_logger.error(f"Failed to scan inbox for user {user_id}: {e}")
                users_failed += 1
                continue

        summary = {
            "users_processed": users_processed,
            "users_failed": users_failed,
            "users_with_activity": users_with_activity,
            "total_respondents": total_respondents,
            "total_need_followups": total_need_followups,
            "total_dead_leads": total_dead_leads
        }

        app_logger.info(
            f"Daily inbox scan complete: {users_processed} users processed, "
            f"{users_failed} failed, {total_respondents} responses, "
            f"{total_need_followups} need follow-up, {total_dead_leads} dead leads"
        )

        return summary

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

    async def _get_need_follow_ups(
        self,
        user_id: str,
        responded_contact_ids: Set[str]
    ) -> List[Dict[str, Any]]:
        """Get contacts needing follow-up, excluding those who responded."""
        contacts = await contact_lifecycle_manager.get_contacts_needing_followup(user_id)

        need_follow_ups = []
        for contact in contacts:
            contact_id = contact["contact_id"]
            if contact_id in responded_contact_ids:
                continue

            # Build contact name - fields may be None from DB
            first_name = contact.get("first_name") or ""
            last_name = contact.get("last_name") or ""
            contact_name = f"{first_name} {last_name}".strip()

            last_activity_date = contact.get("last_activity_date")
            # Handle both datetime objects and ISO strings
            if last_activity_date:
                if isinstance(last_activity_date, str):  # noqa: ignore principle linter
                    # Already a string, extract just the date part
                    last_activity_str = last_activity_date[:10]
                else:
                    last_activity_str = last_activity_date.strftime("%Y-%m-%d")
            else:
                last_activity_str = None

            need_follow_ups.append({
                "contact_id": contact_id,
                "contact_name": contact_name,
                "company_id": contact.get("company_id"),
                "company_name": contact.get("company_name") or "",
                "days_since_activity": contact["days_since_activity"],
                "followup_count": contact["followup_count"],
                "last_activity_date": last_activity_str
            })

        return need_follow_ups

    async def _process_dead_leads(
        self,
        user_id: str,
        responded_contact_ids: Set[str]
    ) -> List[Dict[str, Any]]:
        """Get and mark contacts as dead_lead."""
        contacts = await contact_lifecycle_manager.get_contacts_for_dead_lead(user_id)

        dead_leads = []
        for contact in contacts:
            contact_id = contact["contact_id"]
            if contact_id in responded_contact_ids:
                continue

            # Mark as dead_lead
            await contact_lifecycle_manager.mark_dead_lead(user_id, contact_id)

            # Build contact name - fields may be None from DB
            first_name = contact.get("first_name") or ""
            last_name = contact.get("last_name") or ""
            contact_name = f"{first_name} {last_name}".strip()

            dead_leads.append({
                "contact_id": contact_id,
                "contact_name": contact_name,
                "company_id": contact.get("company_id"),
                "company_name": contact.get("company_name") or "",
                "followup_count": contact["followup_count"],
                "marked_dead_lead_date": datetime.now().strftime("%Y-%m-%d")
            })

            app_logger.info(
                f"Marked contact {contact_id} as dead_lead for user {user_id}"
            )

        return dead_leads

    def _empty_report(self, user_id: str) -> Dict[str, Any]:
        """Return an empty report structure."""
        return {
            "user_id": user_id,
            "scan_date": datetime.now().strftime("%Y-%m-%d"),
            "respondents": [],
            "need_follow_ups": [],
            "dead_leads": []
        }


# Singleton instance
inbox_monitoring = InboxMonitoringService()
