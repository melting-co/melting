"""
Outreach Templates DAO - V2 Schema

Renamed from templates_dao. V2 changes:
- Table renamed: email_templates -> outreach_templates
- Fields renamed: subject_template -> subject, body_template -> body
- Added: channel (email/linkedin/sms), variables JSONB, times_used, last_used_at
- Simplified: All templates are user-owned (no system templates with NULL user_id)
- Dropped: user_template_preferences table (favorites/hidden)
"""

import json
import re
import uuid
from typing import Any, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.models.outreach import OutreachTemplate


class OutreachTemplatesDAO(BaseDAO):
    """DAO for outreach_templates table."""

    # =========================================================================
    # READ
    # =========================================================================

    async def get_by_id(self, template_id: str) -> Optional[OutreachTemplate]:
        """Get template by ID."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT id, user_id, name, channel, category, subject, body,
                       variables, attach_resume, times_used, last_used_at, created_at, updated_at
                FROM outreach_templates
                WHERE id = $1
                """,
                template_id
            )
            return OutreachTemplate(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch template")

    async def get_user_templates(
        self,
        user_id: str,
        channel: Optional[str] = None,
        category: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[OutreachTemplate]:
        """
        Get user's templates with optional filters.

        Args:
            user_id: User UUID
            channel: Optional channel filter (email/linkedin/sms)
            category: Optional category filter (initial/follow_up/final/custom)
            search: Optional search term for name
            limit: Maximum results
            offset: Pagination offset

        Returns:
            List of templates sorted by times_used DESC, updated_at DESC
        """
        async def query(conn):
            # Build dynamic query with parameterized placeholders
            # Note: f-strings here build $N placeholders, not values - safe pattern
            conditions = ["user_id = $1"]
            params: List[Any] = [user_id]
            param_num = 2

            if channel:
                conditions.append(f"channel = ${param_num}")  # noqa
                params.append(channel)
                param_num += 1

            if category:
                conditions.append(f"category = ${param_num}")  # noqa
                params.append(category)
                param_num += 1

            if search:
                conditions.append(f"name ILIKE ${param_num}")  # noqa
                params.append(f"%{search}%")
                param_num += 1

            where_clause = " AND ".join(conditions)
            params.extend([limit, offset])

            query_sql = f"""
                SELECT id, user_id, name, channel, category, subject, body,
                       variables, attach_resume, times_used, last_used_at, created_at, updated_at
                FROM outreach_templates
                WHERE {where_clause}
                ORDER BY times_used DESC, updated_at DESC
                LIMIT ${param_num} OFFSET ${param_num + 1}
            """  # noqa

            rows = await conn.fetch(query_sql, *params)
            return [OutreachTemplate(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch user templates")

    async def get_by_category(
        self,
        user_id: str,
        category: str,
        channel: str = "email"
    ) -> List[OutreachTemplate]:
        """Get templates by category for sequence step selection."""
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT id, user_id, name, channel, category, subject, body,
                       variables, attach_resume, times_used, last_used_at, created_at, updated_at
                FROM outreach_templates
                WHERE user_id = $1 AND category = $2 AND channel = $3
                ORDER BY times_used DESC, name ASC
                """,
                user_id, category, channel
            )
            return [OutreachTemplate(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch templates by category")

    async def check_name_exists(self, user_id: str, name: str) -> bool:
        """Check if template name already exists for user."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT 1 FROM outreach_templates
                WHERE user_id = $1 AND name = $2
                """,
                user_id, name
            )
            return row is not None

        return await self._execute_query(query, "Failed to check template name")

    async def get_by_name(self, user_id: str, name: str) -> Optional[OutreachTemplate]:
        """Get template by name for a user."""
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM outreach_templates
                WHERE user_id = $1 AND name = $2
                """,
                user_id, name
            )
            return OutreachTemplate(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch template by name")

    # =========================================================================
    # CREATE
    # =========================================================================

    async def create(
        self,
        user_id: str,
        name: str,
        body: str,
        subject: Optional[str] = None,
        channel: str = "email",
        category: Optional[str] = None,
        attach_resume: bool = False,
    ) -> OutreachTemplate:
        """
        Create a new template.

        Variables are auto-extracted from body using {{variable}} pattern.
        """
        template_id = str(uuid.uuid4())
        variables = self._extract_variables(body, subject)

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO outreach_templates
                    (id, user_id, name, channel, category, subject, body, variables, attach_resume)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                RETURNING id, user_id, name, channel, category, subject, body,
                          variables, attach_resume, times_used, last_used_at, created_at, updated_at
                """,
                template_id, user_id, name, channel, category, subject, body,
                json.dumps(variables), attach_resume
            )
            return OutreachTemplate(**dict(row))

        return await self._execute_query(query, "Failed to create template")

    # =========================================================================
    # UPDATE
    # =========================================================================

    async def update(
        self,
        template_id: str,
        user_id: str,
        name: Optional[str] = None,
        subject: Optional[str] = None,
        body: Optional[str] = None,
        channel: Optional[str] = None,
        category: Optional[str] = None,
        attach_resume: Optional[bool] = None,
    ) -> Optional[OutreachTemplate]:
        """
        Update template fields. Only updates provided fields.

        Variables are re-extracted if body or subject changes.
        """
        async def query(conn):
            # Get current template for variable extraction
            current = await conn.fetchrow(
                "SELECT subject, body FROM outreach_templates WHERE id = $1 AND user_id = $2",
                template_id, user_id
            )
            if not current:
                return None

            # Calculate new variables if content changed
            new_subject = subject if subject is not None else current["subject"]
            new_body = body if body is not None else current["body"]
            new_variables = self._extract_variables(new_body, new_subject)

            row = await conn.fetchrow(
                """
                UPDATE outreach_templates
                SET name = COALESCE($1, name),
                    subject = COALESCE($2, subject),
                    body = COALESCE($3, body),
                    channel = COALESCE($4, channel),
                    category = COALESCE($5, category),
                    variables = $6,
                    attach_resume = COALESCE($7, attach_resume),
                    updated_at = NOW()
                WHERE id = $8 AND user_id = $9
                RETURNING id, user_id, name, channel, category, subject, body,
                          variables, attach_resume, times_used, last_used_at, created_at, updated_at
                """,
                name, subject, body, channel, category, json.dumps(new_variables),
                attach_resume, template_id, user_id
            )
            return OutreachTemplate(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update template")

    async def increment_usage(self, template_id: str) -> None:
        """Increment times_used counter and update last_used_at."""
        async def query(conn):
            await conn.execute(
                """
                UPDATE outreach_templates
                SET times_used = times_used + 1,
                    last_used_at = NOW()
                WHERE id = $1
                """,
                template_id
            )

        await self._execute_query(query, "Failed to increment template usage")

    # =========================================================================
    # DELETE
    # =========================================================================

    async def delete(self, template_id: str, user_id: str) -> bool:
        """Delete template (hard delete since templates are user-owned)."""
        async def query(conn):
            result = await conn.execute(
                """
                DELETE FROM outreach_templates
                WHERE id = $1 AND user_id = $2
                """,
                template_id, user_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete template")

    # =========================================================================
    # DUPLICATE
    # =========================================================================

    async def duplicate(
        self,
        template_id: str,
        user_id: str,
        new_name: Optional[str] = None
    ) -> Optional[OutreachTemplate]:
        """
        Duplicate a template.

        Args:
            template_id: Source template ID
            user_id: User UUID (owner of the copy)
            new_name: Optional name for copy (auto-generates if not provided)

        Returns:
            New template or None if source not found
        """
        async def transaction(conn):
            # Get source template
            source = await conn.fetchrow(
                """
                SELECT name, channel, category, subject, body, variables, attach_resume
                FROM outreach_templates
                WHERE id = $1
                """,
                template_id
            )
            if not source:
                return None

            # Generate name if not provided
            if new_name:
                final_name = new_name
            else:
                # Get existing names to avoid collision
                existing = await conn.fetch(
                    "SELECT name FROM outreach_templates WHERE user_id = $1 FOR UPDATE",
                    user_id
                )
                name_set = {row["name"] for row in existing}

                base_name = source["name"] + " (Copy)"
                final_name = base_name
                counter = 2
                while final_name in name_set and counter <= 100:
                    final_name = source["name"] + " (Copy " + str(counter) + ")"
                    counter += 1

                if final_name in name_set:
                    return None  # Too many copies

            new_id = str(uuid.uuid4())
            row = await conn.fetchrow(
                """
                INSERT INTO outreach_templates
                    (id, user_id, name, channel, category, subject, body, variables, attach_resume)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                RETURNING id, user_id, name, channel, category, subject, body,
                          variables, attach_resume, times_used, last_used_at, created_at, updated_at
                """,
                new_id, user_id, final_name, source["channel"], source["category"],
                source["subject"], source["body"], source["variables"], source["attach_resume"]
            )
            return OutreachTemplate(**dict(row))

        return await self._execute_in_transaction(transaction, "Failed to duplicate template")

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _extract_variables(self, body: str, subject: Optional[str] = None) -> List[str]:
        """Extract {{variable}} placeholders from template content."""
        pattern = r'\{\{(\w+)\}\}'
        variables = set(re.findall(pattern, body or ""))
        if subject:
            variables.update(re.findall(pattern, subject))
        return sorted(list(variables))


outreach_templates_dao = OutreachTemplatesDAO()
