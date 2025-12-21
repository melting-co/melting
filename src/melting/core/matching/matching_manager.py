"""
Matching manager for user<>entity scoring.

Calculates match scores between users and entities (contacts, jobs, companies).
Used by OutreachManager, PipelineManager, and CompanyManager for prioritization.

NOTE: This is a STUB. Scoring logic will be implemented when we design
the actual matching algorithms. For now, returns neutral scores (0).
"""

from typing import Any, Dict, List, Optional

from .models import CompanyMatch, ContactMatch, JobMatch


class MatchingManager:
    """
    Calculates match scores between users and entities.

    Used by:
    - OutreachManager: Prioritize which contacts to reach
    - PipelineManager: Rank jobs by fit
    - CompanyManager: Recommend companies to track

    NOTE: This is a STUB. All scoring methods return 0/neutral scores.
    Implement actual scoring logic when requirements are defined.
    """

    # =========================================================================
    # USER <> CONTACT
    # =========================================================================

    def score_contact(
        self,
        user: Dict[str, Any],
        contact: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> ContactMatch:
        """
        Score a contact's relevance to a user.

        STUB: Returns zero scores. Implement actual scoring logic later.
        """
        return ContactMatch(
            total=0.0,
            role_score=0.0,
            background_score=0.0,
            relationship_score=0.0,
        )

    def score_contacts(
        self,
        user: Dict[str, Any],
        contacts: List[Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Score and rank a list of contacts.

        STUB: Returns contacts in original order with zero scores.
        """
        result = []
        for contact in contacts:
            match = self.score_contact(user, contact, context)
            result.append(
                {
                    **contact,
                    "match_score": match.total,
                    "match_breakdown": {
                        "role": match.role_score,
                        "background": match.background_score,
                        "relationship": match.relationship_score,
                    },
                }
            )
        return result

    # =========================================================================
    # USER <> JOB
    # =========================================================================

    def score_job(self, user: Dict[str, Any], job: Dict[str, Any]) -> JobMatch:
        """
        Score a job's fit for a user.

        STUB: Returns zero scores. Implement actual scoring logic later.
        """
        return JobMatch(
            total=0.0,
            role_score=0.0,
            location_score=0.0,
            skills_score=0.0,
            salary_score=0.0,
        )

    def score_jobs(
        self, user: Dict[str, Any], jobs: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Score and rank a list of jobs.

        STUB: Returns jobs in original order with zero scores.
        """
        result = []
        for job in jobs:
            match = self.score_job(user, job)
            result.append(
                {
                    **job,
                    "match_score": match.total,
                    "match_breakdown": {
                        "role": match.role_score,
                        "location": match.location_score,
                        "skills": match.skills_score,
                        "salary": match.salary_score,
                    },
                }
            )
        return result

    # =========================================================================
    # USER <> COMPANY
    # =========================================================================

    def score_company(
        self, user: Dict[str, Any], company: Dict[str, Any]
    ) -> CompanyMatch:
        """
        Score a company's fit for a user.

        STUB: Returns zero scores. Implement actual scoring logic later.
        """
        return CompanyMatch(
            total=0.0,
            industry_score=0.0,
            size_score=0.0,
            location_score=0.0,
            tech_score=0.0,
        )

    def score_companies(
        self, user: Dict[str, Any], companies: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Score and rank a list of companies.

        STUB: Returns companies in original order with zero scores.
        """
        result = []
        for company in companies:
            match = self.score_company(user, company)
            result.append(
                {
                    **company,
                    "match_score": match.total,
                    "match_breakdown": {
                        "industry": match.industry_score,
                        "size": match.size_score,
                        "location": match.location_score,
                        "tech": match.tech_score,
                    },
                }
            )
        return result


# Singleton instance
matching_manager = MatchingManager()


def get_matching_manager() -> MatchingManager:
    """Get the matching manager singleton."""
    return matching_manager
