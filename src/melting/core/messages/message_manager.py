"""Business logic for email messaging - orchestration, CRUD, drafts"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger
from melting.core.messages.gmail_service import gmail_service
from melting.core.usage_tracking.gmail_usage_tracker import gmail_usage_tracker


class MessageManager:
    """Manager for email messaging business logic - orchestration, CRUD, drafts"""

    # ============================================
    # SENDING METHODS
    # ============================================

    async def send_email(
        self,
        user_id: str,
        to_email: str,
        subject: str,
        body: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        template_id: Optional[str] = None,
        draft_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send an email via Gmail.

        This is the single entry point for all email sending. Handles:
        1. Gmail send (via gmail_service)
        2. Message record creation (or draft update)
        3. Contact tracking status update
        4. Company pipeline advancement

        Args:
            user_id: User UUID
            to_email: Recipient email address
            subject: Email subject
            body: Email body (plain text)
            contact_id: Optional associated contact
            company_id: Optional associated company
            template_id: Optional template ID used
            draft_id: Optional draft message ID - if provided, updates draft to sent
                      instead of creating new record

        Returns:
            Message record (created or updated from draft)

        Raises:
            ValidationException: If Gmail not connected or invalid input
            SystemOperationException: If sending fails
        """
        from melting.core.dao.messages_dao import messages_dao

        # Validate inputs
        if not to_email or not to_email.strip():
            raise ValidationException("Recipient email is required")

        if not subject or not subject.strip():
            raise ValidationException("Subject is required")

        if not body or not body.strip():
            raise ValidationException("Email body is required")

        # If draft_id provided, validate it exists and is a draft
        if draft_id:
            draft = await messages_dao.get_by_id_and_user(draft_id, user_id)
            if not draft:
                raise ResourceNotFoundException("Draft not found")
            if draft["status"] != "draft":
                raise ValidationException("Message is not a draft")

        # Get valid access token (handles refresh)
        access_token = await gmail_service.get_valid_access_token(user_id)

        # Get sender email
        from_email = await gmail_service.get_gmail_email(user_id)
        if not from_email:
            raise ValidationException("Gmail not connected")

        # Send via Gmail API
        gmail_result = await gmail_service.send_email(
            access_token=access_token,
            from_email=from_email,
            to_email=to_email,
            subject=subject,
            body=body
        )

        # Track Gmail API usage (fire-and-forget, non-blocking)
        await gmail_usage_tracker.track_usage(
            operation_type="send_email",
            units_used=1,
            user_id=user_id,
            resource_type="email",
            resource_id=gmail_result.get("gmail_message_id"),
            metadata={"to_email": to_email, "contact_id": contact_id}
        )

        if draft_id:
            # Update existing draft to sent status
            message = await messages_dao.mark_as_sent(
                message_id=draft_id,
                user_id=user_id,
                gmail_message_id=gmail_result["gmail_message_id"],
                gmail_thread_id=gmail_result["gmail_thread_id"]
            )
        else:
            # Create new message record
            message_data = {
                "user_id": user_id,
                "contact_id": contact_id,
                "company_id": company_id,
                "from_email": from_email,
                "to_email": to_email,
                "subject": subject,
                "body_text": body,
                "gmail_message_id": gmail_result["gmail_message_id"],
                "gmail_thread_id": gmail_result["gmail_thread_id"],
                "direction": "sent",
                "status": "sent",
                "template_id": template_id,
                "sent_at": datetime.now()
            }
            message = await messages_dao.create_message(message_data)

        app_logger.info(
            f"Email sent - user: {user_id}, to: {to_email}, "
            f"message_id: {message['id']}"
        )

        # Update contact status and trigger company tracking auto-update
        if contact_id:
            from melting.core.companies.company_pipeline_manager import (
                company_pipeline_manager,
            )
            from melting.core.dao.user_relations_dao import user_relations_dao

            await user_relations_dao.update_contact_tracking(
                user_id=user_id,
                contact_id=contact_id,
                status="outreach_sent"
            )

            if company_id:
                await company_pipeline_manager.maybe_advance_company_status(user_id, company_id)

        return message

    async def send_from_template(
        self,
        user_id: str,
        contact_id: str,
        template_id: str,
        company_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send an email using a template.

        Args:
            user_id: User UUID
            contact_id: Contact UUID (required for template variables)
            template_id: Template ID to use
            company_id: Optional company UUID (will use contact's company if not provided)

        Returns:
            Created message record

        Raises:
            ValidationException: If contact has no email or Gmail not connected
            ResourceNotFoundException: If template/contact not found
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.templates.template_renderer import template_renderer

        # Validate contact_id
        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Get contact
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if not contact.get("email"):
            raise ValidationException("Contact does not have an email address")

        # Get company_id from contact if not provided
        if not company_id:
            company_id = contact.get("company_id")

        # Render template
        rendered = await template_renderer.render_template(
            template_id=template_id,
            user_id=user_id,
            contact_id=contact_id,
            company_id=company_id
        )

        # Send email
        return await self.send_email(
            user_id=user_id,
            to_email=contact["email"],
            subject=rendered["subject"],
            body=rendered["body"],
            contact_id=contact_id,
            company_id=company_id,
            template_id=template_id
        )

    # ============================================
    # MESSAGE RETRIEVAL
    # ============================================

    async def get_message(
        self,
        user_id: str,
        message_id: str
    ) -> Dict[str, Any]:
        """
        Get a message by ID.

        Args:
            user_id: User UUID (for authorization)
            message_id: Message UUID

        Returns:
            Message dict

        Raises:
            ValidationException: If message doesn't belong to user
            ResourceNotFoundException: If message not found
        """
        from melting.core.dao.messages_dao import messages_dao

        if not message_id or not message_id.strip():
            raise ValidationException("Message ID is required")

        message = await messages_dao.get_by_id(message_id)
        if not message:
            raise ResourceNotFoundException("Message not found")

        # Verify ownership
        if message["user_id"] != user_id:
            raise ResourceNotFoundException("Message not found")

        return message

    async def get_messages(
        self,
        user_id: str,
        direction: Optional[str] = None,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Get messages for a user with filters.

        Args:
            user_id: User UUID
            direction: Filter by 'sent' or 'received'
            contact_id: Filter by contact
            company_id: Filter by company
            limit: Maximum results
            offset: Pagination offset

        Returns:
            {"messages": [...], "count": N, "limit": N, "offset": N}
        """
        from melting.core.dao.messages_dao import messages_dao

        messages = await messages_dao.get_user_messages(
            user_id=user_id,
            direction=direction,
            contact_id=contact_id,
            company_id=company_id,
            limit=limit,
            offset=offset
        )

        return {
            "messages": messages,
            "count": len(messages),
            "limit": limit,
            "offset": offset
        }

    async def get_conversation(
        self,
        user_id: str,
        contact_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all messages exchanged with a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            List of messages ordered by time
        """
        from melting.core.dao.messages_dao import messages_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await messages_dao.get_conversation_with_contact(
            user_id=user_id,
            contact_id=contact_id
        )

    async def list_messages_for_company(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        List messages for a company (for Messages tab).

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: Optional filter ('draft', 'sent', 'failed')
            limit: Maximum results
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
            offset=offset
        )

        return {
            "messages": messages,
            "count": len(messages),
            "limit": limit,
            "offset": offset
        }

    async def count_messages_for_company(
        self,
        user_id: str,
        company_id: str
    ) -> int:
        """Get count of messages for a company (lightweight query for badges)"""
        from melting.core.dao.messages_dao import messages_dao
        return await messages_dao.count_messages_by_company(user_id, company_id)

    # ============================================
    # DRAFT MANAGEMENT
    # ============================================

    async def create_or_update_draft(
        self,
        user_id: str,
        company_id: str,
        contact_id: str,
        subject: str,
        body: str,
        message_type: str,
        create_new: bool = False
    ) -> Dict[str, Any]:
        """
        Create a new draft or update existing draft for a contact.

        The LLM/agent generates the email content - this method just persists it.

        Upsert logic:
        - If create_new=False and existing draft exists: update it
        - If create_new=True or no existing draft: create new

        Args:
            user_id: User UUID
            company_id: Company UUID
            contact_id: Contact UUID
            subject: Email subject (generated by LLM)
            body: Email body text (generated by LLM)
            message_type: 'cold_outreach', 'followup', or 'thank_you'
            create_new: Force create new draft even if one exists

        Returns:
            {"draft": {...}, "action": "created" | "updated"}

        Raises:
            ValidationException: If contact has no email or Gmail not connected
            ResourceNotFoundException: If contact not found
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao

        # Get contact to get email and to_name
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if not contact.get("email"):
            raise ValidationException("Contact does not have an email address")

        to_email = contact["email"]
        to_name = f"{contact['first_name']} {contact['last_name']}".strip()  # DB NOT NULL

        # Get sender email
        from_email = await gmail_service.get_gmail_email(user_id)
        if not from_email:
            raise ValidationException("Gmail not connected. Please connect your Gmail account first.")

        # Check for existing draft (unless create_new is True)
        existing_draft = None
        if not create_new:
            existing_draft = await messages_dao.get_draft_for_contact(
                user_id=user_id,
                company_id=company_id,
                contact_id=contact_id
            )

        if existing_draft:
            # Update existing draft
            updated = await messages_dao.update_message_with_user_check(
                message_id=existing_draft["id"],
                user_id=user_id,
                data={
                    "subject": subject,
                    "body_text": body,
                    "message_type": message_type,
                    "to_name": to_name,
                    "to_email": to_email
                }
            )

            app_logger.info(
                f"Updated draft - user: {user_id}, draft_id: {existing_draft['id']}, "
                f"contact: {contact_id}"
            )

            return {
                "draft": updated,
                "action": "updated"
            }
        else:
            # Create new draft
            draft_data = {
                "user_id": user_id,
                "company_id": company_id,
                "contact_id": contact_id,
                "from_email": from_email,
                "to_email": to_email,
                "to_name": to_name,
                "subject": subject,
                "body_text": body,
                "direction": "sent",
                "status": "draft",
                "message_type": message_type
            }

            draft = await messages_dao.create_message(draft_data)

            app_logger.info(
                f"Created draft - user: {user_id}, draft_id: {draft['id']}, "
                f"contact: {contact_id}, type: {message_type}"
            )

            return {
                "draft": draft,
                "action": "created"
            }

    async def update_draft(
        self,
        user_id: str,
        message_id: str,
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update a draft message.

        Args:
            user_id: User UUID
            message_id: Message UUID
            data: Fields to update (subject, body_text, to_name, etc.)

        Returns:
            Updated message dict

        Raises:
            ResourceNotFoundException: If message not found or not owned by user
            ValidationException: If message is not a draft
        """
        from melting.core.dao.messages_dao import messages_dao

        # Get message with user check
        message = await messages_dao.get_by_id_and_user(message_id, user_id)
        if not message:
            raise ResourceNotFoundException("Message not found")

        if message["status"] != "draft":
            raise ValidationException("Only draft messages can be edited")

        # Update the draft
        updated = await messages_dao.update_message_with_user_check(
            message_id=message_id,
            user_id=user_id,
            data=data
        )

        if not updated:
            raise ResourceNotFoundException("Message not found")

        app_logger.info(f"Updated draft - user: {user_id}, message_id: {message_id}")

        return updated

    async def delete_draft(
        self,
        user_id: str,
        message_id: str
    ) -> bool:
        """
        Delete a draft message.

        Args:
            user_id: User UUID
            message_id: Message UUID

        Returns:
            True if deleted

        Raises:
            ResourceNotFoundException: If message not found
            ValidationException: If message is not a draft
        """
        from melting.core.dao.messages_dao import messages_dao

        # Get message with user check
        message = await messages_dao.get_by_id_and_user(message_id, user_id)
        if not message:
            raise ResourceNotFoundException("Message not found")

        if message["status"] != "draft":
            raise ValidationException("Only draft messages can be deleted")

        deleted = await messages_dao.delete_message_with_user_check(
            message_id=message_id,
            user_id=user_id
        )

        if not deleted:
            raise ResourceNotFoundException("Message not found")

        app_logger.info(f"Deleted draft - user: {user_id}, message_id: {message_id}")

        return True


# Singleton instance
message_manager = MessageManager()
