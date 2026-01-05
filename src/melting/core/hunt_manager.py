"""
Hunt manager - job and contact matching orchestration.

Manages:
- Hunt results persistence (job and contact matches)
- Hunt agent execution
- Follow-up conversations
"""

from typing import Any, Dict, List, Optional

from melting.core.infrastructure.logging import app_logger


class HuntManager:
    """
    Hunt feature manager.

    Responsibilities:
    - Hunt results CRUD (get, save, add matches)
    - Conversation linking for follow-up chat
    """

    # =========================================================================
    # HUNT RESULTS
    # =========================================================================

    async def get_results(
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
        from melting.core.dao.hunt_results_dao import hunt_results_dao

        return await hunt_results_dao.get_by_company(user_id, company_id)

    async def save_results(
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
        from melting.core.dao.hunt_results_dao import hunt_results_dao

        result_id = await hunt_results_dao.save_matches(
            user_id, company_id, job_matches, contact_matches
        )

        app_logger.info(
            f"Hunt results saved - user: {user_id}, company: {company_id}, "
            f"jobs: {len(job_matches)}, contacts: {len(contact_matches)}"
        )

        return result_id

    async def add_job_match(
        self, user_id: str, company_id: str, match: Dict[str, Any]
    ) -> None:
        """
        Append a job match to existing hunt results.

        Args:
            user_id: User UUID
            company_id: Company UUID
            match: Job match dict with job_id, title, reason
        """
        from melting.core.dao.hunt_results_dao import hunt_results_dao

        await hunt_results_dao.add_job_match(user_id, company_id, match)

    async def add_contact_match(
        self, user_id: str, company_id: str, match: Dict[str, Any]
    ) -> None:
        """
        Append a contact match to existing hunt results.

        Args:
            user_id: User UUID
            company_id: Company UUID
            match: Contact match dict with contact_id, name, title, reason
        """
        from melting.core.dao.hunt_results_dao import hunt_results_dao

        await hunt_results_dao.add_contact_match(user_id, company_id, match)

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
        from melting.core.dao.hunt_results_dao import hunt_results_dao

        await hunt_results_dao.set_conversation_id(user_id, company_id, conversation_id)

        app_logger.info(
            f"Hunt conversation linked - user: {user_id}, company: {company_id}, "
            f"conversation: {conversation_id}"
        )

    async def clear_results(self, user_id: str, company_id: str) -> None:
        """
        Clear hunt results for a company (before new hunt).

        Args:
            user_id: User UUID
            company_id: Company UUID
        """
        from melting.core.dao.hunt_results_dao import hunt_results_dao

        await hunt_results_dao.clear(user_id, company_id)

        app_logger.info(
            f"Hunt results cleared - user: {user_id}, company: {company_id}"
        )

    # =========================================================================
    # HUNT STATE
    # =========================================================================

    async def update_last_hunted_at(
        self,
        user_id: str,
        company_id: str,
    ) -> None:
        """
        Update the last_hunted_at timestamp for a company.

        Called after hunt completes to record when the user last ran hunt.

        Args:
            user_id: User UUID
            company_id: Company UUID
        """
        from melting.core.dao.companies_dao import companies_dao

        await companies_dao.update_last_hunted_at(user_id, company_id)

        app_logger.info(
            f"Hunt timestamp updated - user: {user_id}, company: {company_id}"
        )

    async def is_hunt_in_progress(self, user_id: str, company_id: str) -> bool:
        """
        Check if a hunt is currently in progress for a user's company.

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            True if hunt is in progress
        """
        from melting.core.dao.companies_dao import companies_dao

        return await companies_dao.is_hunt_in_progress(user_id, company_id)

    async def set_hunt_in_progress(
        self,
        user_id: str,
        company_id: str,
        in_progress: bool,
    ) -> None:
        """
        Set the hunt_in_progress flag for a user's company.

        Args:
            user_id: User UUID
            company_id: Company UUID
            in_progress: True to mark hunt as in progress, False to clear
        """
        from melting.core.dao.companies_dao import companies_dao

        await companies_dao.set_hunt_in_progress(user_id, company_id, in_progress)

        app_logger.info(
            f"Hunt in progress {'set' if in_progress else 'cleared'} - "
            f"user: {user_id}, company: {company_id}"
        )


# Singleton instance
hunt_manager = HuntManager()
