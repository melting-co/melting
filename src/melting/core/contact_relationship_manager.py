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
    ) -> Dict[str, Any]:
        """Update user's relationship data for a contact."""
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


# Singleton instance
contact_relationship_manager = ContactRelationshipManager()
