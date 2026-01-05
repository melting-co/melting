"""DAO for hunt results persistence.

Stores job and contact matches from the hunt agent, enabling:
- Results to survive page refresh
- Agent to load previous matches for follow-up conversations
- Conversation linking for chat continuity
"""

import json
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict


class HuntResultsDAO(BaseDAO):
    """Data access for hunt_results table."""

    async def get_by_company(
        self, user_id: str, company_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get hunt results for a user's company.

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            Dict with job_matches, contact_matches, conversation_id, timestamps
            or None if no results exist
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT id, user_id, company_id, job_matches, contact_matches,
                       conversation_id, created_at, updated_at
                FROM hunt_results
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id, company_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to get hunt results")

    async def save_matches(
        self,
        user_id: str,
        company_id: str,
        job_matches: List[Dict[str, Any]],
        contact_matches: List[Dict[str, Any]],
    ) -> str:
        """
        Save or update hunt results for a company.
        Uses upsert to handle "Hunt Again" scenario.

        Args:
            user_id: User UUID
            company_id: Company UUID
            job_matches: List of job match dicts
            contact_matches: List of contact match dicts

        Returns:
            hunt_result_id (UUID as string)
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO hunt_results (user_id, company_id, job_matches, contact_matches)
                VALUES ($1, $2, $3::jsonb, $4::jsonb)
                ON CONFLICT (user_id, company_id) DO UPDATE SET
                    job_matches = EXCLUDED.job_matches,
                    contact_matches = EXCLUDED.contact_matches,
                    conversation_id = NULL,
                    updated_at = NOW()
                RETURNING id
                """,
                user_id, company_id,
                json.dumps(job_matches),
                json.dumps(contact_matches)
            )
            return str(row["id"])

        return await self._execute_query(query, "Failed to save hunt results")

    async def add_job_match(
        self, user_id: str, company_id: str, match: Dict[str, Any]
    ) -> None:
        """
        Append a job match to existing results.

        Args:
            user_id: User UUID
            company_id: Company UUID
            match: Job match dict with job_id, title, reason
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE hunt_results
                SET job_matches = job_matches || $3::jsonb,
                    updated_at = NOW()
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id, company_id, json.dumps([match])
            )

        await self._execute_query(query, "Failed to add job match")

    async def add_contact_match(
        self, user_id: str, company_id: str, match: Dict[str, Any]
    ) -> None:
        """
        Append a contact match to existing results.

        Args:
            user_id: User UUID
            company_id: Company UUID
            match: Contact match dict with contact_id, name, title, reason
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE hunt_results
                SET contact_matches = contact_matches || $3::jsonb,
                    updated_at = NOW()
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id, company_id, json.dumps([match])
            )

        await self._execute_query(query, "Failed to add contact match")

    async def set_conversation_id(
        self, user_id: str, company_id: str, conversation_id: str
    ) -> None:
        """
        Link a conversation to hunt results (on first follow-up).

        Args:
            user_id: User UUID
            company_id: Company UUID
            conversation_id: Agent conversation ID (ULID format)
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE hunt_results
                SET conversation_id = $3, updated_at = NOW()
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id, company_id, conversation_id
            )

        await self._execute_query(query, "Failed to set conversation ID")

    async def clear(self, user_id: str, company_id: str) -> None:
        """
        Clear hunt results for a company (before new hunt).

        Args:
            user_id: User UUID
            company_id: Company UUID
        """
        async def query(conn):
            await conn.execute(
                """
                DELETE FROM hunt_results
                WHERE user_id = $1 AND company_id = $2
                """,
                user_id, company_id
            )

        await self._execute_query(query, "Failed to clear hunt results")


# Singleton instance
hunt_results_dao = HuntResultsDAO()
