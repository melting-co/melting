"""View layer for dashboard statistics aggregation"""

from typing import Any, Dict, List

from melting.core.dao.dashboard_dao import dashboard_dao
from melting.core.dao.notifications_dao import notifications_dao


class DashboardView:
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

    async def get_outreach_reports(self, user_id: str, days: int = 7) -> List[Dict[str, Any]]:
        """
        Get recent daily outreach reports for a user.

        Returns the last N days of daily outreach reports.
        Each report contains respondents, contacts needing follow-up, and dead leads.
        """
        return await notifications_dao.get_recent_by_type(
            user_id=user_id,
            notification_type="daily_outreach_report",
            days=days
        )


# Singleton instance
dashboard_view = DashboardView()
