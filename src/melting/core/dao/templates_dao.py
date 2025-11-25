"""Data Access Object for email_templates table"""

from typing import Any, Dict, List, Optional

from melting.core.common.jsonb_utils import row_to_dict
from melting.core.dao.base_dao import BaseDAO


class TemplatesDAO(BaseDAO):
    """DAO for email_templates table - handles template retrieval"""

    async def get_by_id(self, template_id: str) -> Optional[Dict[str, Any]]:
        """
        Get template by ID.

        Args:
            template_id: Template ID (e.g., 'cold_outreach')

        Returns:
            Template dict or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT id, name, description, subject_template, body_template,
                       category, is_active, created_at
                FROM email_templates
                WHERE id = $1 AND is_active = TRUE
                """,
                template_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch template")

    async def get_all_templates(
        self,
        category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all active templates, optionally filtered by category.

        Args:
            category: Optional category filter ('outreach', 'followup', 'thank_you')

        Returns:
            List of template dicts
        """
        async def query(conn):
            if category:
                rows = await conn.fetch(
                    """
                    SELECT id, name, description, subject_template, body_template,
                           category, is_active, created_at
                    FROM email_templates
                    WHERE is_active = TRUE AND category = $1
                    ORDER BY name
                    """,
                    category
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT id, name, description, subject_template, body_template,
                           category, is_active, created_at
                    FROM email_templates
                    WHERE is_active = TRUE
                    ORDER BY category, name
                    """
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch templates")


# Singleton instance
templates_dao = TemplatesDAO()
