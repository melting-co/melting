"""Data Access Object for contacts table"""
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import dict_to_jsonb, row_to_dict


class ContactsDAO(BaseDAO):
    """DAO for contacts table - handles all database operations"""

    async def create_contact(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new contact.

        Args:
            data: Contact data (first_name, last_name, email, phone, title, company_id, etc.)

        Returns:
            Contact dict with all fields including generated id
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO contacts (
                    first_name, last_name, email, phone, title, company_id,
                    linkedin_url, source, source_metadata, location, bio, notes,
                    apollo_person_id, enriched_at
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                RETURNING *
                """,
                data["first_name"],
                data["last_name"],
                data.get("email"),
                data.get("phone"),
                data.get("title"),
                data.get("company_id"),
                data.get("linkedin_url"),
                data.get("source"),
                dict_to_jsonb(data.get("source_metadata")),
                data.get("location"),
                data.get("bio"),
                data.get("notes"),
                data.get("apollo_person_id"),
                data.get("enriched_at")
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to create contact")

    async def get_by_id(self, contact_id: str) -> Optional[Dict[str, Any]]:
        """Get contact by ID"""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM contacts WHERE id = $1", contact_id)
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch contact")

    async def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get contact by email (for duplicate detection)"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM contacts WHERE LOWER(email) = LOWER($1) LIMIT 1",
                email
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch contact by email")

    async def get_by_linkedin_url(self, linkedin_url: str) -> Optional[Dict[str, Any]]:
        """Get contact by LinkedIn URL (for duplicate detection)"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM contacts WHERE linkedin_url = $1 LIMIT 1",
                linkedin_url
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch contact by LinkedIn URL")

    async def search_contacts(
        self,
        name: Optional[str] = None,
        company_id: Optional[str] = None,
        source: Optional[str] = None,
        created_after: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Search contacts with filters.

        Args:
            name: Search by first or last name (case-insensitive)
            company_id: Filter by company
            source: Filter by source (apollo, linkedin, manual, referral)
            created_after: Filter to contacts created after this datetime
            limit: Maximum number of results
            offset: Pagination offset

        Returns:
            List of contact dicts
        """
        async def query(conn):
            conditions = []
            params = []
            param_num = 1

            if name:
                # Search in first_name, last_name, OR full name (first + last)
                conditions.append(f"(LOWER(first_name) LIKE LOWER(${param_num}) OR LOWER(last_name) LIKE LOWER(${param_num}) OR LOWER(first_name || ' ' || last_name) LIKE LOWER(${param_num}))")
                params.append(f"%{name}%")
                param_num += 1

            if company_id:
                conditions.append(f"company_id = ${param_num}")
                params.append(company_id)
                param_num += 1

            if source:
                conditions.append(f"source = ${param_num}")
                params.append(source)
                param_num += 1

            if created_after:
                conditions.append(f"created_at >= ${param_num}")
                params.append(created_after)
                param_num += 1

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

            params.append(limit)
            params.append(offset)

            rows = await conn.fetch(
                f"""
                SELECT * FROM contacts
                {where_clause}
                ORDER BY created_at DESC
                LIMIT ${param_num} OFFSET ${param_num + 1}
                """,
                *params
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to search contacts")

    async def get_contacts_by_company_with_tracking(
        self,
        company_id: str,
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts at a specific company with user tracking status.

        Returns contacts with additional fields:
        - is_tracked: bool (True if user is tracking this contact)
        - tracking_status: str | None (status from user_contacts table)

        Args:
            company_id: Company UUID
            user_id: User UUID (for tracking status)

        Returns:
            List of contact dicts with tracking fields
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    c.*,
                    CASE WHEN uc.user_id IS NOT NULL THEN TRUE ELSE FALSE END as is_tracked,
                    uc.status as tracking_status,
                    uc.last_activity_date,
                    uc.followup_count
                FROM contacts c
                LEFT JOIN user_contacts uc ON c.id = uc.contact_id AND uc.user_id = $2
                WHERE c.company_id = $1
                ORDER BY c.created_at DESC
                """,
                company_id,
                user_id
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts with tracking status")

    async def update_contact(self, contact_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Update an existing contact"""
        async def query(conn):
            # Build dynamic UPDATE query based on provided fields
            update_fields = []
            values = [contact_id]
            param_num = 2

            for field, value in data.items():
                if field in ['id', 'created_at']:  # Skip immutable fields
                    continue

                # Handle JSONB fields
                if field == 'source_metadata':
                    value = dict_to_jsonb(value)

                update_fields.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1

            if not update_fields:
                # No fields to update
                row = await conn.fetchrow("SELECT * FROM contacts WHERE id = $1", contact_id)
                return row_to_dict(row) if row else None

            query_str = f"""
                UPDATE contacts
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update contact")

    async def delete_contact(self, contact_id: str) -> bool:
        """Delete a contact"""
        async def query(conn):
            result = await conn.execute("DELETE FROM contacts WHERE id = $1", contact_id)
            # result will be "DELETE 1" if successful, "DELETE 0" if not found
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete contact")

    async def bulk_create_contacts(self, contacts_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Bulk create contacts, skipping duplicates by apollo_person_id.

        Args:
            contacts_data: List of contact data dicts

        Returns:
            List of created contact dicts (excludes duplicates that were skipped)
        """
        async def transaction(conn):
            created = []
            for data in contacts_data:
                # Skip if apollo_person_id already exists
                apollo_person_id = data.get("apollo_person_id")
                if apollo_person_id:
                    existing = await conn.fetchrow(
                        "SELECT id FROM contacts WHERE apollo_person_id = $1",
                        apollo_person_id
                    )
                    if existing:
                        continue

                row = await conn.fetchrow(
                    """
                    INSERT INTO contacts (
                        first_name, last_name, email, phone, title, company_id,
                        linkedin_url, source, source_metadata, location, bio, notes,
                        apollo_person_id, enriched_at
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                    RETURNING *
                    """,
                    data["first_name"],
                    data["last_name"],
                    data.get("email"),
                    data.get("phone"),
                    data.get("title"),
                    data.get("company_id"),
                    data.get("linkedin_url"),
                    data.get("source"),
                    dict_to_jsonb(data.get("source_metadata")),
                    data.get("location"),
                    data.get("bio"),
                    data.get("notes"),
                    data.get("apollo_person_id"),
                    data.get("enriched_at")
                )
                created.append(row_to_dict(row))

            return created

        return await self._execute_in_transaction(transaction, "Failed to bulk create contacts")

    # ============================================
    # STRUCTURED SEARCH WITH CRITERIA
    # ============================================

    # Whitelist of searchable fields and their database columns
    SEARCHABLE_FIELDS = {
        "name": ["first_name", "last_name"],  # OR across these columns
        "title": ["title"],
        "location": ["location"],
        "email": ["email"],
    }

    async def search_with_criteria(
        self,
        user_id: str,
        company_id: str,
        criteria: List[Dict[str, Any]],
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search contacts with structured criteria and fuzzy matching.

        Uses PostgreSQL ILIKE for case-insensitive partial matching.
        Results are ranked by trigram similarity for better typo handling.

        For "name" field searches:
        - Single word (e.g., "Ross"): searches first_name OR last_name
        - Two+ words (e.g., "Ross Holt"): searches (first_name matches first part AND
          last_name matches last part) OR (full name concatenated matches)

        Security: All values are parameterized - no SQL injection possible.

        Args:
            user_id: User ID (from user_contacts relationship)
            company_id: Company ID to search within
            criteria: List of search criteria dicts with:
                - field: 'name', 'title', 'location', or 'email'
                - value: search string
                - exclude: bool (optional, default False) for NOT conditions

        Returns:
            List of contact dicts with relevance scores, ordered by relevance
        """
        async def query(conn):
            conditions = []
            params = [company_id]
            param_idx = 2

            # Build the search text for relevance scoring (combine all non-exclude values)
            search_text_parts = [c["value"] for c in criteria if not c.get("exclude")]
            search_text = " ".join(search_text_parts) if search_text_parts else ""
            params.append(search_text)
            search_text_param = param_idx
            param_idx += 1

            for criterion in criteria:
                field = criterion["field"]
                value = criterion["value"]
                exclude = criterion.get("exclude", False)  # noqa: ignore principle linter  # optional flag

                # Validate field against whitelist
                if field not in self.SEARCHABLE_FIELDS:
                    raise ValueError(
                        f"Invalid search field: '{field}'. "
                        f"Allowed: {', '.join(sorted(self.SEARCHABLE_FIELDS.keys()))}"
                    )

                # Special handling for "name" field with multi-word values (e.g., "Ross Holt")
                if field == "name" and " " in value.strip():
                    # Split into potential first/last name parts
                    name_parts = value.strip().split()
                    first_part = name_parts[0]
                    last_part = name_parts[-1]  # Use last word as last name

                    # Option 1: first_name matches first part AND last_name matches last part
                    params.append(f"%{first_part}%")
                    first_param = param_idx
                    param_idx += 1
                    params.append(f"%{last_part}%")
                    last_param = param_idx
                    param_idx += 1

                    # Option 2: full concatenated name matches
                    params.append(f"%{value}%")
                    full_param = param_idx
                    param_idx += 1

                    field_condition = (
                        f"((first_name ILIKE ${first_param} AND last_name ILIKE ${last_param}) "
                        f"OR (first_name || ' ' || last_name) ILIKE ${full_param})"
                    )
                else:
                    # Standard handling for single-word names and other fields
                    columns = self.SEARCHABLE_FIELDS[field]

                    # Build column conditions (OR within same field for multi-column fields like "name")
                    col_conditions = []
                    for col in columns:
                        # Use ILIKE for case-insensitive partial matching
                        col_conditions.append(f"{col} ILIKE ${param_idx}")
                        params.append(f"%{value}%")
                        param_idx += 1

                    field_condition = f"({' OR '.join(col_conditions)})"

                if exclude:
                    field_condition = f"NOT {field_condition}"

                conditions.append(field_condition)

            # All criteria are AND'd together
            criteria_clause = " AND ".join(conditions) if conditions else "TRUE"

            params.append(limit)
            limit_param = param_idx

            sql = f"""
                SELECT
                    c.id,
                    c.first_name,
                    c.last_name,
                    c.title,
                    c.email,
                    c.phone,
                    c.location,
                    c.linkedin_url,
                    c.apollo_person_id,
                    c.enriched_at,
                    -- Similarity score for ranking (handles typos)
                    similarity(
                        LOWER(COALESCE(c.first_name, '') || ' ' || COALESCE(c.last_name, '') || ' ' || COALESCE(c.title, '')),
                        LOWER(${search_text_param})
                    ) as relevance
                FROM contacts c
                WHERE c.company_id = $1
                AND ({criteria_clause})
                ORDER BY relevance DESC, c.last_name, c.first_name
                LIMIT ${limit_param}
            """

            rows = await conn.fetch(sql, *params)
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to search contacts")

    async def search_by_title_keywords(
        self,
        company_id: str,
        keywords: List[str],
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Search contacts by title keywords (OR match)."""
        async def query(conn):
            # Build OR conditions for each keyword
            conditions = []
            params = [company_id]
            param_idx = 2

            for keyword in keywords:
                conditions.append(f"title ILIKE ${param_idx}")
                params.append(f"%{keyword}%")
                param_idx += 1

            if not conditions:
                return []

            params.append(limit)

            rows = await conn.fetch(
                f"""
                SELECT * FROM contacts
                WHERE company_id = $1 AND ({' OR '.join(conditions)})
                ORDER BY created_at DESC
                LIMIT ${param_idx}
                """,
                *params
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to search contacts by title keywords")

    async def get_by_company(
        self,
        company_id: str,
        created_after: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get contacts at a company.

        Args:
            company_id: Company UUID
            created_after: Optional filter for contacts created after this date
            limit: Maximum results (None = no limit)

        Returns:
            List of contact dicts
        """
        async def query(conn):
            if created_after and limit:
                rows = await conn.fetch(
                    """
                    SELECT * FROM contacts
                    WHERE company_id = $1 AND created_at >= $2
                    ORDER BY created_at DESC
                    LIMIT $3
                    """,
                    company_id,
                    created_after,
                    limit,
                )
            elif created_after:
                rows = await conn.fetch(
                    """
                    SELECT * FROM contacts
                    WHERE company_id = $1 AND created_at >= $2
                    ORDER BY created_at DESC
                    """,
                    company_id,
                    created_after,
                )
            elif limit:
                rows = await conn.fetch(
                    """
                    SELECT * FROM contacts
                    WHERE company_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2
                    """,
                    company_id,
                    limit,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM contacts
                    WHERE company_id = $1
                    ORDER BY created_at DESC
                    """,
                    company_id,
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts by company")

    # ============================================
    # USER-CONTACT TRACKING METHODS
    # ============================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_activity_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Add or update user-contact tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO user_contacts (user_id, contact_id, status, notes, last_activity_date, next_followup_date)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (user_id, contact_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    notes = EXCLUDED.notes,
                    last_activity_date = EXCLUDED.last_activity_date,
                    next_followup_date = EXCLUDED.next_followup_date,
                    updated_at = NOW()
                RETURNING *
                """,
                user_id, contact_id, status, notes, last_activity_date, next_followup_date
            )
            return row_to_dict(row)

        return await self._execute_query(query, "Failed to track contact")

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """Remove user-contact tracking relationship"""
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                user_id, contact_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to untrack contact")

    async def update_contact_tracking(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_activity_date: Optional[datetime] = None,
        next_followup_date: Optional[datetime] = None
    ) -> Optional[Dict[str, Any]]:
        """Update user-contact tracking status, notes, or dates"""
        async def query(conn):
            update_fields = []
            values = [user_id, contact_id]
            param_num = 3

            if status is not None:
                update_fields.append(f"status = ${param_num}")
                values.append(status)
                param_num += 1

            if notes is not None:
                update_fields.append(f"notes = ${param_num}")
                values.append(notes)
                param_num += 1

            if last_activity_date is not None:
                update_fields.append(f"last_activity_date = ${param_num}")
                values.append(last_activity_date)
                param_num += 1

            if next_followup_date is not None:
                update_fields.append(f"next_followup_date = ${param_num}")
                values.append(next_followup_date)
                param_num += 1

            if not update_fields:
                # No fields to update
                row = await conn.fetchrow(
                    "SELECT * FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                    user_id, contact_id
                )
                return row_to_dict(row) if row else None

            query_str = f"""
                UPDATE user_contacts
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *values)
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update contact tracking")

    async def get_user_contacts(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all contacts user is tracking, optionally filtered by status"""
        async def query(conn):
            if status:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_contacts
                    WHERE user_id = $1 AND status = $2
                    ORDER BY created_at DESC
                    """,
                    user_id, status
                )
            else:
                rows = await conn.fetch(
                    "SELECT * FROM user_contacts WHERE user_id = $1 ORDER BY created_at DESC",
                    user_id
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked contacts")

    async def get_contact_tracking(self, user_id: str, contact_id: str) -> Optional[Dict[str, Any]]:
        """Get specific user-contact tracking relationship"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                user_id, contact_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch contact tracking")

    async def is_tracking_contact(self, user_id: str, contact_id: str) -> bool:
        """Check if user is tracking a contact"""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT 1 FROM user_contacts WHERE user_id = $1 AND contact_id = $2",
                user_id, contact_id
            )
            return row is not None

        return await self._execute_query(query, "Failed to check contact tracking")

    async def get_contacts_needing_followup(self, user_id: str, before_date: Optional[datetime] = None) -> List[Dict[str, Any]]:
        """
        Get contacts with upcoming or overdue followup dates.

        Args:
            user_id: User ID
            before_date: Get contacts with followup dates before this date (defaults to NOW)

        Returns:
            List of user_contact relationship dicts
        """
        async def query(conn):
            if before_date:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_contacts
                    WHERE user_id = $1 AND next_followup_date IS NOT NULL AND next_followup_date <= $2
                    ORDER BY next_followup_date ASC
                    """,
                    user_id, before_date
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT * FROM user_contacts
                    WHERE user_id = $1 AND next_followup_date IS NOT NULL AND next_followup_date <= NOW()
                    ORDER BY next_followup_date ASC
                    """,
                    user_id
                )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts needing followup")

    # ============================================
    # INBOX MONITORING - FOLLOWUP TRACKING
    # ============================================

    async def get_tracked_contacts_by_statuses(
        self,
        user_id: str,
        statuses: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts for a user filtered by tracking statuses.

        Args:
            user_id: User UUID
            statuses: List of statuses to filter by (e.g., ["waiting_for_response"] or ["needs_reply"])

        Returns:
            List of user_contact records with contact info (email, name, company)
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    uc.user_id,
                    uc.contact_id,
                    uc.status,
                    uc.last_activity_date,
                    uc.next_followup_date,
                    uc.followup_count,
                    uc.notes,
                    uc.created_at,
                    uc.updated_at,
                    c.first_name,
                    c.last_name,
                    c.email as contact_email,
                    c.company_id,
                    comp.name as company_name
                FROM user_contacts uc
                JOIN contacts c ON c.id = uc.contact_id
                LEFT JOIN companies comp ON comp.id = c.company_id
                WHERE uc.user_id = $1 AND uc.status = ANY($2)
                ORDER BY uc.last_activity_date DESC NULLS LAST
                """,
                user_id, statuses
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch tracked contacts by statuses")

    async def update_tracking_status(
        self,
        user_id: str,
        contact_id: str,
        status: str
    ) -> Optional[Dict[str, Any]]:
        """
        Update the tracking status for a user-contact relationship.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: New status value

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET status = $3, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id, status
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update tracking status")

    async def update_followup_count(
        self,
        user_id: str,
        contact_id: str,
        count: int
    ) -> Optional[Dict[str, Any]]:
        """
        Set the followup_count for a user-contact relationship.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            count: New followup count value

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET followup_count = $3, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id, count
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update followup count")

    async def reset_followup_count(
        self,
        user_id: str,
        contact_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Reset followup_count to 0 (called when contact responds).

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET followup_count = 0, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to reset followup count")

    async def get_contacts_with_tracking_info(
        self,
        user_id: str,
        statuses: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Get contacts with full tracking info for followup checking.

        Joins user_contacts + contacts + companies to provide all info
        needed for inbox monitoring and follow-up detection.

        Args:
            user_id: User UUID
            statuses: List of statuses to filter by

        Returns:
            List of dicts with contact_id, contact_name, company_name,
            status, last_activity_date, followup_count, email
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT
                    uc.contact_id,
                    uc.status,
                    uc.last_activity_date,
                    uc.followup_count,
                    c.first_name,
                    c.last_name,
                    c.email,
                    c.company_id,
                    comp.name as company_name
                FROM user_contacts uc
                JOIN contacts c ON c.id = uc.contact_id
                LEFT JOIN companies comp ON comp.id = c.company_id
                WHERE uc.user_id = $1 AND uc.status = ANY($2)
                ORDER BY uc.last_activity_date DESC NULLS LAST
                """,
                user_id, statuses
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts with tracking info")

    async def increment_followup_count(
        self,
        user_id: str,
        contact_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Increment followup_count by 1 for a user-contact relationship.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET followup_count = COALESCE(followup_count, 0) + 1, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to increment followup count")

    async def update_last_activity_date(
        self,
        user_id: str,
        contact_id: str,
        activity_date: datetime
    ) -> Optional[Dict[str, Any]]:
        """
        Update the last_activity_date for a user-contact relationship.

        Called when user sends OR when contact replies.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            activity_date: The datetime of the activity

        Returns:
            Updated user_contact record or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE user_contacts
                SET last_activity_date = $3, updated_at = NOW()
                WHERE user_id = $1 AND contact_id = $2
                RETURNING *
                """,
                user_id, contact_id, activity_date
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to update last activity date")

    async def get_user_contacts_by_company_id(
        self,
        user_id: str,
        company_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts at a company that the user is tracking.
        Used for auto-update logic to determine company status.

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            List of user_contact records joined with contact info
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT uc.*, c.first_name, c.last_name, c.email, c.title
                FROM user_contacts uc
                JOIN contacts c ON c.id = uc.contact_id
                WHERE uc.user_id = $1 AND c.company_id = $2
                ORDER BY uc.created_at DESC
                """,
                user_id, company_id
            )
            return [row_to_dict(row) for row in rows]

        return await self._execute_query(query, "Failed to fetch contacts at company")


# Singleton instance
contacts_dao = ContactsDAO()
