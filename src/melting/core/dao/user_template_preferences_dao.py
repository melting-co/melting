"""Data Access Object for user_template_preferences table"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.common.jsonb_utils import row_to_dict
from melting.core.dao.base_dao import BaseDAO


class UserTemplatePreferencesDAO(BaseDAO):
    """DAO for user_template_preferences table - handles favorites and hidden templates"""

    async def get_preference(
        self,
        user_id: str,
        template_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get user's preference for a specific template.

        Args:
            user_id: User UUID
            template_id: Template ID

        Returns:
            Preference dict or None if not set
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT user_id, template_id, is_favorite, is_hidden, created_at, updated_at
                FROM user_template_preferences
                WHERE user_id = $1 AND template_id = $2
                """,
                user_id, template_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch template preference")

    async def upsert_preference(
        self,
        user_id: str,
        template_id: str,
        is_favorite: Optional[bool] = None,
        is_hidden: Optional[bool] = None
    ) -> Dict[str, Any]:
        """
        Create or update user's preference for a template.

        Args:
            user_id: User UUID
            template_id: Template ID
            is_favorite: Optional favorite status
            is_hidden: Optional hidden status

        Returns:
            Updated preference dict
        """
        now = datetime.now()

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_template_preferences (user_id, template_id, is_favorite, is_hidden, created_at, updated_at)
                VALUES ($1, $2, COALESCE($3, FALSE), COALESCE($4, FALSE), $5, $5)
                ON CONFLICT (user_id, template_id) DO UPDATE SET
                    is_favorite = COALESCE($3, user_template_preferences.is_favorite),
                    is_hidden = COALESCE($4, user_template_preferences.is_hidden),
                    updated_at = $5
                RETURNING user_id, template_id, is_favorite, is_hidden, created_at, updated_at
                """,
                user_id, template_id, is_favorite, is_hidden, now
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to update template preference")

    async def toggle_favorite(
        self,
        user_id: str,
        template_id: str
    ) -> Dict[str, Any]:
        """
        Toggle favorite status for a template.

        Args:
            user_id: User UUID
            template_id: Template ID

        Returns:
            Updated preference dict with new is_favorite value
        """
        now = datetime.now()

        async def query(conn):
            # Use INSERT ON CONFLICT to toggle - if exists, flip is_favorite; if not, set to TRUE
            row = await conn.fetchrow(
                """
                INSERT INTO user_template_preferences (user_id, template_id, is_favorite, is_hidden, created_at, updated_at)
                VALUES ($1, $2, TRUE, FALSE, $3, $3)
                ON CONFLICT (user_id, template_id) DO UPDATE SET
                    is_favorite = NOT user_template_preferences.is_favorite,
                    updated_at = $3
                RETURNING user_id, template_id, is_favorite, is_hidden, created_at, updated_at
                """,
                user_id, template_id, now
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to toggle favorite")

    async def set_hidden(
        self,
        user_id: str,
        template_id: str,
        is_hidden: bool = True
    ) -> Dict[str, Any]:
        """
        Set hidden status for a template (typically for hiding system templates).

        Args:
            user_id: User UUID
            template_id: Template ID
            is_hidden: Hidden status (default True)

        Returns:
            Updated preference dict
        """
        now = datetime.now()

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_template_preferences (user_id, template_id, is_favorite, is_hidden, created_at, updated_at)
                VALUES ($1, $2, FALSE, $3, $4, $4)
                ON CONFLICT (user_id, template_id) DO UPDATE SET
                    is_hidden = $3,
                    updated_at = $4
                RETURNING user_id, template_id, is_favorite, is_hidden, created_at, updated_at
                """,
                user_id, template_id, is_hidden, now
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to set hidden status")

    async def get_user_favorites(self, user_id: str) -> List[str]:
        """
        Get list of template IDs that user has favorited.

        Args:
            user_id: User UUID

        Returns:
            List of template IDs
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT template_id
                FROM user_template_preferences
                WHERE user_id = $1 AND is_favorite = TRUE
                """,
                user_id
            )
            return [row["template_id"] for row in rows]

        return await self._execute_query(query, "Failed to fetch favorites")

    async def get_user_hidden(self, user_id: str) -> List[str]:
        """
        Get list of template IDs that user has hidden.

        Args:
            user_id: User UUID

        Returns:
            List of template IDs
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT template_id
                FROM user_template_preferences
                WHERE user_id = $1 AND is_hidden = TRUE
                """,
                user_id
            )
            return [row["template_id"] for row in rows]

        return await self._execute_query(query, "Failed to fetch hidden templates")

    async def delete_preference(
        self,
        user_id: str,
        template_id: str
    ) -> bool:
        """
        Delete a user's preference for a template.

        Args:
            user_id: User UUID
            template_id: Template ID

        Returns:
            True if deleted, False if not found
        """
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM user_template_preferences
                WHERE user_id = $1 AND template_id = $2
                """,
                user_id, template_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete preference")


# Singleton instance
user_template_preferences_dao = UserTemplatePreferencesDAO()
