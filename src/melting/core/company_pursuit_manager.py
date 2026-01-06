"""Manager for company pursuit orchestration.

IMPORTANT: This is a THIN orchestration layer. It coordinates other domains
but contains NO business logic for sequences, job lifecycle, or contact lifecycle itself.

- Job lifecycle (activities, timeline) → core/job_lifecycle.job_lifecycle_manager
- Contact outreach lifecycle → core/outreach/contact_lifecycle.contact_lifecycle_manager
- Basic entity tracking → core/tracking_manager.tracking_manager
- Sequences → core/outreach/sequence_manager
"""

from typing import Any, Dict, List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.sequences_dao import sequences_dao
from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger
from melting.core.job_lifecycle import job_lifecycle_manager
from melting.core.outreach.sequence_manager import (
    CreateSequenceRequest,
    sequence_manager,
)
from melting.core.outreach.sequence_templates import (
    PersonalizationLevel,
    SequenceTemplateType,
)


class CompanyPursuitManager:
    """
    Orchestrates the company pursuit flow.

    This is thin orchestration - all actual work is delegated to:
    - job_lifecycle_manager for job application workflow (activities, timeline)
    - contact_lifecycle_manager for contact outreach state
    - tracking_manager for basic entity tracking
    - sequence_manager for sequences
    """

    async def start_pursuit(
        self,
        user_id: str,
        company_id: str,
        job_ids: Optional[List[str]] = None,
        contact_ids: Optional[List[str]] = None,
        template_type: str = SequenceTemplateType.STANDARD_OUTREACH,
        personalization_level: str = PersonalizationLevel.LIGHT,
    ) -> Dict[str, Any]:
        """
        Start pursuing a company.

        This is the main entry point that:
        1. Marks company as being pursued
        2. Delegates to job_lifecycle_manager for jobs
        3. Delegates to outreach domain for sequence

        Args:
            user_id: The user ID
            company_id: The company ID
            job_ids: Jobs to track (optional)
            contact_ids: Contacts to enroll (optional)
            template_type: Sequence template to use
            personalization_level: Personalization level for sequence

        Returns:
            Summary of pursuit setup
        """
        # Verify company is tracked by user
        user_company = await companies_dao.get_user_company(user_id, company_id)
        if not user_company:
            raise ValidationException("Company not tracked by user")

        # Check if already pursuing
        if user_company["pursuit_active"]:
            raise ValidationException("Already pursuing this company")

        results: Dict[str, Any] = {
            "company_id": company_id,
            "pursuit_started": True,
            "jobs": None,
            "sequence": None,
            "enrollments": None,
        }

        # 1. Mark company as being pursued (DAO call - only DB operation here)
        await companies_dao.set_pursuit_active(
            user_id=user_id,
            company_id=company_id,
            active=True,
        )

        # 2. Delegate to job lifecycle manager for job tracking with activities
        if job_ids:
            job_result = await job_lifecycle_manager.add_jobs_to_pipeline(
                user_id=user_id,
                company_id=company_id,
                job_ids=job_ids,
                source="pursuit",
            )
            results["jobs"] = job_result

        # 3. Delegate to outreach domain for sequence creation
        sequence_request = CreateSequenceRequest(
            template_type=template_type,
            personalization_level=personalization_level,
        )
        sequence = await sequence_manager.create_sequence(
            user_id=user_id,
            company_id=company_id,
            request=sequence_request,
        )
        results["sequence"] = {
            "id": sequence.id,
            "name": sequence.name,
            "template_type": sequence.template_type,
            "status": sequence.status,
        }

        # 4. Delegate to outreach domain for enrollment
        if contact_ids:
            enrollment_result = await sequence_manager.enroll_contacts(
                user_id=user_id,
                company_id=company_id,
                contact_ids=contact_ids,
            )
            results["enrollments"] = enrollment_result

        app_logger.info(
            f"Started pursuit for user {user_id}, company {company_id}: "
            f"{len(job_ids or [])} jobs, {len(contact_ids or [])} contacts"
        )

        return results

    async def get_pursuit_status(
        self,
        user_id: str,
        company_id: str,
    ) -> Dict[str, Any]:
        """
        Get the current pursuit status for a company.

        Aggregates status from pipeline and outreach domains.
        """
        # Get company info with pursuit status
        user_company = await companies_dao.get_user_company(user_id, company_id)
        if not user_company:
            raise ValidationException("Company not tracked")

        result: Dict[str, Any] = {
            "company_id": company_id,
            "pursuit_active": user_company["pursuit_active"],
            "pursuit_started_at": user_company["pursuit_started_at"],
            "jobs": None,
            "sequence": None,
        }

        if not result["pursuit_active"]:
            return result

        # Aggregate from job lifecycle manager
        jobs = await job_lifecycle_manager.get_tracked_jobs_for_company(
            user_id=user_id,
            company_id=company_id,
        )
        result["jobs"] = {
            "count": len(jobs),
            "by_status": self._group_jobs_by_status(jobs),
        }

        # Aggregate from outreach domain
        sequence_data = await sequence_manager.get_sequence_with_enrollments(
            user_id=user_id,
            company_id=company_id,
        )
        if sequence_data:
            result["sequence"] = {
                "id": sequence_data["sequence"]["id"],
                "status": sequence_data["sequence"]["status"],
                "stats": sequence_data["stats"],
                "enrollment_count": len(sequence_data["enrollments"]),
            }

        return result

    async def stop_pursuit(
        self,
        user_id: str,
        company_id: str,
        delete_sequence: bool = False,
    ) -> Dict[str, Any]:
        """
        Stop pursuing a company.

        Optionally deletes the sequence (enrollments will be lost).
        Jobs remain tracked.

        Args:
            user_id: The user ID
            company_id: The company ID
            delete_sequence: Whether to delete the sequence

        Returns:
            Summary of what was stopped
        """
        # Mark as not pursuing (DAO call)
        await companies_dao.set_pursuit_active(
            user_id=user_id,
            company_id=company_id,
            active=False,
        )

        result = {
            "pursuit_stopped": True,
            "sequence_deleted": False,
        }

        # Optionally delegate deletion to outreach domain
        if delete_sequence:
            sequence = await sequence_manager.get_sequence_for_company(
                user_id=user_id,
                company_id=company_id,
            )
            if sequence:
                await sequence_manager.delete_sequence(
                    user_id=user_id,
                    company_id=company_id,
                )
                result["sequence_deleted"] = True

        app_logger.info(f"Stopped pursuit for user {user_id}, company {company_id}")

        return result

    async def add_from_hunt(
        self,
        user_id: str,
        company_id: str,
        job_ids: Optional[List[str]] = None,
        contact_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Add jobs and contacts from hunt results to an existing pursuit.

        If pursuit doesn't exist, creates one.

        Args:
            user_id: The user ID
            company_id: The company ID
            job_ids: Jobs to add
            contact_ids: Contacts to enroll

        Returns:
            Summary of additions
        """
        # Check if already pursuing
        user_company = await companies_dao.get_user_company(user_id, company_id)
        if not user_company:
            raise ValidationException("Company not tracked")

        results: Dict[str, Any] = {
            "jobs_added": None,
            "contacts_enrolled": None,
            "pursuit_created": False,
        }

        # Start pursuit if not already
        if not user_company["pursuit_active"]:
            await self.start_pursuit(
                user_id=user_id,
                company_id=company_id,
                job_ids=job_ids,
                contact_ids=contact_ids,
            )
            results["pursuit_created"] = True
            results["jobs_added"] = len(job_ids or [])
            results["contacts_enrolled"] = len(contact_ids or [])
            return results

        # Delegate to job lifecycle manager
        if job_ids:
            job_result = await job_lifecycle_manager.add_jobs_to_pipeline(
                user_id=user_id,
                company_id=company_id,
                job_ids=job_ids,
                source="hunt",
            )
            results["jobs_added"] = job_result["added_count"]

        # Delegate to outreach domain
        if contact_ids:
            enrollment_result = await sequence_manager.enroll_contacts(
                user_id=user_id,
                company_id=company_id,
                contact_ids=contact_ids,
            )
            results["contacts_enrolled"] = enrollment_result["enrolled_count"]

        return results

    async def get_pursued_companies(
        self,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Get all companies user is actively pursuing.

        Returns summary info for each.
        """
        companies = await companies_dao.get_active_pursuits(user_id)

        results = []
        for company in companies:
            company_id = str(company["id"])

            # Get sequence stats from outreach domain
            sequence = await sequences_dao.get_sequence_for_company(
                user_id, company_id
            )

            results.append({
                "company_id": company_id,
                "company_name": company["name"],
                "pursuit_started_at": company["pursuit_started_at"],
                "pending_drafts": sequence.pending_draft_count if sequence else 0,
                "sequence_status": sequence.status if sequence else None,
            })

        return results

    def _group_jobs_by_status(self, jobs: List[Dict]) -> Dict[str, int]:
        """Group jobs by status for summary."""
        counts: Dict[str, int] = {}
        for job in jobs:
            status = job["status"]
            counts[status] = counts.get(status, 0) + 1
        return counts


# Singleton instance
company_pursuit_manager = CompanyPursuitManager()
