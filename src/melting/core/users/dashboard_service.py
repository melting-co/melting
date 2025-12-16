"""Service for dashboard statistics aggregation"""

from typing import Any, Dict

from melting.core.dao.dashboard_dao import dashboard_dao


class DashboardService:
    """Aggregates dashboard statistics across multiple domains for a user."""

    async def get_stats(self, user_id: str) -> Dict[str, Any]:
        """
        Get aggregated dashboard statistics for a user.

        Returns counts by status for:
        - Companies (from user_companies)
        - Jobs (from user_jobs)
        - Contacts (from user_contacts)
        - Messages (from email_messages)

        Plus recent activity (10 items) from all tracked entities.
        """
        companies_by_status = await dashboard_dao.get_companies_by_status(user_id)
        jobs_by_status = await dashboard_dao.get_jobs_by_status(user_id)
        contacts_by_status = await dashboard_dao.get_contacts_by_status(user_id)
        messages_by_status = await dashboard_dao.get_messages_by_status(user_id)
        recent_activity = await dashboard_dao.get_recent_activity(user_id, limit=10)

        return {
            "companies": {
                "total": sum(companies_by_status.values()),
                "by_status": companies_by_status,
            },
            "jobs": {
                "total": sum(jobs_by_status.values()),
                "by_status": jobs_by_status,
            },
            "contacts": {
                "total": sum(contacts_by_status.values()),
                "by_status": contacts_by_status,
            },
            "messages": {
                "total": sum(messages_by_status.values()),
                "by_status": messages_by_status,
            },
            "recent_activity": recent_activity,
        }


# Singleton instance
dashboard_service = DashboardService()
