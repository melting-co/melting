"""Messages repository - CRUD operations for message entities"""

from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


class MessageRepository:
    """Repository for message entity CRUD operations.

    Contains:
    - Read operations (get, list, search)
    - Basic message record creation

    Does NOT contain:
    - Email sending (Gmail API calls)
    - Draft management workflows
    - Template rendering
    - Contact/company status updates
    """

    async def get(self, user_id: str, message_id: str) -> Dict[str, Any]:
        """
        Get a message by ID.

        Args:
            user_id: User UUID (for authorization)
            message_id: Message UUID

        Returns:
            Message dict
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

    async def list_by_user(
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

    async def list_by_company(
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

    async def count_by_company(self, user_id: str, company_id: str) -> int:
        """
        Get count of messages for a company (lightweight query for badges).

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            Message count
        """
        from melting.core.dao.messages_dao import messages_dao
        return await messages_dao.count_messages_by_company(user_id, company_id)

    async def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a message record.

        This is a low-level method for creating message records.
        For sending emails, use outreach/email_service.

        Args:
            data: Message data with required fields:
                - user_id
                - to_email
                - subject
                - body_text
                - direction ('sent' or 'received')
                - status ('draft', 'sent', 'failed')

        Returns:
            Created message dict
        """
        from melting.core.dao.messages_dao import messages_dao
        return await messages_dao.create_message(data)

    async def update(
        self,
        message_id: str,
        user_id: str,
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update a message record.

        Args:
            message_id: Message UUID
            user_id: User UUID (for authorization)
            data: Fields to update

        Returns:
            Updated message dict
        """
        from melting.core.dao.messages_dao import messages_dao

        updated = await messages_dao.update_message_with_user_check(
            message_id=message_id,
            user_id=user_id,
            data=data
        )

        if not updated:
            raise ResourceNotFoundException("Message not found")

        return updated

    async def delete(self, message_id: str, user_id: str) -> bool:
        """
        Delete a message.

        Args:
            message_id: Message UUID
            user_id: User UUID (for authorization)

        Returns:
            True if deleted
        """
        from melting.core.dao.messages_dao import messages_dao

        deleted = await messages_dao.delete_message_with_user_check(
            message_id=message_id,
            user_id=user_id
        )

        if not deleted:
            raise ResourceNotFoundException("Message not found")

        return True


# Singleton instance
message_repository = MessageRepository()


def get_message_repository() -> MessageRepository:
    """Get the message repository singleton"""
    return message_repository
