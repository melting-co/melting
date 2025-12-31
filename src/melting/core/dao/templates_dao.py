"""Data Access Object for email_templates table"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.dao.models import Template
from melting.core.utils.jsonb_utils import row_to_dict

# Allowed template categories
ALLOWED_CATEGORIES = ["outreach", "followup", "thank_you", "general"]


class TemplatesDAO(BaseDAO):
    """DAO for email_templates table - handles template CRUD operations"""

    # ============================================
    # READ METHODS
    # ============================================

    async def get_by_id(self, template_id: str) -> Optional[Template]:
        """
        Get template by ID.

        Args:
            template_id: Template ID (e.g., 'cold_outreach' or UUID string)

        Returns:
            Template model or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT id, user_id, name, description, subject_template, body_template,
                       category, is_active, created_at, updated_at
                FROM email_templates
                WHERE id = $1 AND is_active = TRUE
                """,
                template_id
            )
            if row:
                data = dict(row)
                data["is_system"] = data["user_id"] is None
                data["is_favorite"] = False  # Not from a join, default to False
                return Template(**data)
            return None

        return await self._execute_query(query, "Failed to fetch template")

    async def get_all_templates(
        self,
        category: Optional[str] = None
    ) -> List[Template]:
        """
        Get all active system templates, optionally filtered by category.
        For user-specific queries with preferences, use get_user_templates() or get_system_templates().

        Args:
            category: Optional category filter ('outreach', 'followup', 'thank_you', 'general')

        Returns:
            List of Template models
        """
        async def query(conn):
            if category:
                rows = await conn.fetch(
                    """
                    SELECT id, user_id, name, description, subject_template, body_template,
                           category, is_active, created_at, updated_at
                    FROM email_templates
                    WHERE is_active = TRUE AND user_id IS NULL AND category = $1
                    ORDER BY name
                    """,
                    category
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT id, user_id, name, description, subject_template, body_template,
                           category, is_active, created_at, updated_at
                    FROM email_templates
                    WHERE is_active = TRUE AND user_id IS NULL
                    ORDER BY category, name
                    """
                )
            results = []
            for row in rows:
                data = dict(row)
                data["is_system"] = True
                data["is_favorite"] = False
                results.append(Template(**data))
            return results

        return await self._execute_query(query, "Failed to fetch templates")

    async def get_user_templates(
        self,
        user_id: str,
        category: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Template]:
        """
        Get user's own templates with optional filters.

        Args:
            user_id: User UUID (explicit parameter - singleton DAO)
            category: Optional category filter
            search: Optional search term for name/description
            limit: Maximum results (default 50)
            offset: Pagination offset

        Returns:
            List of Template models sorted by updated_at DESC
        """
        async def query(conn):
            # Use separate queries based on filter combinations to avoid dynamic SQL
            search_pattern = "%" + search + "%" if search else None

            if category and search:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id = $1
                        AND et.category = $2
                        AND (et.name ILIKE $3 OR et.description ILIKE $3)
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.updated_at DESC
                    LIMIT $4 OFFSET $5
                    """,
                    user_id, category, search_pattern, limit, offset
                )
            elif category:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id = $1 AND et.category = $2
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.updated_at DESC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id, category, limit, offset
                )
            elif search:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id = $1
                        AND (et.name ILIKE $2 OR et.description ILIKE $2)
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.updated_at DESC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id, search_pattern, limit, offset
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id = $1
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.updated_at DESC
                    LIMIT $2 OFFSET $3
                    """,
                    user_id, limit, offset
                )

            results = []
            for row in rows:
                data = dict(row)
                data["is_system"] = False
                results.append(Template(**data))
            return results

        return await self._execute_query(query, "Failed to fetch user templates")

    async def get_system_templates(
        self,
        user_id: str,
        category: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[Template]:
        """
        Get system templates excluding hidden ones for the user.

        Args:
            user_id: User UUID (for filtering hidden templates)
            category: Optional category filter
            search: Optional search term for name/description
            limit: Maximum results (default 50)
            offset: Pagination offset

        Returns:
            List of Template models sorted by favorites first, then name ASC
        """
        async def query(conn):
            # Use separate queries based on filter combinations to avoid dynamic SQL
            search_pattern = "%" + search + "%" if search else None

            if category and search:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id IS NULL
                        AND (utp.is_hidden IS NULL OR utp.is_hidden = FALSE)
                        AND et.category = $2
                        AND (et.name ILIKE $3 OR et.description ILIKE $3)
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.name ASC
                    LIMIT $4 OFFSET $5
                    """,
                    user_id, category, search_pattern, limit, offset
                )
            elif category:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id IS NULL
                        AND (utp.is_hidden IS NULL OR utp.is_hidden = FALSE)
                        AND et.category = $2
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.name ASC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id, category, limit, offset
                )
            elif search:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id IS NULL
                        AND (utp.is_hidden IS NULL OR utp.is_hidden = FALSE)
                        AND (et.name ILIKE $2 OR et.description ILIKE $2)
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.name ASC
                    LIMIT $3 OFFSET $4
                    """,
                    user_id, search_pattern, limit, offset
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT et.id, et.user_id, et.name, et.description, et.subject_template,
                           et.body_template, et.category, et.is_active, et.created_at, et.updated_at,
                           COALESCE(utp.is_favorite, FALSE) as is_favorite
                    FROM email_templates et
                    LEFT JOIN user_template_preferences utp
                        ON et.id = utp.template_id AND utp.user_id = $1
                    WHERE et.is_active = TRUE AND et.user_id IS NULL
                        AND (utp.is_hidden IS NULL OR utp.is_hidden = FALSE)
                    ORDER BY COALESCE(utp.is_favorite, FALSE) DESC, et.name ASC
                    LIMIT $2 OFFSET $3
                    """,
                    user_id, limit, offset
                )

            results = []
            for row in rows:
                data = dict(row)
                data["is_system"] = True
                results.append(Template(**data))
            return results

        return await self._execute_query(query, "Failed to fetch system templates")

    async def check_name_exists(self, user_id: str, name: str) -> bool:
        """
        Check if a template with the given name already exists for the user.

        Args:
            user_id: User UUID
            name: Template name to check

        Returns:
            True if name exists, False otherwise
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT 1 FROM email_templates
                WHERE user_id = $1 AND name = $2 AND is_active = TRUE
                """,
                user_id, name
            )
            return row is not None

        return await self._execute_query(query, "Failed to check template name")

    async def get_user_template_names(self, user_id: str) -> List[str]:
        """
        Get all template names for a user (for duplicate checking).

        Args:
            user_id: User UUID

        Returns:
            List of template names
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT name FROM email_templates
                WHERE user_id = $1 AND is_active = TRUE
                """,
                user_id
            )
            return [row["name"] for row in rows]

        return await self._execute_query(query, "Failed to fetch template names")

    # ============================================
    # CREATE METHODS
    # ============================================

    async def create_template(
        self,
        user_id: str,
        name: str,
        subject_template: str,
        body_template: str,
        description: Optional[str] = None,
        category: str = "general"
    ) -> Template:
        """
        Create a new user template.

        Args:
            user_id: User UUID (explicit parameter - singleton DAO)
            name: Template name
            subject_template: Email subject with placeholders
            body_template: Email body with placeholders
            description: Optional template description
            category: Template category (defaults to 'general')

        Returns:
            Created Template model
        """
        template_id = str(uuid.uuid4())
        now = datetime.now()

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO email_templates (id, user_id, name, description, subject_template,
                                            body_template, category, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, TRUE, $8, $8)
                RETURNING id, user_id, name, description, subject_template, body_template,
                          category, is_active, created_at, updated_at
                """,
                template_id, user_id, name, description, subject_template,
                body_template, category, now
            )
            data = dict(row)
            data["is_system"] = False
            data["is_favorite"] = False
            return Template(**data)

        return await self._execute_query(query, "Failed to create template")

    # ============================================
    # UPDATE METHODS
    # ============================================

    async def update_template(
        self,
        template_id: str,
        user_id: Optional[str],
        name: Optional[str] = None,
        description: Optional[str] = None,
        subject_template: Optional[str] = None,
        body_template: Optional[str] = None,
        category: Optional[str] = None
    ) -> Optional[Template]:
        """
        Update a template. Updates all provided fields.

        Args:
            template_id: Template ID
            user_id: User UUID (for ownership check - None for admin editing system templates)
            name: Optional new name
            description: Optional new description
            subject_template: Optional new subject
            body_template: Optional new body
            category: Optional new category

        Returns:
            Updated Template model or None if not found/not authorized
        """
        now = datetime.now()

        async def query(conn):
            if user_id is not None:
                # User updating their own template
                row = await conn.fetchrow(
                    """
                    UPDATE email_templates
                    SET updated_at = $1,
                        name = COALESCE($2, name),
                        description = COALESCE($3, description),
                        subject_template = COALESCE($4, subject_template),
                        body_template = COALESCE($5, body_template),
                        category = COALESCE($6, category)
                    WHERE id = $7 AND user_id = $8 AND is_active = TRUE
                    RETURNING id, user_id, name, description, subject_template, body_template,
                              category, is_active, created_at, updated_at
                    """,
                    now, name, description, subject_template, body_template, category,
                    template_id, user_id
                )
            else:
                # Admin editing system template
                row = await conn.fetchrow(
                    """
                    UPDATE email_templates
                    SET updated_at = $1,
                        name = COALESCE($2, name),
                        description = COALESCE($3, description),
                        subject_template = COALESCE($4, subject_template),
                        body_template = COALESCE($5, body_template),
                        category = COALESCE($6, category)
                    WHERE id = $7 AND user_id IS NULL AND is_active = TRUE
                    RETURNING id, user_id, name, description, subject_template, body_template,
                              category, is_active, created_at, updated_at
                    """,
                    now, name, description, subject_template, body_template, category,
                    template_id
                )

            if row:
                data = dict(row)
                data["is_system"] = data["user_id"] is None
                data["is_favorite"] = False  # Not from join, default to False
                return Template(**data)
            return None

        return await self._execute_query(query, "Failed to update template")

    # ============================================
    # DELETE METHODS
    # ============================================

    async def delete_template(self, template_id: str, user_id: str) -> bool:
        """
        Delete a user template (soft delete by setting is_active = FALSE).

        Args:
            template_id: Template ID
            user_id: User UUID (for ownership check)

        Returns:
            True if deleted, False if not found or not authorized
        """
        async def query(conn):
            result = await conn.execute(
                """
                UPDATE email_templates
                SET is_active = FALSE, updated_at = $1
                WHERE id = $2 AND user_id = $3 AND is_active = TRUE
                """,
                datetime.now(), template_id, user_id
            )
            # Result format: "UPDATE N" where N is number of rows affected
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to delete template")

    # ============================================
    # DUPLICATE METHODS
    # ============================================

    async def duplicate_template(
        self,
        template_id: str,
        user_id: str,
        new_name: Optional[str] = None
    ) -> Optional[Template]:
        """
        Duplicate a template into user's own templates.
        Uses transaction to prevent race conditions on name generation.

        Args:
            template_id: Source template ID (can be system or another user's if allowed)
            user_id: Target user UUID
            new_name: Optional custom name (auto-generates if not provided)

        Returns:
            New Template model or None if source not found.
            Returns string "NAME_COLLISION_ERROR" if all name variants are taken.
        """
        async def transaction(conn):
            # Get source template
            source = await conn.fetchrow(
                """
                SELECT name, description, subject_template, body_template, category
                FROM email_templates
                WHERE id = $1 AND is_active = TRUE
                """,
                template_id
            )
            if not source:
                return None

            # Determine name with collision handling
            if new_name:
                final_name = new_name
            else:
                # Get existing names with lock to prevent race condition
                existing_names = await conn.fetch(
                    """
                    SELECT name FROM email_templates
                    WHERE user_id = $1 AND is_active = TRUE
                    FOR UPDATE
                    """,
                    user_id
                )
                name_set = {row["name"] for row in existing_names}

                base_name = f"{source['name']} (Copy)"
                final_name = base_name

                # Handle collisions up to 99 attempts
                counter = 2
                while final_name in name_set and counter <= 100:
                    final_name = f"{source['name']} (Copy {counter})"
                    counter += 1

                if final_name in name_set:
                    # All 99 names taken - return None to signal error
                    return "NAME_COLLISION_ERROR"

            # Create the duplicate
            new_id = str(uuid.uuid4())
            now = datetime.now()

            row = await conn.fetchrow(
                """
                INSERT INTO email_templates (id, user_id, name, description, subject_template,
                                            body_template, category, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, TRUE, $8, $8)
                RETURNING id, user_id, name, description, subject_template, body_template,
                          category, is_active, created_at, updated_at
                """,
                new_id, user_id, final_name, source["description"], source["subject_template"],
                source["body_template"], source["category"], now
            )
            data = dict(row)
            data["is_system"] = False
            data["is_favorite"] = False
            return Template(**data)

        return await self._execute_in_transaction(transaction, "Failed to duplicate template")

    # ============================================
    # USER PREFERENCE METHODS
    # ============================================

    async def get_user_preference(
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

    async def upsert_user_preference(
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

    async def toggle_user_favorite(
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

    async def set_user_hidden(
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

    async def get_user_favorite_template_ids(self, user_id: str) -> List[str]:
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

    async def get_user_hidden_template_ids(self, user_id: str) -> List[str]:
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

    async def delete_user_preference(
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
templates_dao = TemplatesDAO()
