"""
CompanyTrackingManager - V2

Manages user's relationship with companies.

Owns the company_tracking table and orchestrates pursuit operations
that span job_tracking and contact_tracking.

V2 Design:
- Clean separation from entity ops (company_manager handles company entities)
- Interest levels: interested, priority, paused, not_interested
- Aggregates pursuit status from job_tracking + contact_tracking
"""

from collections import Counter
from typing import List, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.company_tracking_dao import (
    INTEREST_LEVELS,
    company_tracking_dao,
)
from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.job_tracking_dao import job_tracking_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.companies import (
    CompanyTrackingResponse,
    ContactStats,
    JobStats,
    PursuitStatus,
    TimelineActivity,
    TrackedCompanyWithDetails,
    TrackedCompanyWithStats,
    TrackingCounts,
)
from melting.infra.logging import app_logger


class CompanyTrackingManager:
    """
    Business logic for company tracking operations.

    Handles:
    - Company tracking (add/remove from user's list)
    - Interest level management
    - Pursuit status aggregation (jobs + contacts at company)
    - Unified timeline (job + contact activities)
    """

    # =========================================================================
    # COMPANY TRACKING (owns company_tracking table)
    # =========================================================================

    async def track_company(
        self,
        user_id: str,
        company_id: str,
        interest_level: str = "interested",
        notes: Optional[str] = None,
    ) -> CompanyTrackingResponse:
        """
        Start tracking a company.

        Args:
            user_id: User UUID
            company_id: Company UUID
            interest_level: Interest level (interested/priority/paused/not_interested)
            notes: Optional initial notes

        Returns:
            CompanyTrackingResponse with tracking record

        Raises:
            ResourceNotFoundException: Company not found
            ValidationException: Invalid interest level
        """
        # Validate interest level
        if interest_level not in INTEREST_LEVELS:
            raise ValidationException(
                f"Invalid interest level '{interest_level}'. "
                f"Valid: {', '.join(sorted(INTEREST_LEVELS))}"
            )

        # Verify company exists
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        # Create or update tracking (idempotent via upsert)
        tracking = await company_tracking_dao.track_company(
            user_id=user_id,
            company_id=company_id,
            interest_level=interest_level,
            notes=notes,
        )

        app_logger.info(f"Company tracked: {company_id} for user {user_id}")

        return CompanyTrackingResponse.from_tracking(tracking)

    async def untrack_company(
        self,
        user_id: str,
        company_id: str,
    ) -> bool:
        result = await company_tracking_dao.untrack_company(user_id, company_id)
        if result:
            app_logger.info(f"Company untracked: {company_id} for user {user_id}")

        return result

    async def update_interest_level(
        self,
        user_id: str,
        company_id: str,
        interest_level: str,
    ) -> CompanyTrackingResponse:
        """Update interest level for a company -- (interested/priority/paused/not_interested)"""
        # Validate interest level
        if interest_level not in INTEREST_LEVELS:
            raise ValidationException(
                f"Invalid interest level '{interest_level}'. "
                f"Valid: {', '.join(sorted(INTEREST_LEVELS))}"
            )

        # Update tracking
        tracking = await company_tracking_dao.update_tracking(
            user_id=user_id,
            company_id=company_id,
            interest_level=interest_level,
        )

        if not tracking:
            raise ValidationException("Company not tracked")

        app_logger.info(
            f"Company interest level updated: {company_id} -> {interest_level}"
        )

        return CompanyTrackingResponse.from_tracking(tracking)

    async def update_notes(
        self,
        user_id: str,
        company_id: str,
        notes: str,
    ) -> CompanyTrackingResponse:
        """Update notes about a company."""
        tracking = await company_tracking_dao.update_tracking(
            user_id=user_id,
            company_id=company_id,
            notes=notes,
        )

        if not tracking:
            raise ValidationException("Company not tracked")

        return CompanyTrackingResponse.from_tracking(tracking)

    async def get_tracked_company(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[CompanyTrackingResponse]:
        """Get tracking record for a company."""
        tracking = await company_tracking_dao.get_tracked_company(user_id, company_id)

        if not tracking:
            return None

        return CompanyTrackingResponse.from_tracking(tracking)

    async def get_tracked_companies(
        self,
        user_id: str,
        interest_level: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[TrackedCompanyWithDetails]:
        """
        Get all tracked companies, optionally filtered by interest level.

        Returns TrackedCompanyWithDetails with both tracking fields and company details.
        """
        # Validate interest level if provided
        if interest_level is not None and interest_level not in INTEREST_LEVELS:
            raise ValidationException(
                f"Invalid interest level '{interest_level}'. "
                f"Valid: {', '.join(sorted(INTEREST_LEVELS))}"
            )

        rows = await company_tracking_dao.get_tracked_companies(
            user_id=user_id,
            interest_level=interest_level,
            limit=limit,
            offset=offset,
        )
        return [TrackedCompanyWithDetails.from_row(row) for row in rows]

    async def get_tracking_counts(self, user_id: str) -> TrackingCounts:
        """Get counts by interest level."""
        counts = await company_tracking_dao.get_tracked_companies_count(user_id)
        return TrackingCounts.from_dict(counts)

    async def get_tracked_companies_with_stats(
        self,
        user_id: str,
        interest_level: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[TrackedCompanyWithStats]:
        """
        Get all tracked companies with activity stats.

        More efficient than calling get_pursuit_status per company.
        Returns TrackedCompanyWithStats with activity stats inline.
        """
        # Validate interest level if provided
        if interest_level is not None and interest_level not in INTEREST_LEVELS:
            raise ValidationException(
                f"Invalid interest level '{interest_level}'. "
                f"Valid: {', '.join(sorted(INTEREST_LEVELS))}"
            )

        rows = await company_tracking_dao.get_tracked_companies_with_stats(
            user_id=user_id,
            interest_level=interest_level,
            limit=limit,
            offset=offset,
        )
        return [TrackedCompanyWithStats.from_row(row) for row in rows]

    # =========================================================================
    # PURSUIT STATUS (aggregates from job + contact tracking)
    # =========================================================================

    async def get_pursuit_status(
        self,
        user_id: str,
        company_id: str,
    ) -> PursuitStatus:
        """
        Get full pursuit status at a company.

        Aggregates data from:
        - company_tracking (this manager)
        - job_tracking_dao (jobs at this company)
        - contact_tracking_dao (contacts at this company)

        Raises:
            ValidationException: Company not tracked
        """
        # Get company tracking record
        tracking = await company_tracking_dao.get_tracked_company(user_id, company_id)
        if not tracking:
            raise ValidationException("Company not tracked")

        # Get jobs at this company
        jobs = await job_tracking_dao.get_tracked_jobs(
            user_id=user_id,
            company_id=company_id,
        )

        # Count jobs by status
        jobs_by_status = Counter(job["status"] for job in jobs)

        # Get contacts at this company
        contacts = await contact_tracking_dao.get_tracked_contacts(
            user_id=user_id,
            company_id=company_id,
        )

        # Count contacts by temperature and enrollment
        contacts_by_temperature = Counter(contact["temperature"] for contact in contacts)
        enrolled_count = sum(
            1 for contact in contacts
            if "sequence_id" in contact and contact["sequence_id"] is not None
        )

        return PursuitStatus(
            company_id=company_id,
            interest_level=tracking.interest_level,
            notes=tracking.notes,
            jobs=JobStats(
                total=len(jobs),
                by_status=dict(jobs_by_status),
            ),
            contacts=ContactStats(
                total=len(contacts),
                enrolled=enrolled_count,
                by_temperature=dict(contacts_by_temperature),
            ),
            tracked_at=tracking.tracked_at,
        )

    # =========================================================================
    # UNIFIED TIMELINE (merges job + contact activities)
    # =========================================================================

    async def get_company_timeline(
        self,
        user_id: str,
        company_id: str,
        limit: int = 50,
    ) -> List[TimelineActivity]:
        """
        Get unified timeline for company.

        Merges job_activities + contact_activities for jobs/contacts at this company,
        sorted by occurred_at DESC.
        """
        # Get job activities for this company
        job_activities = await job_tracking_dao.get_activities_for_company(
            user_id=user_id,
            company_id=company_id,
            limit=limit,
        )

        # Get contact activities for this company
        contact_activities = await contact_tracking_dao.get_activities_for_company(
            user_id=user_id,
            company_id=company_id,
            limit=limit,
        )

        # Convert to TimelineActivity models with source attribution
        all_activities: List[TimelineActivity] = []
        for activity in job_activities:
            all_activities.append(TimelineActivity.from_row(activity, source="job"))
        for activity in contact_activities:
            all_activities.append(TimelineActivity.from_row(activity, source="contact"))

        # Sort by occurred_at DESC and return top N
        all_activities.sort(key=lambda a: a.occurred_at, reverse=True)
        return all_activities[:limit]


# Singleton instance
company_tracking_manager = CompanyTrackingManager()
