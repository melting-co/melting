"""
Message manager - per-company message operations.

Consolidates per-company messaging including:
- Message retrieval for a company
- Email sending through contacts
- Draft management
- Gmail integration
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from melting.connectors.gcs_client import gcs_client
from melting.connectors.gmail_client import gmail_client
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger
from melting.core.usage_tracking.gmail_usage_tracker import gmail_usage_tracker
from melting.core.users.user_manager import user_manager

# Attachment validation constants
MAX_LINKS = 5
MAX_URL_LENGTH = 2048
MAX_LABEL_LENGTH = 100


class MessageManager:
    """
    Per-company message manager.

    Responsibilities:
    - Get messages for a company (drafts, sent, received)
    - Send messages to contacts at a company
    - Create and manage draft messages
    """

    # =========================================================================
    # MESSAGES
    # =========================================================================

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
        if not message or message.user_id != user_id:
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
        Send an email to a contact via Gmail.

        This is the single entry point for all email sending. Handles:
        1. Contact lookup and validation
        2. Gmail send (via gmail_client)
        3. Message record creation (or draft update)
        4. Contact tracking status update
        5. Mark received message as handled (for replies)

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body
            company_id: Optional company UUID (will use contact's company if not provided)
            template_id: Optional template ID used
            draft_id: Optional draft message ID - if provided, updates draft to sent
            gmail_thread_id: Optional Gmail thread ID - if provided, sends as reply in thread
            received_message_id: Optional received message ID - marks as handled after send

        Returns:
            Sent message record

        Raises:
            ValidationException: If Gmail not connected or invalid input
            ResourceNotFoundException: If contact or draft not found
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao

        # Get and validate contact
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        to_email = contact.get("email")
        if not to_email:
            raise ValidationException("Contact does not have an email address")

        # Get company_id from contact if not provided
        if not company_id:
            company_id = contact.get("company_id")

        # Validate inputs
        if not subject or not subject.strip():
            raise ValidationException("Subject is required")

        if not body or not body.strip():
            raise ValidationException("Email body is required")

        # If draft_id provided, validate it exists and is a draft
        draft = None
        if draft_id:
            draft = await messages_dao.get_by_id_and_user(draft_id, user_id)
            if not draft:
                raise ResourceNotFoundException("Draft not found")
            if draft.status != "draft":
                raise ValidationException("Message is not a draft")

        # Get valid credentials from UserManager - raises ValidationException if not connected
        access_token, from_email = await user_manager.get_valid_gmail_credentials(user_id)

        # Process attachments if present (from draft)
        gmail_attachments = None
        final_body = body

        if draft and draft.attachments:
            attachments = draft.attachments

            # Append links to body if present
            if attachments.get("links"):
                links_text = self._format_links_for_body(attachments["links"])
                final_body = body + links_text

            # Fetch resume for attachment if present
            if attachments.get("resume"):
                resume_attachment = await self._fetch_resume_for_attachment(
                    attachments["resume"]
                )
                gmail_attachments = [resume_attachment]

        # Send via Gmail API directly
        gmail_result = await gmail_client.send_email(
            access_token=access_token,
            from_email=from_email,
            to_email=to_email,
            subject=subject,
            body=final_body,
            thread_id=gmail_thread_id,
            attachments=gmail_attachments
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
            f"message_id: {message.id}"
        )

        # Mark received message as handled (for reply flow)
        if received_message_id:
            await messages_dao.mark_as_handled(received_message_id, user_id)
            app_logger.info(f"Marked received message as handled: {received_message_id}")

        # If contact is enrolled in a sequence, advance the enrollment
        if company_id and contact_id:
            from melting.core.outreach.sequence_manager import sequence_manager
            await sequence_manager.advance_enrollment_after_external_send(
                user_id=user_id,
                company_id=company_id,
                contact_id=contact_id,
                subject=subject,
            )

        return message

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
            ValidationException: If message is not a draft or missing contact
        """
        # Get and validate draft
        draft = await self.get_message(user_id, message_id)

        if draft.status != "draft":
            raise ValidationException("Message is not a draft")

        if not draft.contact_id:
            raise ValidationException("Draft is missing contact_id")

        # Send using merged send_message method
        return await self.send_message(
            user_id=user_id,
            contact_id=draft.contact_id,
            subject=draft.subject,
            body=draft.body_text,
            company_id=draft.company_id,
            template_id=draft.template_id,
            draft_id=message_id,
        )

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
        create_new: bool = False,
        include_resume: bool = False,
        links: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new draft or update existing draft for a contact.

        Upsert logic:
        - If create_new=False and existing draft exists: update it
        - If create_new=True or no existing draft: create new

        Args:
            user_id: User UUID
            company_id: Company UUID
            contact_id: Contact UUID
            subject: Email subject
            body: Email body text
            message_type: 'cold_outreach', 'followup', or 'thank_you'
            create_new: Force create new draft even if one exists
            include_resume: Whether to attach user's resume when sending
            links: List of links to append to email [{"url": "...", "label": "..."}]

        Returns:
            {"draft": {...}, "action": "created" | "updated"}

        Raises:
            ValidationException: If contact has no email, Gmail not connected,
                                resume requested but not uploaded, or invalid links
            ResourceNotFoundException: If contact not found
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao
        from melting.core.dao.users_dao import users_dao

        # Get contact to get email and to_name
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if not contact.get("email"):
            raise ValidationException("Contact does not have an email address")

        to_email = contact["email"]
        to_name = f"{contact['first_name']} {contact['last_name']}".strip()

        # Get sender email
        credentials = await user_manager.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException("Gmail not connected. Please connect your Gmail account first.")
        from_email = credentials["gmail_email"]

        # Build attachments metadata
        attachments = None
        if include_resume or links:
            attachments = {}

            # Validate and store resume metadata if requested
            if include_resume:
                resume_meta = await users_dao.get_resume_metadata(user_id)
                if not resume_meta or not resume_meta.get("resume_gcs_key"):
                    raise ValidationException(
                        "Cannot include resume - no resume has been uploaded. "
                        "Please upload your resume in Settings first."
                    )
                attachments["resume"] = {
                    "gcs_key": resume_meta["resume_gcs_key"],
                    "gcs_bucket": resume_meta["resume_gcs_bucket"],
                    "filename": resume_meta["resume_filename"],
                    "size_bytes": resume_meta["resume_size_bytes"],
                }

            # Validate and store links if provided
            if links:
                self._validate_links(links)
                attachments["links"] = links

        # Check for existing draft (unless create_new is True)
        existing_draft = None
        if not create_new:
            existing_draft = await messages_dao.get_draft_for_contact(
                user_id=user_id,
                company_id=company_id,
                contact_id=contact_id
            )

        if existing_draft:
            # Update existing draft (existing_draft is a Message model, use dot notation)
            update_data = {
                "subject": subject,
                "body_text": body,
                "message_type": message_type,
                "to_name": to_name,
                "to_email": to_email,
            }
            # Always update attachments (even to None to clear them)
            update_data["attachments"] = attachments

            updated = await messages_dao.update_message_with_user_check(
                message_id=existing_draft.id,
                user_id=user_id,
                data=update_data
            )

            app_logger.info(
                f"Updated draft - user: {user_id}, draft_id: {existing_draft.id}, "
                f"contact: {contact_id}, has_attachments: {attachments is not None}"
            )

            return {
                "draft": updated.model_dump(),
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
                "message_type": message_type,
                "attachments": attachments,
            }

            draft = await messages_dao.create_message(draft_data)

            app_logger.info(
                f"Created draft - user: {user_id}, draft_id: {draft.id}, "
                f"contact: {contact_id}, type: {message_type}, "
                f"has_attachments: {attachments is not None}"
            )

            return {
                "draft": draft.model_dump(),
                "action": "created"
            }

    async def update_draft(
        self, user_id: str, message_id: str, data: Dict[str, Any]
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

        if message.status != "draft":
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

    async def delete_draft(self, user_id: str, message_id: str) -> bool:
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

        if message.status != "draft":
            raise ValidationException("Only draft messages can be deleted")

        deleted = await messages_dao.delete_message_with_user_check(
            message_id=message_id,
            user_id=user_id
        )

        if not deleted:
            raise ResourceNotFoundException("Message not found")

        app_logger.info(f"Deleted draft - user: {user_id}, message_id: {message_id}")

        return True

    async def get_draft_for_contact(
        self,
        user_id: str,
        company_id: str,
        contact_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Get existing draft for a contact.

        Args:
            user_id: User UUID
            company_id: Company UUID
            contact_id: Contact UUID

        Returns:
            Draft message dict if exists, None otherwise
        """
        from melting.core.dao.messages_dao import messages_dao

        draft = await messages_dao.get_draft_for_contact(
            user_id=user_id,
            company_id=company_id,
            contact_id=contact_id,
        )

        if draft:
            return draft.model_dump()
        return None

    # =========================================================================
    # ATTACHMENT HELPERS
    # =========================================================================

    def _validate_links(self, links: List[Dict[str, str]]) -> None:
        """
        Validate link attachments.

        Args:
            links: List of link dicts with url and label

        Raises:
            ValidationException: If links are invalid
        """
        if len(links) > MAX_LINKS:
            raise ValidationException(f"Maximum {MAX_LINKS} links allowed")

        for link in links:
            url = link.get("url", "")
            label = link.get("label", "")

            if not url:
                raise ValidationException("Link URL is required")

            if len(url) > MAX_URL_LENGTH:
                raise ValidationException(f"Link URL exceeds maximum length of {MAX_URL_LENGTH}")

            if len(label) > MAX_LABEL_LENGTH:
                raise ValidationException(f"Link label exceeds maximum length of {MAX_LABEL_LENGTH}")

            # Validate URL format
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                raise ValidationException(f"Invalid URL format: {url}")
            if parsed.scheme not in ("http", "https"):
                raise ValidationException(f"URL must use http or https: {url}")

    def _format_links_for_body(self, links: List[Dict[str, str]]) -> str:
        """
        Format links as text to append to email body.

        Args:
            links: List of link dicts with url and label

        Returns:
            Formatted string to append to email body
        """
        if not links:
            return ""

        lines = ["\n\n---"]
        for link in links:
            label = link.get("label", link["url"])
            url = link["url"]
            lines.append(f"{label}: {url}")

        return "\n".join(lines)

    async def _fetch_resume_for_attachment(
        self, resume_meta: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Fetch resume from GCS for email attachment.

        Args:
            resume_meta: Resume metadata with gcs_key, filename, etc.

        Returns:
            Attachment dict ready for Gmail: {filename, data, content_type}

        Raises:
            ValidationException: If resume cannot be fetched
        """
        try:
            gcs_key = resume_meta["gcs_key"]
            filename = resume_meta["filename"]

            # Download resume bytes from GCS
            resume_bytes = await gcs_client.download_blob(gcs_key)

            # Determine content type from filename
            if filename.lower().endswith(".pdf"):
                content_type = "application/pdf"
            elif filename.lower().endswith(".docx"):
                content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            elif filename.lower().endswith(".doc"):
                content_type = "application/msword"
            else:
                content_type = "application/octet-stream"

            return {
                "filename": filename,
                "data": resume_bytes,
                "content_type": content_type,
            }

        except Exception as e:
            app_logger.error(f"Failed to fetch resume for attachment: {e}")
            raise ValidationException("Failed to attach resume. Please try again.")


# Singleton instance
message_manager = MessageManager()


def get_message_manager() -> MessageManager:
    """Get the message manager singleton."""
    return message_manager
