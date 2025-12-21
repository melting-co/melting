"""
Pipeline manager - user's job search pipeline tracking.

Manages:
- Company tracking (user's company pipeline)
- Job tracking (user's job applications)
- Contact tracking (user's contact relationships)
"""

from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Valid company pipeline statuses
VALID_COMPANY_STATUSES = {
    "researching",
    "outreach_started",
    "in_conversation",
    "interviewing",
    "offer",
    "rejected",
    "paused",
}

VALID_PRIORITIES = {"low", "medium", "high"}

# Valid job tracking statuses
VALID_JOB_STATUSES = {
    "interested",
    "applied",
    "interviewing",
    "rejected",
    "offer",
    "not_interested",
}

# Valid contact tracking statuses
VALID_CONTACT_STATUSES = {
    "researching",
    "waiting_for_response",
    "needs_reply",
    "dead_lead",
}


class PipelineManager:
    """
    User's job search pipeline manager.

    Responsibilities:
    - Company tracking (track/untrack, status, priority)
    - Job tracking (track/untrack, application status)
    - Contact tracking (track/untrack, relationship status)
    """

    # =========================================================================
    # COMPANY TRACKING (PIPELINE)
    # =========================================================================

    async def track_company(
        self,
        user_id: str,
        company_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a company (add to pipeline).

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: Initial status (default: researching)
            notes: Optional notes

        Returns:
            Tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        if status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        result = await companies_dao.track_company(
            user_id, company_id, status, notes
        )

        app_logger.info(
            f"Company tracked - user: {user_id}, company: {company_id}, status: {status}"
        )

        return result

    async def untrack_company(self, user_id: str, company_id: str) -> bool:
        """
        Stop tracking a company (remove from pipeline).

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            True if removed
        """
        from melting.core.dao.companies_dao import companies_dao

        result = await companies_dao.untrack_company(user_id, company_id)
        app_logger.info(f"Company untracked - user: {user_id}, company: {company_id}")
        return result

    async def get_company_tracking_status(
        self, user_id: str, company_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get tracking status for a specific company."""
        from melting.core.dao.companies_dao import companies_dao

        return await companies_dao.get_company_tracking(user_id, company_id)

    async def update_company_status(
        self, user_id: str, company_id: str, status: str
    ) -> Dict[str, Any]:
        """
        Update company pipeline status.

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: New status

        Returns:
            Updated tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        if status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        tracking = await companies_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        updated = await companies_dao.update_company_status(
            user_id, company_id, status
        )

        app_logger.info(
            f"Company status updated - user: {user_id}, company: {company_id}, "
            f"{tracking['status']} -> {status}"
        )

        return updated

    async def update_company_priority(
        self, user_id: str, company_id: str, priority: str
    ) -> Dict[str, Any]:
        """
        Update company priority.

        Args:
            user_id: User UUID
            company_id: Company UUID
            priority: New priority (low, medium, high)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        if priority not in VALID_PRIORITIES:
            raise ValidationException(
                f"Invalid priority: {priority}. Valid: {', '.join(sorted(VALID_PRIORITIES))}"
            )

        tracking = await companies_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        updated = await companies_dao.update_company_priority(
            user_id, company_id, priority
        )

        app_logger.info(
            f"Company priority updated - user: {user_id}, company: {company_id}, priority: {priority}"
        )

        return updated

    async def get_tracked_companies(
        self,
        user_id: str,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """
        Get all companies the user is tracking.

        Args:
            user_id: User UUID
            status: Filter by pipeline status
            priority: Filter by priority
            limit: Max results
            offset: Pagination offset

        Returns:
            {
                "companies": List of tracked companies with details,
                "total": Total count,
                "by_status": Count by status
            }
        """
        from melting.core.dao.pipeline_dao import pipeline_dao

        if status and status not in VALID_COMPANY_STATUSES:
            raise ValidationException(f"Invalid status: {status}")

        if priority and priority not in VALID_PRIORITIES:
            raise ValidationException(f"Invalid priority: {priority}")

        companies = await pipeline_dao.get_pipeline_companies(
            user_id=user_id,
            status=status,
            priority=priority,
            limit=limit,
            offset=offset,
        )

        total = await pipeline_dao.get_pipeline_companies_count(
            user_id=user_id, status=status, priority=priority
        )

        # Get counts by status for UI
        by_status = await pipeline_dao.get_pipeline_summary(user_id)

        return {
            "companies": companies,
            "total": total,
            "by_status": by_status,
            "limit": limit,
            "offset": offset,
        }

    async def update_company_tracking(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update company tracking (status and/or notes).

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: New status (optional)
            notes: New notes (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.companies_dao import companies_dao

        tracking = await companies_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        if status:
            if status not in VALID_COMPANY_STATUSES:
                raise ValidationException(
                    f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
                )
            await companies_dao.update_company_status(user_id, company_id, status)

        if notes is not None:
            await companies_dao.update_company_tracking(
                user_id, company_id, notes=notes
            )

        return await companies_dao.get_company_tracking(user_id, company_id)

    # Statuses that allow automatic forward progression
    AUTO_ADVANCE_STATUSES = {"researching", "outreach_started"}

    async def maybe_advance_status(
        self, user_id: str, company_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Check contact statuses and auto-advance company status if appropriate.

        Called when email is sent, reply detected, or contact status updated.
        Only advances forward from researching/outreach_started states.

        Args:
            user_id: User UUID
            company_id: Company UUID

        Returns:
            Update info if advanced, None if no change
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao

        tracking = await companies_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            return None

        current_status = tracking["status"]

        if current_status not in self.AUTO_ADVANCE_STATUSES:
            return None

        contacts = await contacts_dao.get_user_contacts_by_company_id(
            user_id, company_id
        )
        if not contacts:
            return None

        # Check for responded contacts -> in_conversation
        has_responded = any(c.get("status") == "responded" for c in contacts)
        if has_responded and current_status in ("researching", "outreach_started"):
            await companies_dao.update_company_status(
                user_id=user_id,
                company_id=company_id,
                status="in_conversation",
            )
            app_logger.info(
                f"Auto-advanced company - user: {user_id}, company: {company_id}, "
                f"{current_status} -> in_conversation"
            )
            return {
                "company_id": company_id,
                "previous_status": current_status,
                "new_status": "in_conversation",
                "reason": "contact_responded",
                "auto_update": True,
            }

        # Check for outreach_sent contacts -> outreach_started
        has_outreach_sent = any(c.get("status") == "outreach_sent" for c in contacts)
        if has_outreach_sent and current_status == "researching":
            await companies_dao.update_company_status(
                user_id=user_id,
                company_id=company_id,
                status="outreach_started",
            )
            app_logger.info(
                f"Auto-advanced company - user: {user_id}, company: {company_id}, "
                f"researching -> outreach_started"
            )
            return {
                "company_id": company_id,
                "previous_status": current_status,
                "new_status": "outreach_started",
                "reason": "outreach_sent",
                "auto_update": True,
            }

        return None

    # =========================================================================
    # JOB TRACKING
    # =========================================================================

    async def track_job(
        self,
        user_id: str,
        job_id: str,
        status: str = "interested",
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a job.

        Args:
            user_id: User UUID
            job_id: Job UUID
            status: Initial status (default: interested)
            notes: Optional notes
            applied_at: Optional application date

        Returns:
            Tracking record
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        job = await jobs_dao.get_by_id(job_id)
        if not job:
            raise ResourceNotFoundException("Job not found")

        if status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        return await jobs_dao.track_job(
            user_id, job_id, status, notes, applied_at
        )

    async def untrack_job(self, user_id: str, job_id: str) -> bool:
        """
        Stop tracking a job.

        Args:
            user_id: User UUID
            job_id: Job UUID

        Returns:
            True if untracked
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        return await jobs_dao.untrack_job(user_id, job_id)

    async def update_job_tracking(
        self,
        user_id: str,
        job_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        applied_at: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Update job tracking status or metadata.

        Args:
            user_id: User UUID
            job_id: Job UUID
            status: New status (optional)
            notes: New notes (optional)
            applied_at: Application date (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao import jobs_dao

        if not job_id or not job_id.strip():
            raise ValidationException("Job ID is required")

        if status and status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        tracking = await jobs_dao.update_job_tracking(
            user_id, job_id, status, notes, applied_at
        )

        if not tracking:
            raise ResourceNotFoundException("Job tracking not found")

        return tracking

    async def get_tracked_jobs(
        self, user_id: str, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all jobs the user is tracking.

        Args:
            user_id: User UUID
            status: Optional filter by status

        Returns:
            List of tracked jobs
        """
        from melting.core.dao import jobs_dao

        if status and status not in VALID_JOB_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_JOB_STATUSES))}"
            )

        return await jobs_dao.get_user_jobs(user_id, status)

    # =========================================================================
    # CONTACT TRACKING
    # =========================================================================

    async def track_contact(
        self,
        user_id: str,
        contact_id: str,
        status: str = "researching",
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
        next_followup_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Start tracking a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: Initial status (default: researching)
            notes: Optional notes
            last_activity_date: Optional last activity date
            next_followup_date: Optional next followup date

        Returns:
            Tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        return await contacts_dao.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date,
        )

    async def untrack_contact(self, user_id: str, contact_id: str) -> bool:
        """
        Stop tracking a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            True if untracked
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await contacts_dao.untrack_contact(user_id, contact_id)

    async def update_contact_tracking(
        self,
        user_id: str,
        contact_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        last_activity_date: Optional[Any] = None,
        next_followup_date: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Update contact tracking status or metadata.

        Args:
            user_id: User UUID
            contact_id: Contact UUID
            status: New status (optional)
            notes: New notes (optional)
            last_activity_date: Last activity date (optional)
            next_followup_date: Next followup date (optional)

        Returns:
            Updated tracking record
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        if status and status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        tracking = await contacts_dao.update_contact_tracking(
            user_id=user_id,
            contact_id=contact_id,
            status=status,
            notes=notes,
            last_activity_date=last_activity_date,
            next_followup_date=next_followup_date,
        )

        if not tracking:
            raise ResourceNotFoundException("Contact tracking not found")

        return tracking

    async def get_tracked_contacts(
        self, user_id: str, status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all contacts the user is tracking.

        Args:
            user_id: User UUID
            status: Optional filter by status

        Returns:
            List of tracked contacts
        """
        from melting.core.dao.contacts_dao import contacts_dao

        if status and status not in VALID_CONTACT_STATUSES:
            raise ValidationException(
                f"Invalid status. Must be one of: {', '.join(sorted(VALID_CONTACT_STATUSES))}"
            )

        return await contacts_dao.get_user_contacts(user_id, status)


# Singleton instance
pipeline_manager = PipelineManager()


def get_pipeline_manager() -> PipelineManager:
    """Get the pipeline manager singleton."""
    return pipeline_manager
