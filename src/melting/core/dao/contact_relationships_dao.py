"""Data Access Object for contact_relationships table.

Handles user-specific contact relationship metadata (notes, tags, how_we_met, etc.).
This is separate from sequence_enrollments which tracks outreach workflow state.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict


class ContactRelationshipsDAO(BaseDAO):
    """DAO for contact_relationships table - handles user-contact relationship metadata."""

    # ============================================
    # READ METHODS
    # ============================================

    async def get_by_user_and_contact(
        self, user_id: str, contact_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get relationship for a specific user-contact pair."""

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM contact_relationships
                WHERE user_id = $1 AND contact_id = $2
                """,
                user_id,
                contact_id,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch contact relationship")

    async def get_relationships_for_contacts(
        self, user_id: str, contact_ids: List[str]
    ) -> Dict[str, Dict[str, Any]]:
        """Get relationships for multiple contacts, keyed by contact_id."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM contact_relationships
                WHERE user_id = $1 AND contact_id = ANY($2)
                """,
                user_id,
                contact_ids,
            )
            # Use row_to_dict to convert UUIDs to strings, then key by contact_id
            result = {}
            for row in rows:
                data = row_to_dict(row)
                result[data["contact_id"]] = data
            return result

        return await self._execute_query(
            query, "Failed to fetch contact relationships"
        )

    async def get_starred_contacts(
        self, user_id: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get all starred contact relationships for a user."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM contact_relationships
                WHERE user_id = $1 AND is_starred = TRUE
                ORDER BY updated_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch starred contacts")

    async def get_referrers(
        self, user_id: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get contacts who can refer the user."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM contact_relationships
                WHERE user_id = $1 AND can_refer_me = TRUE
                ORDER BY updated_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch referrer contacts")

    async def get_by_tag(
        self, user_id: str, tag: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get contacts with a specific tag."""

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM contact_relationships
                WHERE user_id = $1 AND $2 = ANY(tags)
                ORDER BY updated_at DESC
                LIMIT $3
                """,
                user_id,
                tag,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts by tag")

    async def get_engaged_contacts_for_company(
        self, user_id: str, company_id: str
    ) -> List[Dict[str, Any]]:
        """Get all engaged contacts for a company with contact details.

        Returns contacts who have responded to outreach sequences.
        Includes relationship data (notes, tags, etc.), enrichment status,
        and last_message_direction to determine if user is awaiting response.
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    cr.*,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.title,
                    c.linkedin_url,
                    c.enriched_at,
                    (
                        SELECT em.direction
                        FROM email_messages em
                        WHERE em.user_id = cr.user_id
                          AND em.contact_id = cr.contact_id
                        ORDER BY COALESCE(em.sent_at, em.received_at, em.created_at) DESC
                        LIMIT 1
                    ) as last_message_direction
                FROM contact_relationships cr
                JOIN contacts c ON cr.contact_id = c.id
                WHERE cr.user_id = $1
                  AND c.company_id = $2
                  AND cr.is_engaged = TRUE
                ORDER BY cr.engaged_at DESC
                """,
                user_id,
                company_id,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(
            query, "Failed to fetch engaged contacts for company"
        )

    async def get_engaged_contacts_for_user(
        self, user_id: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get all engaged contacts across all companies for a user.

        Returns contacts with company info for dashboard display.
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    cr.*,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.title,
                    c.linkedin_url,
                    c.company_id,
                    co.name as company_name
                FROM contact_relationships cr
                JOIN contacts c ON cr.contact_id = c.id
                LEFT JOIN companies co ON c.company_id = co.id
                WHERE cr.user_id = $1 AND cr.is_engaged = TRUE
                ORDER BY cr.engaged_at DESC
                LIMIT $2
                """,
                user_id,
                limit,
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(
            query, "Failed to fetch engaged contacts for user"
        )

    # ============================================
    # CREATE/UPDATE METHODS
    # ============================================

    async def upsert(
        self,
        user_id: str,
        contact_id: str,
        notes: Optional[str] = None,
        tags: Optional[List[str]] = None,
        how_we_met: Optional[str] = None,
        can_refer_me: Optional[bool] = None,
        is_starred: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Create or update a contact relationship."""
        now = datetime.now(timezone.utc)

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contact_relationships
                    (user_id, contact_id, notes, tags, how_we_met, can_refer_me, is_starred, created_at, updated_at)
                VALUES ($1, $2, $3, COALESCE($4::text[], '{}'), $5, COALESCE($6, FALSE), COALESCE($7, FALSE), $8, $8)
                ON CONFLICT (user_id, contact_id) DO UPDATE SET
                    notes = COALESCE($3, contact_relationships.notes),
                    tags = COALESCE($4::text[], contact_relationships.tags),
                    how_we_met = COALESCE($5, contact_relationships.how_we_met),
                    can_refer_me = COALESCE($6, contact_relationships.can_refer_me),
                    is_starred = COALESCE($7, contact_relationships.is_starred),
                    updated_at = $8
                RETURNING *
                """,
                user_id,
                contact_id,
                notes,
                tags,
                how_we_met,
                can_refer_me,
                is_starred,
                now,
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to upsert contact relationship")

    async def update_notes(
        self, user_id: str, contact_id: str, notes: Optional[str]
    ) -> Dict[str, Any]:
        """Update just the notes field."""
        return await self.upsert(user_id, contact_id, notes=notes)

    async def set_engaged(
        self, user_id: str, contact_id: str, is_engaged: bool
    ) -> Dict[str, Any]:
        """Set engaged status for a contact relationship.

        When is_engaged=True, also sets engaged_at to current time if not already set.
        When is_engaged=False, clears engaged_at.
        """
        now = datetime.now(timezone.utc)

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contact_relationships
                    (user_id, contact_id, is_engaged, engaged_at, created_at, updated_at)
                VALUES ($1, $2, $3, CASE WHEN $3 THEN $4 ELSE NULL END, $4, $4)
                ON CONFLICT (user_id, contact_id) DO UPDATE SET
                    is_engaged = $3,
                    engaged_at = CASE
                        WHEN $3 AND contact_relationships.engaged_at IS NULL THEN $4
                        WHEN $3 THEN contact_relationships.engaged_at
                        ELSE NULL
                    END,
                    updated_at = $4
                RETURNING *
                """,
                user_id,
                contact_id,
                is_engaged,
                now,
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to set engaged status")

    async def toggle_starred(self, user_id: str, contact_id: str) -> Dict[str, Any]:
        """Toggle the is_starred field."""
        now = datetime.now(timezone.utc)

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contact_relationships
                    (user_id, contact_id, is_starred, created_at, updated_at)
                VALUES ($1, $2, TRUE, $3, $3)
                ON CONFLICT (user_id, contact_id) DO UPDATE SET
                    is_starred = NOT contact_relationships.is_starred,
                    updated_at = $3
                RETURNING *
                """,
                user_id,
                contact_id,
                now,
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to toggle starred status")

    async def add_tag(
        self, user_id: str, contact_id: str, tag: str
    ) -> Dict[str, Any]:
        """Add a tag to a contact relationship."""
        now = datetime.now(timezone.utc)

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contact_relationships
                    (user_id, contact_id, tags, created_at, updated_at)
                VALUES ($1, $2, ARRAY[$3], $4, $4)
                ON CONFLICT (user_id, contact_id) DO UPDATE SET
                    tags = array_append(
                        array_remove(contact_relationships.tags, $3),
                        $3
                    ),
                    updated_at = $4
                RETURNING *
                """,
                user_id,
                contact_id,
                tag,
                now,
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to add tag")

    async def remove_tag(
        self, user_id: str, contact_id: str, tag: str
    ) -> Optional[Dict[str, Any]]:
        """Remove a tag from a contact relationship."""
        now = datetime.now(timezone.utc)

        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE contact_relationships
                SET tags = array_remove(tags, $3), updated_at = $4
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id,
                contact_id,
                tag,
                now,
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to remove tag")

    # ============================================
    # DELETE METHODS
    # ============================================

    async def delete(self, user_id: str, contact_id: str) -> bool:
        """Delete a contact relationship."""

        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM contact_relationships
                WHERE user_id = $1 AND contact_id = $2
                """,
                user_id,
                contact_id,
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete contact relationship")


# Singleton instance
contact_relationships_dao = ContactRelationshipsDAO()
