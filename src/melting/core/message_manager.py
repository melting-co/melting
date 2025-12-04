"""Business logic for email messaging"""

import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from melting.core.common.encryption import decrypt_token, encrypt_token
from melting.core.common.logging import app_logger
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.usage_tracking.gmail_usage_tracker import gmail_usage_tracker


class MessageManager:
    """Manager for email messaging business logic"""

    # ============================================
    # TOKEN MANAGEMENT
    # ============================================

    async def _get_valid_access_token(self, user_id: str) -> str:
        """
        Get a valid Gmail access token, refreshing if needed.

        Args:
            user_id: User UUID

        Returns:
            Valid access token string

        Raises:
            ValidationException: If Gmail not connected
            SystemOperationException: If refresh fails
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.users_dao import users_dao

        credentials = await users_dao.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException("Gmail not connected. Please connect your Gmail account first.")

        expires_at = credentials["expires_at"]
        now = datetime.now()

        # Check if token is expired or expiring within 5 minutes
        if expires_at and expires_at > now + timedelta(minutes=5):
            # Token is still valid
            return decrypt_token(credentials["access_token_encrypted"])

        # Token needs refresh
        app_logger.info(f"Refreshing Gmail access token for user: {user_id}")

        refresh_token = decrypt_token(credentials["refresh_token_encrypted"])
        new_tokens = await gmail_client.refresh_access_token(refresh_token)

        # Store refreshed token
        new_access_token_encrypted = encrypt_token(new_tokens["access_token"])
        await users_dao.update_gmail_access_token(
            user_id=user_id,
            access_token_encrypted=new_access_token_encrypted,
            expires_at=new_tokens["expires_at"]
        )

        return new_tokens["access_token"]

    async def get_gmail_email(self, user_id: str) -> Optional[str]:
        """
        Get the connected Gmail email address for a user.

        Args:
            user_id: User UUID

        Returns:
            Gmail email or None if not connected
        """
        from melting.core.dao.users_dao import users_dao

        credentials = await users_dao.get_gmail_credentials(user_id)
        return credentials["gmail_email"] if credentials else None

    # ============================================
    # TEMPLATE METHODS
    # ============================================

    async def get_templates(
        self,
        category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get available email templates.

        Args:
            category: Optional category filter ('outreach', 'followup', 'thank_you')

        Returns:
            List of template dicts
        """
        from melting.core.dao.templates_dao import templates_dao

        return await templates_dao.get_all_templates(category)

    async def get_template(self, template_id: str) -> Dict[str, Any]:
        """
        Get a specific template by ID.

        Args:
            template_id: Template ID (e.g., 'cold_outreach')

        Returns:
            Template dict

        Raises:
            ResourceNotFoundException: If template not found
        """
        from melting.core.dao.templates_dao import templates_dao

        if not template_id or not template_id.strip():
            raise ValidationException("Template ID is required")

        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException(f"Template '{template_id}' not found")

        return template

    async def render_template(
        self,
        template_id: str,
        user_id: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Render a template with variable substitution.

        Variables supported:
        - {{user.name}}: Current user's username
        - {{contact.first_name}}: Contact's first name
        - {{contact.last_name}}: Contact's last name
        - {{contact.name}}: Contact's full name
        - {{company.name}}: Company name

        Args:
            template_id: Template ID
            user_id: User UUID
            contact_id: Optional contact UUID for contact variables
            company_id: Optional company UUID for company variables

        Returns:
            {"subject": "...", "body": "..."}

        Raises:
            ValidationException: If required variables missing
            ResourceNotFoundException: If template/contact/company not found
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.templates_dao import templates_dao
        from melting.core.dao.users_dao import users_dao

        # Get template
        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException(f"Template '{template_id}' not found")

        # Build variables dict
        variables = {}

        # Get user info
        user = await users_dao.get_by_id(user_id)
        if user:
            variables["user.name"] = user.username

        # Get contact info if provided
        if contact_id:
            contact = await contacts_dao.get_by_id(contact_id)
            if contact:
                variables["contact.first_name"] = contact["first_name"]  # DB NOT NULL
                variables["contact.last_name"] = contact["last_name"]  # DB NOT NULL
                variables["contact.name"] = f"{contact['first_name']} {contact['last_name']}".strip()

                # If no company_id provided, try to get from contact
                if not company_id and contact.get("company_id"):
                    company_id = contact["company_id"]

        # Get company info if provided or derived from contact
        if company_id:
            company = await companies_dao.get_by_id(company_id)
            if company:
                variables["company.name"] = company.name

        # Render subject and body
        subject = self._substitute_variables(template["subject_template"], variables)
        body = self._substitute_variables(template["body_template"], variables)

        return {
            "subject": subject,
            "body": body,
            "template_id": template_id
        }

    def _substitute_variables(self, text: str, variables: Dict[str, str]) -> str:
        """
        Substitute {{variable}} placeholders in text.

        Args:
            text: Template text with {{variable}} placeholders
            variables: Dict of variable name -> value

        Returns:
            Text with variables substituted
        """
        def replace(match):
            var_name = match.group(1)
            return variables.get(var_name, match.group(0))  # noqa: ignore principle linter - keep placeholder if variable missing

        # Match {{variable.name}} pattern
        return re.sub(r'\{\{(\w+\.\w+)\}\}', replace, text)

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
        from melting.connectors.gmail_client import gmail_client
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
        access_token = await self._get_valid_access_token(user_id)

        # Get sender email
        from_email = await self.get_gmail_email(user_id)
        if not from_email:
            raise ValidationException("Gmail not connected")

        # Send via Gmail API
        gmail_result = await gmail_client.send_email(
            access_token=access_token,
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=from_email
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
            from melting.core.dao.user_relations_dao import user_relations_dao
            from melting.core.tracking_manager import tracking_manager

            await user_relations_dao.update_contact_tracking(
                user_id=user_id,
                contact_id=contact_id,
                status="outreach_sent"
            )

            if company_id:
                await tracking_manager.maybe_advance_company_status(user_id, company_id)

        return message

    async def send_draft(
        self,
        user_id: str,
        message_id: str
    ) -> Dict[str, Any]:
        """
        Send a draft message via Gmail.

        Args:
            user_id: User UUID
            message_id: Draft message UUID

        Returns:
            Sent message record

        Raises:
            ResourceNotFoundException: If draft not found
            ValidationException: If message is not a draft or Gmail not connected
        """
        from melting.core.dao.messages_dao import messages_dao

        if not message_id or not message_id.strip():
            raise ValidationException("Message ID is required")

        draft = await messages_dao.get_by_id_and_user(message_id, user_id)
        if not draft:
            raise ResourceNotFoundException("Draft not found")

        if draft["status"] != "draft":
            raise ValidationException("Message is not a draft")

        return await self.send_email(
            user_id=user_id,
            to_email=draft["to_email"],
            subject=draft["subject"],
            body=draft["body_text"],
            contact_id=draft.get("contact_id"),
            company_id=draft.get("company_id"),
            template_id=draft.get("template_id"),
            draft_id=message_id
        )

    async def send_template_email(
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
        rendered = await self.render_template(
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

    # ============================================
    # REPLY DETECTION
    # ============================================

    async def check_for_replies(self, user_id: str) -> Dict[str, Any]:
        """
        Check Gmail for replies from contacts.

        Queries Gmail for incoming messages from contacts the user has
        emailed, and creates message records for any new replies.

        Args:
            user_id: User UUID

        Returns:
            {
                "new_replies": N,
                "contacts_responded": N,
                "messages": [...]
            }

        Raises:
            ValidationException: If Gmail not connected
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao

        # Get valid access token
        access_token = await self._get_valid_access_token(user_id)
        user_email = await self.get_gmail_email(user_id)

        # Get all contacts the user has emailed
        sent_messages = await messages_dao.get_user_messages(
            user_id=user_id,
            direction="sent"
        )

        # Build set of contact emails we've emailed
        contact_emails = set()
        contact_email_to_id = {}

        for msg in sent_messages:
            to_email = msg.get("to_email")
            contact_id = msg.get("contact_id")
            if to_email and contact_id:
                contact_emails.add(to_email.lower())
                contact_email_to_id[to_email.lower()] = contact_id

        if not contact_emails:
            app_logger.info(f"No outbound emails found for user {user_id}")
            return {
                "new_replies": 0,
                "contacts_responded": 0,
                "messages": []
            }

        # Build Gmail query: from any of these contacts, to me
        # Gmail query format: from:(email1 OR email2) to:me
        email_list = " OR ".join(contact_emails)
        query = f"from:({email_list}) to:{user_email}"

        app_logger.info(f"Checking for replies - user: {user_id}, contacts: {len(contact_emails)}")

        # Query Gmail for messages
        gmail_messages = await gmail_client.list_messages(
            access_token=access_token,
            query=query,
            max_results=100
        )

        # Track list_messages API call
        await gmail_usage_tracker.track_usage(
            operation_type="list_messages",
            units_used=1,
            user_id=user_id,
            resource_type="email",
            metadata={"query": query, "max_results": 100, "results_count": len(gmail_messages)}
        )

        new_replies = []
        contacts_responded = set()

        for gmail_msg_meta in gmail_messages:
            gmail_message_id = gmail_msg_meta["id"]

            # Check if we already have this message
            existing = await messages_dao.get_by_gmail_message_id(gmail_message_id)
            if existing:
                continue

            # Fetch full message content
            gmail_message = await gmail_client.get_message(
                access_token=access_token,
                message_id=gmail_message_id
            )

            # Track get_message API call
            await gmail_usage_tracker.track_usage(
                operation_type="get_message",
                units_used=1,
                user_id=user_id,
                resource_type="email",
                resource_id=gmail_message_id
            )

            # Process the incoming message
            message = await self._process_incoming_message(
                user_id=user_id,
                user_email=user_email,
                gmail_message=gmail_message,
                contact_email_to_id=contact_email_to_id
            )

            if message:
                new_replies.append(message)
                if message.get("contact_id"):
                    contacts_responded.add(message["contact_id"])

        # Update contact statuses to 'responded' and trigger company tracking
        if contacts_responded:
            from melting.core.dao.contacts_dao import contacts_dao
            from melting.core.dao.user_relations_dao import user_relations_dao
            from melting.core.tracking_manager import tracking_manager

            for contact_id in contacts_responded:
                await user_relations_dao.update_contact_tracking(
                    user_id=user_id,
                    contact_id=contact_id,
                    status="responded"
                )

                # Trigger company status auto-update
                contact = await contacts_dao.get_by_id(contact_id)
                if contact and contact.get("company_id"):
                    await tracking_manager.maybe_advance_company_status(
                        user_id, contact["company_id"]
                    )

        app_logger.info(
            f"Reply check complete - user: {user_id}, "
            f"new_replies: {len(new_replies)}, contacts_responded: {len(contacts_responded)}"
        )

        return {
            "new_replies": len(new_replies),
            "contacts_responded": len(contacts_responded),
            "messages": new_replies
        }

    async def _process_incoming_message(
        self,
        user_id: str,
        user_email: str,
        gmail_message: Dict[str, Any],
        contact_email_to_id: Dict[str, str]
    ) -> Optional[Dict[str, Any]]:
        """
        Process an incoming Gmail message and create a message record.

        Args:
            user_id: User UUID
            user_email: User's Gmail address
            gmail_message: Full Gmail message response
            contact_email_to_id: Mapping of email -> contact_id

        Returns:
            Created message record or None if processing failed
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao

        try:
            # Parse message headers
            headers = gmail_client.parse_message_headers(gmail_message)
            body = gmail_client.parse_message_body(gmail_message)

            from_email = headers.get("from", "")  # noqa: ignore principle linter - external Gmail API data
            # Extract email from "Name <email@example.com>" format
            if "<" in from_email and ">" in from_email:
                from_email = from_email.split("<")[1].split(">")[0]
            from_email = from_email.lower().strip()

            # Find matching contact
            contact_id = contact_email_to_id.get(from_email)

            # Get company_id from contact if available
            company_id = None
            if contact_id:
                contact = await contacts_dao.get_by_id(contact_id)
                if contact:
                    company_id = contact.get("company_id")

            # Parse received timestamp from Gmail internal date (milliseconds)
            received_at = None
            internal_date = gmail_message.get("internalDate")
            if internal_date:
                received_at = datetime.fromtimestamp(int(internal_date) / 1000)

            # Create message record
            message_data = {
                "user_id": user_id,
                "contact_id": contact_id,
                "company_id": company_id,
                "from_email": from_email,
                "to_email": user_email,
                "subject": headers.get("subject", ""),  # noqa: ignore principle linter - external Gmail API data
                "body_text": body,
                "gmail_message_id": gmail_message.get("id"),
                "gmail_thread_id": gmail_message.get("threadId"),
                "direction": "received",
                "status": "received",
                "received_at": received_at
            }

            message = await messages_dao.create_message(message_data)

            app_logger.info(
                f"Processed incoming message - from: {from_email}, "
                f"contact_id: {contact_id}, message_id: {message['id']}"
            )

            return message

        except Exception as e:
            app_logger.error(f"Failed to process incoming message: {e}")
            return None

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
        from_email = await self.get_gmail_email(user_id)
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
