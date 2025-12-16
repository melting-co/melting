"""Company pipeline - user-company tracking, status transitions, and analytics"""

from typing import Any, Dict, List, Optional

from melting.core.dao.user_relations_dao import (
    VALID_COMPANY_STATUSES,
    VALID_PRIORITIES,
)
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Status transition rules: current_status -> allowed_next_statuses
STATUS_TRANSITIONS = {
    "researching": {"outreach_started", "paused"},
    "outreach_started": {"in_conversation", "paused", "rejected"},
    "in_conversation": {"interviewing", "paused", "rejected"},
    "interviewing": {"offer", "rejected", "paused"},
    "offer": set(),  # Terminal state
    "rejected": {"researching"},  # Can re-open
    "paused": {"researching"},  # Can re-open
}

# Statuses that allow automatic forward progression
AUTO_ADVANCE_STATUSES = {"researching", "outreach_started"}


class CompanyPipeline:
    """Manages user-company tracking, status transitions, and pipeline analytics."""

    # ============================================
    # PIPELINE RETRIEVAL
    # ============================================

    async def get_pipeline_companies(
        self,
        user_id: str,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """Get companies in user's pipeline with details and interested jobs."""
        from melting.core.dao.jobs_dao import jobs_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        if status and status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        if priority and priority not in VALID_PRIORITIES:
            raise ValidationException(
                f"Invalid priority: {priority}. Valid: {', '.join(sorted(VALID_PRIORITIES))}"
            )

        companies = await user_relations_dao.get_pipeline_companies(
            user_id=user_id,
            status=status,
            priority=priority,
            limit=limit,
            offset=offset
        )

        total = await user_relations_dao.get_pipeline_companies_count(
            user_id=user_id,
            status=status,
            priority=priority
        )

        # Enrich with interested jobs details
        for company in companies:
            interested_job_ids = company.get("interested_job_ids") or []
            if interested_job_ids:
                jobs = await jobs_dao.get_by_ids(interested_job_ids)
                company["interested_jobs"] = [
                    {"id": j["id"], "title": j["title"]} for j in jobs
                ]
            else:
                company["interested_jobs"] = []

        return {
            "companies": companies,
            "total": total,
            "limit": limit,
            "offset": offset
        }

    async def get_company_details(self, user_id: str, company_id: str) -> Dict[str, Any]:
        """Get full tracking details for a company including contacts and interested jobs."""
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.jobs_dao import jobs_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        tracking = await user_relations_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        contacts = await user_relations_dao.get_user_contacts_at_company(user_id, company_id)

        interested_job_ids = tracking.get("interested_job_ids") or []
        interested_jobs = []
        if interested_job_ids:
            jobs = await jobs_dao.get_by_ids(interested_job_ids)
            interested_jobs = [
                {
                    "id": j["id"],
                    "title": j["title"],
                    "location": j.get("location"),
                    "application_url": j.get("application_url")
                }
                for j in jobs
            ]

        return {
            "company_id": company_id,
            "company_name": company.name,
            "company_website": company.website,
            "company_domain": company.domain,
            "status": tracking["status"],
            "priority": tracking.get("priority"),
            "notes": tracking.get("notes"),
            "interested_jobs": interested_jobs,
            "contacts": contacts,
            "contacts_count": len(contacts),
            "contacts_responded": sum(1 for c in contacts if c.get("status") == "responded"),
            "outreach_started_at": tracking.get("outreach_started_at"),
            "in_conversation_at": tracking.get("in_conversation_at"),
            "interviewing_at": tracking.get("interviewing_at"),
            "closed_at": tracking.get("closed_at"),
            "created_at": tracking["created_at"],
            "updated_at": tracking["updated_at"]
        }

    # ============================================
    # STATUS UPDATES
    # ============================================

    async def update_status(self, user_id: str, company_id: str, new_status: str) -> Dict[str, Any]:
        """Update company pipeline status with transition validation."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if new_status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {new_status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        tracking = await user_relations_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        current_status = tracking["status"]

        if new_status == current_status:
            return {
                "company_id": company_id,
                "previous_status": current_status,
                "new_status": new_status,
                "message": "Status unchanged"
            }

        allowed_transitions = STATUS_TRANSITIONS[current_status]
        if new_status not in allowed_transitions:
            raise ValidationException(
                f"Cannot transition from '{current_status}' to '{new_status}'. "
                f"Allowed: {', '.join(sorted(allowed_transitions)) or 'none (terminal state)'}"
            )

        updated = await user_relations_dao.update_company_status(
            user_id=user_id,
            company_id=company_id,
            status=new_status
        )

        app_logger.info(
            f"Company status updated - user: {user_id}, company: {company_id}, "
            f"{current_status} -> {new_status}"
        )

        return {
            "company_id": company_id,
            "previous_status": current_status,
            "new_status": new_status,
            "outreach_started_at": updated.get("outreach_started_at"),
            "in_conversation_at": updated.get("in_conversation_at"),
            "interviewing_at": updated.get("interviewing_at"),
            "closed_at": updated.get("closed_at")
        }

    async def update_priority(self, user_id: str, company_id: str, priority: str) -> Dict[str, Any]:
        """Update company priority."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if priority not in VALID_PRIORITIES:
            raise ValidationException(
                f"Invalid priority: {priority}. Valid: {', '.join(sorted(VALID_PRIORITIES))}"
            )

        tracking = await user_relations_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        updated = await user_relations_dao.update_company_priority(
            user_id=user_id,
            company_id=company_id,
            priority=priority
        )

        app_logger.info(f"Company priority updated - user: {user_id}, company: {company_id}, priority: {priority}")

        return updated

    async def update_interested_jobs(
        self,
        user_id: str,
        company_id: str,
        job_ids: List[str]
    ) -> Dict[str, Any]:
        """Update the list of interested jobs at a company."""
        from melting.core.dao.jobs_dao import jobs_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        tracking = await user_relations_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        if job_ids:
            jobs = await jobs_dao.get_by_ids(job_ids)
            found_ids = {str(j["id"]) for j in jobs}
            missing_ids = set(job_ids) - found_ids

            if missing_ids:
                raise ValidationException(f"Job IDs not found: {', '.join(missing_ids)}")

            wrong_company = [
                str(j["id"]) for j in jobs
                if str(j["company_id"]) != str(company_id)
            ]
            if wrong_company:
                raise ValidationException(f"Jobs do not belong to this company: {', '.join(wrong_company)}")

        updated = await user_relations_dao.update_interested_jobs(
            user_id=user_id,
            company_id=company_id,
            job_ids=job_ids
        )

        app_logger.info(f"Interested jobs updated - user: {user_id}, company: {company_id}, jobs: {len(job_ids)}")

        return updated

    # ============================================
    # AUTO-UPDATE LOGIC
    # ============================================

    async def maybe_advance_status(self, user_id: str, company_id: str) -> Optional[Dict[str, Any]]:
        """
        Check contact statuses and auto-advance company status if appropriate.

        Called when email is sent, reply detected, or contact status updated.
        Only advances forward from researching/outreach_started states.
        """
        from melting.core.dao.user_relations_dao import user_relations_dao

        tracking = await user_relations_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            return None

        current_status = tracking["status"]

        if current_status not in AUTO_ADVANCE_STATUSES:
            return None

        contacts = await user_relations_dao.get_user_contacts_at_company(user_id, company_id)
        if not contacts:
            return None

        # Check for responded contacts -> in_conversation
        has_responded = any(c.get("status") == "responded" for c in contacts)
        if has_responded and current_status in ("researching", "outreach_started"):
            await user_relations_dao.update_company_status(
                user_id=user_id,
                company_id=company_id,
                status="in_conversation"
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
                "auto_update": True
            }

        # Check for outreach_sent contacts -> outreach_started
        has_outreach_sent = any(c.get("status") == "outreach_sent" for c in contacts)
        if has_outreach_sent and current_status == "researching":
            await user_relations_dao.update_company_status(
                user_id=user_id,
                company_id=company_id,
                status="outreach_started"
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
                "auto_update": True
            }

        return None

    # ============================================
    # ANALYTICS
    # ============================================

    async def get_stats(self, user_id: str) -> Dict[str, Any]:
        """Get pipeline analytics for a user."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        pipeline_summary = await user_relations_dao.get_pipeline_summary(user_id)

        for status in VALID_COMPANY_STATUSES:
            if status not in pipeline_summary:
                pipeline_summary[status] = 0

        total_companies = sum(pipeline_summary.values())

        # After the loop above, all statuses are guaranteed to exist in pipeline_summary
        responded_count = (
            pipeline_summary["in_conversation"] +
            pipeline_summary["interviewing"] +
            pipeline_summary["offer"]
        )
        outreach_count = (
            responded_count +
            pipeline_summary["outreach_started"] +
            pipeline_summary["rejected"]
        )

        response_rate = responded_count / outreach_count if outreach_count > 0 else 0.0

        by_priority = {}
        for priority in VALID_PRIORITIES:
            count = await user_relations_dao.get_pipeline_companies_count(
                user_id=user_id,
                priority=priority
            )
            by_priority[priority] = count

        return {
            "pipeline_summary": pipeline_summary,
            "total_companies": total_companies,
            "response_rate": round(response_rate, 3),
            "by_priority": by_priority
        }

    # ============================================
    # TRACKING ENTRY METHODS
    # ============================================

    async def track(
        self,
        user_id: str,
        company_id: str,
        status: str = "researching",
        notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """Start tracking a company (add to pipeline)."""
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.user_relations_dao import user_relations_dao

        if status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        result = await user_relations_dao.track_company(user_id, company_id, status, notes)

        app_logger.info(f"Company tracked - user: {user_id}, company: {company_id}, status: {status}")

        return result

    async def untrack(self, user_id: str, company_id: str) -> bool:
        """Remove company from pipeline."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        result = await user_relations_dao.untrack_company(user_id, company_id)

        app_logger.info(f"Company untracked - user: {user_id}, company: {company_id}")

        return result

    async def get_tracked(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all companies user is tracking."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        if status and status not in VALID_COMPANY_STATUSES:
            raise ValidationException(
                f"Invalid status: {status}. Valid: {', '.join(sorted(VALID_COMPANY_STATUSES))}"
            )

        return await user_relations_dao.get_user_companies(user_id, status)

    async def get_tracking_status(self, user_id: str, company_id: str) -> Optional[Dict[str, Any]]:
        """Get tracking status for a specific company."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        return await user_relations_dao.get_company_tracking(user_id, company_id)

    async def update_tracking(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        notes: Optional[str] = None,
        priority: Optional[str] = None
    ) -> Dict[str, Any]:
        """Update company tracking (status, notes, and/or priority)."""
        from melting.core.dao.user_relations_dao import user_relations_dao

        tracking = await user_relations_dao.get_company_tracking(user_id, company_id)
        if not tracking:
            raise ResourceNotFoundException("Company not in your pipeline")

        if status:
            await self.update_status(user_id, company_id, status)

        if priority:
            await self.update_priority(user_id, company_id, priority)

        if notes is not None:
            await user_relations_dao.update_company_tracking(user_id, company_id, notes=notes)

        return await user_relations_dao.get_company_tracking(user_id, company_id)


# Singleton instance
company_pipeline = CompanyPipeline()


def get_company_pipeline() -> CompanyPipeline:
    """Get the company pipeline singleton"""
    return company_pipeline
