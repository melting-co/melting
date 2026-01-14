"""Manager for user<>contact relationship operations.

Handles user-specific data about contacts:
- Notes and tags
- How they met
- Starred status
- Referral capability
"""

from typing import Any, Dict, List, Optional

from melting.core.dao.contact_relationships_dao import contact_relationships_dao


class ContactRelationshipManager:
    """Manages user<>contact relationship data."""

    async def get_contact_relationship(
        self,
        user_id: str,
        contact_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Get user's relationship data for a contact."""
        return await contact_relationships_dao.get_by_user_and_contact(
            user_id, contact_id
        )

    async def update_contact_relationship(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
        tags: Optional[List[str]] = None,
        how_we_met: Optional[str] = None,
        can_refer_me: Optional[bool] = None,
        is_starred: Optional[bool] = None,
        is_engaged: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Update user's relationship data for a contact.

        Note: is_engaged is typically set automatically when contact responds
        to outreach, but can be manually toggled by user if needed.
        """
        # Handle is_engaged separately since it needs special logic
        if is_engaged is not None:
            await contact_relationships_dao.set_engaged(user_id, contact_id, is_engaged)

        return await contact_relationships_dao.upsert(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
            tags=tags,
            how_we_met=how_we_met,
            can_refer_me=can_refer_me,
            is_starred=is_starred,
        )

    async def toggle_contact_starred(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """Toggle starred status for a contact."""
        return await contact_relationships_dao.toggle_starred(user_id, contact_id)

    async def toggle_contact_engaged(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """Toggle engaged status for a contact.

        Engaged status is typically set automatically when a contact responds
        to an outreach sequence, but can be manually toggled by user.
        """
        # Get current state
        current = await contact_relationships_dao.get_by_user_and_contact(
            user_id, contact_id
        )
        is_engaged = not (current.get("is_engaged", False) if current else False)
        return await contact_relationships_dao.set_engaged(user_id, contact_id, is_engaged)

    async def get_engaged_contacts_for_company(
        self,
        user_id: str,
        company_id: str,
    ) -> List[Dict[str, Any]]:
        """Get all engaged contacts for a company.

        Returns contacts who have responded to outreach sequences.
        """
        return await contact_relationships_dao.get_engaged_contacts_for_company(
            user_id, company_id
        )

    async def get_engaged_contacts_for_user(
        self,
        user_id: str,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get all engaged contacts across all companies for a user.

        Returns contacts with company info for dashboard display.
        """
        return await contact_relationships_dao.get_engaged_contacts_for_user(
            user_id, limit
        )


# Singleton instance
contact_relationship_manager = ContactRelationshipManager()
