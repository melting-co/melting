"""
Outreach manager - per-company communication operations.

Consolidates per-company outreach including:
- Message retrieval for a company
- Email sending through contacts
- Best contacts identification (using MatchingManager)
- Strategic personalization planning
"""

from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


class OutreachManager:
    """
    Per-company communication manager.

    Responsibilities:
    - Get messages for a company (drafts, sent, received)
    - Send messages to contacts at a company
    - Find best contacts to reach out to (scored by MatchingManager)
    - Generate strategic outreach plans
    """

    # =========================================================================
    # MESSAGES
    # =========================================================================

    async def find_messages(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        direction: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """
        Get messages for a company.

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: Filter by status ('draft', 'sent', 'failed')
            direction: Filter by direction ('sent', 'received')
            limit: Max results
            offset: Pagination offset

        Returns:
            {
                "messages": List of messages,
                "count": Total count,
                "drafts_count": Number of drafts,
                "sent_count": Number of sent messages
            }
        """
        from melting.core.dao.messages_dao import messages_dao

        messages = await messages_dao.list_messages_for_company(
            user_id=user_id,
            company_id=company_id,
            status=status,
            limit=limit,
            offset=offset,
        )

        # Get counts for UI badges
        drafts_count = sum(1 for m in messages if m["status"] == "draft")
        sent_count = sum(1 for m in messages if m["status"] == "sent")

        return {
            "messages": messages,
            "count": len(messages),
            "drafts_count": drafts_count,
            "sent_count": sent_count,
            "limit": limit,
            "offset": offset,
        }

    async def get_conversation(
        self, user_id: str, contact_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get full conversation with a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            List of messages ordered by timestamp
        """
        from melting.core.dao.messages_dao import messages_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await messages_dao.get_conversation_with_contact(
            user_id=user_id, contact_id=contact_id
        )

    async def get_messages_count(self, user_id: str, company_id: str) -> int:
        """
        Get count of messages for a company.

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            Number of messages
        """
        from melting.core.dao.messages_dao import messages_dao

        return await messages_dao.count_messages_by_company(
            user_id=user_id, company_id=company_id
        )

    async def get_message(self, user_id: str, message_id: str) -> Dict[str, Any]:
        """
        Get a specific message by ID.

        Args:
            user_id: User UUID
            message_id: Message UUID

        Returns:
            Message data

        Raises:
            ResourceNotFoundException: If message not found
        """
        from melting.core.dao.messages_dao import messages_dao

        if not message_id or not message_id.strip():
            raise ValidationException("Message ID is required")

        message = await messages_dao.get_by_id(message_id)
        if not message or message["user_id"] != user_id:
            raise ResourceNotFoundException("Message not found")

        return message

    async def list_messages_for_company(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """
        List messages for a company with pagination.

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: Filter by status
            limit: Max results
            offset: Pagination offset

        Returns:
            {"messages": [...], "count": N, "limit": N, "offset": N}
        """
        from melting.core.dao.messages_dao import messages_dao

        messages = await messages_dao.list_messages_for_company(
            user_id=user_id,
            company_id=company_id,
            status=status,
            limit=limit,
            offset=offset,
        )

        return {
            "messages": messages,
            "count": len(messages),
            "limit": limit,
            "offset": offset,
        }

    # =========================================================================
    # SENDING
    # =========================================================================

    async def send_message(
        self,
        user_id: str,
        contact_id: str,
        subject: str,
        body: str,
        company_id: Optional[str] = None,
        template_id: Optional[str] = None,
        draft_id: Optional[str] = None,
        gmail_thread_id: Optional[str] = None,
        received_message_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send an email to a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body
            company_id: Optional company UUID
            template_id: Optional template ID used
            draft_id: Optional draft to convert to sent
            gmail_thread_id: Optional Gmail thread ID for threading
            received_message_id: Optional received message to mark as handled

        Returns:
            Sent message record
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.outreach.email_service import email_service

        # Get contact email
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        email = contact.get("email")
        if not email:
            raise ValidationException("Contact does not have an email address")

        # Get company_id from contact if not provided
        if not company_id:
            company_id = contact.get("company_id")

        # Send via email service
        message = await email_service.send_email(
            user_id=user_id,
            to_email=email,
            subject=subject,
            body=body,
            contact_id=contact_id,
            company_id=company_id,
            template_id=template_id,
            draft_id=draft_id,
            gmail_thread_id=gmail_thread_id,
            received_message_id=received_message_id,
        )

        return message

    async def send_from_template(
        self,
        user_id: str,
        contact_id: str,
        template_id: str,
        company_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send an email using a template.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            template_id: Template ID
            company_id: Optional company UUID

        Returns:
            Sent message record
        """
        from melting.core.outreach.email_service import email_service

        return await email_service.send_from_template(
            user_id=user_id,
            contact_id=contact_id,
            template_id=template_id,
            company_id=company_id,
        )

    async def send_draft(self, user_id: str, message_id: str) -> Dict[str, Any]:
        """
        Send an existing draft message.

        Args:
            user_id: User UUID
            message_id: Draft message UUID

        Returns:
            Sent message record

        Raises:
            ResourceNotFoundException: If draft not found
            ValidationException: If message is not a draft
        """
        from melting.core.outreach.email_service import email_service

        # Get and validate draft
        draft = await self.get_message(user_id, message_id)

        if draft["status"] != "draft":
            raise ValidationException("Message is not a draft")

        # Send using email service
        return await email_service.send_email(
            user_id=user_id,
            to_email=draft["to_email"],
            subject=draft["subject"],
            body=draft["body_text"],
            contact_id=draft.get("contact_id"),
            company_id=draft.get("company_id"),
            template_id=draft.get("template_id"),
            draft_id=message_id,
        )

    # =========================================================================
    # BEST CONTACTS
    # =========================================================================

    async def find_best_contacts(
        self,
        user_id: str,
        company_id: str,
        limit: int = 5,
        role_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Find the best contacts to reach out to at a company.

        Uses MatchingManager to score contacts based on:
        - Role relevance (recruiter, hiring manager, etc.)
        - Shared background (college, previous companies)
        - Existing relationship (messages exchanged)

        Args:
            user_id: User UUID
            company_id: Company UUID
            limit: Max contacts to return
            role_filter: Optional title filter

        Returns:
            List of contacts sorted by match score (highest first)
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.users_dao import users_dao
        from melting.core.matching import matching_manager

        # Get user profile for matching
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        user_dict = user.model_dump()

        # Get contacts at company
        contacts = await contacts_dao.get_by_company(company_id, limit=100)

        if not contacts:
            return []

        # Apply role filter if provided
        if role_filter:
            filter_lower = role_filter.lower()
            contacts = [
                c
                for c in contacts
                if c.get("title") and filter_lower in c["title"].lower()
            ]

        # Score contacts using MatchingManager
        scored_contacts = matching_manager.score_contacts(
            user=user_dict, contacts=contacts, context={"company_id": company_id}
        )

        # Add tracking status
        scored_contacts = await self._with_user_tracking(user_id, scored_contacts)

        return scored_contacts[:limit]

    async def _with_user_tracking(
        self, user_id: str, contacts: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Add user tracking status to contacts."""
        from melting.core.dao.contacts_dao import contacts_dao

        if not contacts:
            return contacts

        tracked = await contacts_dao.get_user_contacts(user_id)
        tracked_map = {str(t["contact_id"]): t for t in tracked}

        for contact in contacts:
            contact_id = str(contact["id"])
            tracking = tracked_map.get(contact_id)
            contact["is_tracked"] = tracking is not None
            contact["tracking_status"] = tracking["status"] if tracking else None

        return contacts

    # =========================================================================
    # STRATEGIC PLANNING
    # =========================================================================

    async def get_outreach_strategy(
        self, user_id: str, company_id: str
    ) -> Dict[str, Any]:
        """
        Generate a strategic outreach plan for a company.

        Returns analysis of:
        - Best contacts to reach (scored)
        - Recommended approach (cold vs warm intro)
        - Suggested templates
        - Current outreach status

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            {
                "company": Company details,
                "best_contacts": Top 5 scored contacts,
                "outreach_status": Current status,
                "recommended_templates": Suggested templates,
                "stats": Outreach statistics
            }
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.messages_dao import messages_dao
        from melting.core.dao.templates_dao import templates_dao

        # Get company
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        # Get tracking status
        tracking = await companies_dao.get_company_tracking(user_id, company_id)

        # Get best contacts
        best_contacts = await self.find_best_contacts(
            user_id=user_id, company_id=company_id, limit=5
        )

        # Get message stats
        messages = await messages_dao.list_messages_for_company(
            user_id=user_id, company_id=company_id, limit=1000
        )

        drafts = [m for m in messages if m["status"] == "draft"]
        sent = [m for m in messages if m["status"] == "sent"]
        received = [m for m in messages if m["direction"] == "received"]

        # Get recommended templates (system templates visible to user)
        templates = await templates_dao.get_system_templates(user_id)
        cold_templates = [t for t in templates if t["category"] == "cold_outreach"]
        followup_templates = [t for t in templates if t["category"] == "followup"]

        # Determine recommended templates based on status
        recommended_templates = []
        if not sent:
            # No outreach yet - recommend cold templates
            recommended_templates = cold_templates[:3]
        elif not received:
            # Sent but no response - recommend followup
            recommended_templates = followup_templates[:3]

        return {
            "company": company.model_dump(),
            "tracking": tracking,
            "best_contacts": best_contacts,
            "stats": {
                "drafts_count": len(drafts),
                "sent_count": len(sent),
                "received_count": len(received),
                "response_rate": len(received) / len(sent) if sent else 0,
            },
            "recommended_templates": recommended_templates,  # Already dicts from DAO
        }

    # =========================================================================
    # DRAFTS
    # =========================================================================

    async def create_draft(
        self,
        user_id: str,
        company_id: str,
        contact_id: str,
        subject: str,
        body: str,
        message_type: str = "cold_outreach",
    ) -> Dict[str, Any]:
        """
        Create a draft message.

        Args:
            user_id: User UUID
            company_id: Company UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body
            message_type: Type of message ('cold_outreach', 'followup', 'thank_you')

        Returns:
            {"draft": Draft message, "action": "created" | "updated"}
        """
        from melting.core.outreach.email_service import email_service

        return await email_service.create_or_update_draft(
            user_id=user_id,
            company_id=company_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            message_type=message_type,
        )

    async def update_draft(
        self, user_id: str, message_id: str, data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update a draft message.

        Args:
            user_id: User UUID
            message_id: Message UUID
            data: Fields to update

        Returns:
            Updated message
        """
        from melting.core.outreach.email_service import email_service

        return await email_service.update_draft(
            user_id=user_id, message_id=message_id, data=data
        )

    async def delete_draft(self, user_id: str, message_id: str) -> bool:
        """
        Delete a draft message.

        Args:
            user_id: User UUID
            message_id: Message UUID

        Returns:
            True if deleted
        """
        from melting.core.outreach.email_service import email_service

        return await email_service.delete_draft(user_id=user_id, message_id=message_id)

    # =========================================================================
    # INBOX MONITORING (Contact outreach lifecycle)
    # =========================================================================

    # Configuration for inbox monitoring
    FOLLOWUP_THRESHOLD_BUSINESS_DAYS = 3  # Business days before needing follow-up
    MAX_FOLLOWUP_ATTEMPTS = 3  # Follow-ups before marking dead_lead

    async def record_outreach(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Record that user sent outreach/reply to a contact.

        Always sets status to waiting_for_response and updates last_activity_date.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            notes: Optional notes

        Returns:
            Updated tracking record
        """
        from datetime import datetime

        from melting.core.pipeline_manager import pipeline_manager

        return await pipeline_manager.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status="waiting_for_response",
            last_activity_date=datetime.utcnow(),
            notes=notes,
        )

    async def get_contacts_to_monitor(
        self, user_id: str
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Get contacts that should be monitored for responses.

        Returns contacts in two categories:
        - waiting: status = "waiting_for_response" (user sent, waiting for contact)
        - needs_reply: status = "needs_reply" (contact replied, user should respond)

        Args:
            user_id: User UUID

        Returns:
            {"waiting": [...], "needs_reply": [...]}
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        waiting_contacts = await contacts_dao.get_tracked_contacts_by_statuses(
            user_id, ["waiting_for_response"]
        )
        needs_reply_contacts = await contacts_dao.get_tracked_contacts_by_statuses(
            user_id, ["needs_reply"]
        )

        return {"waiting": waiting_contacts, "needs_reply": needs_reply_contacts}

    async def mark_responded(self, user_id: str, contact_id: str) -> str:
        """
        Mark contact as having responded (contact replied).

        Sets status to needs_reply, updates last_activity_date, resets followup_count.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            The new status value ("needs_reply")
        """
        from datetime import datetime

        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Set status to needs_reply
        await contacts_dao.update_tracking_status(
            user_id, contact_id, "needs_reply"
        )

        # Update last_activity_date to now (contact replied)
        await contacts_dao.update_last_activity_date(
            user_id, contact_id, datetime.utcnow()
        )

        # Reset followup count (fresh chances)
        await contacts_dao.reset_followup_count(user_id, contact_id)

        return "needs_reply"

    async def mark_dead_lead(self, user_id: str, contact_id: str) -> Dict[str, Any]:
        """
        Mark contact as dead_lead.

        Called when contact has received MAX_FOLLOWUP_ATTEMPTS with no response.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            Updated tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        result = await contacts_dao.update_tracking_status(
            user_id, contact_id, "dead_lead"
        )

        if not result:
            raise ResourceNotFoundException("Contact tracking not found")

        return result

    async def get_contacts_needing_followup_by_days(
        self, user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get contacts where business days since last activity >= threshold.

        Only checks contacts in waiting_for_response status.

        Args:
            user_id: User UUID

        Returns:
            List of contacts needing follow-up with days_since_activity added
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.utils.datetime_utils import calculate_business_days_since

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        # Only check waiting_for_response contacts
        contacts = await contacts_dao.get_contacts_with_tracking_info(
            user_id, ["waiting_for_response"]
        )

        need_followup = []
        for contact in contacts:
            last_activity = contact.get("last_activity_date")
            followup_count = contact["followup_count"]

            if not last_activity:
                continue

            if followup_count >= self.MAX_FOLLOWUP_ATTEMPTS:
                continue

            days_since = calculate_business_days_since(last_activity)

            if days_since >= self.FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                contact["days_since_activity"] = days_since
                need_followup.append(contact)

        return need_followup

    async def get_contacts_for_dead_lead(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get contacts that should be marked as dead_lead.

        Filters waiting_for_response contacts where:
        - followup_count >= MAX_FOLLOWUP_ATTEMPTS
        - business days since last activity >= threshold

        Args:
            user_id: User UUID

        Returns:
            List of contacts to mark as dead_lead
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.utils.datetime_utils import calculate_business_days_since

        if not user_id or not user_id.strip():
            raise ValidationException("User ID is required")

        contacts = await contacts_dao.get_contacts_with_tracking_info(
            user_id, ["waiting_for_response"]
        )

        dead_leads = []
        for contact in contacts:
            last_activity = contact.get("last_activity_date")
            followup_count = contact["followup_count"]

            if not last_activity:
                continue

            if followup_count >= self.MAX_FOLLOWUP_ATTEMPTS:
                days_since = calculate_business_days_since(last_activity)
                if days_since >= self.FOLLOWUP_THRESHOLD_BUSINESS_DAYS:
                    contact["days_since_activity"] = days_since
                    dead_leads.append(contact)

        return dead_leads

    # =========================================================================
    # OUTREACH REPORTS
    # =========================================================================

    async def get_outreach_reports(self, user_id: str, days: int = 7) -> List[Dict[str, Any]]:
        """
        Get recent daily outreach reports for a user.

        Returns the last N days of daily outreach reports.
        Each report contains respondents, contacts needing follow-up, and dead leads.
        """
        from melting.core.dao.notifications_dao import notifications_dao

        return await notifications_dao.get_recent_by_type(
            user_id=user_id,
            notification_type="daily_outreach_report",
            days=days
        )


# Singleton instance
outreach_manager = OutreachManager()


def get_outreach_manager() -> OutreachManager:
    """Get the outreach manager singleton."""
    return outreach_manager
