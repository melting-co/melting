"""Manager for daily intelligence reports"""
from typing import Any, Dict

from melting.core.dao.daily_intelligence_dao import daily_intelligence_dao


class ReporterManager:
    """Manager for daily intelligence reports"""

    async def get_reports(self, limit: int) -> Dict[str, Any]:
        """
        Get daily intelligence reports.

        Args:
            limit: Max number of reports to return

        Returns:
            Dict with reports list and total_count
        """
        total_count = await daily_intelligence_dao.count_reports()

        # Return up to limit reports (or all if fewer exist)
        actual_limit = min(limit, total_count)
        reports = await daily_intelligence_dao.get_reports(limit=actual_limit)

        return {
            "reports": reports,
            "total_count": total_count,
        }


# Singleton instance
reporter_manager = ReporterManager()
