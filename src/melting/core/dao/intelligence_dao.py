"""Intelligence Data Access Object for daily intelligence reports"""

import json
from datetime import date
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict


class IntelligenceDAO(BaseDAO):
    """Data access object for daily_intelligence_reports table"""

    async def create_or_update_report(
        self,
        report_date: date,
        companies_scraped: int,
        companies_matched: int,
        companies_enriched: int,
        jobs_discovered: int,
        companies: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Create or update daily intelligence report.

        Uses upsert to handle both new and existing reports.

        Args:
            report_date: Date of the report
            companies_scraped: Total companies found from sources
            companies_matched: Companies matched with Apollo
            companies_enriched: Companies successfully enriched
            jobs_discovered: Total jobs found across all companies
            companies: List of company data dicts

        Returns:
            Created/updated report
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO daily_intelligence_reports (
                    report_date, companies_scraped, companies_matched,
                    companies_enriched, jobs_discovered, companies
                )
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (report_date) DO UPDATE
                SET companies_scraped = $2,
                    companies_matched = $3,
                    companies_enriched = $4,
                    jobs_discovered = $5,
                    companies = $6,
                    updated_at = NOW()
                RETURNING *
                """,
                report_date,
                companies_scraped,
                companies_matched,
                companies_enriched,
                jobs_discovered,
                json.dumps(companies)
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to create/update daily report")

    async def get_report(self, report_date: date) -> Optional[Dict[str, Any]]:
        """
        Get report for a specific date.

        Args:
            report_date: Date to get report for

        Returns:
            Report dict or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM daily_intelligence_reports
                WHERE report_date = $1
                """,
                report_date
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to get daily report")

    async def get_reports(self, limit: int) -> List[Dict[str, Any]]:
        """
        Get reports ordered by date descending with enriched company data.

        Args:
            limit: Maximum number of reports to return

        Returns:
            List of reports ordered by date descending
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM daily_intelligence_reports
                ORDER BY report_date DESC
                LIMIT $1
                """,
                limit
            )
            reports = [row_to_dict(row) for row in rows]

            # Enrich companies with full data from companies table
            for report in reports:
                if report.get('companies'):
                    enriched_companies = []
                    for company in report['companies']:
                        company_id = company.get('company_id')
                        if company_id:
                            company_row = await conn.fetchrow(
                                "SELECT logo_url FROM companies WHERE id = $1",
                                company_id
                            )
                            if company_row:
                                company['logo_url'] = company_row['logo_url']
                        enriched_companies.append(company)
                    report['companies'] = enriched_companies

            return reports

        return await self._execute_query(query, "Failed to get reports")

    async def count_reports(self) -> int:
        """
        Get total count of reports.

        Returns:
            Total number of reports in database
        """
        async def query(conn):
            return await conn.fetchval(
                "SELECT COUNT(*) FROM daily_intelligence_reports"
            )

        return await self._execute_query(query, "Failed to count reports")

    async def get_stats_summary(self, days: int = 30) -> Dict[str, Any]:
        """
        Get aggregated statistics over a period.

        Args:
            days: Number of days to aggregate

        Returns:
            Dict with totals and averages
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) as total_reports,
                    COALESCE(SUM(companies_scraped), 0) as total_scraped,
                    COALESCE(SUM(companies_matched), 0) as total_matched,
                    COALESCE(SUM(companies_enriched), 0) as total_enriched,
                    COALESCE(SUM(jobs_discovered), 0) as total_jobs,
                    COALESCE(AVG(companies_scraped), 0)::int as avg_scraped_per_day,
                    COALESCE(AVG(companies_enriched), 0)::int as avg_enriched_per_day,
                    COALESCE(AVG(jobs_discovered), 0)::int as avg_jobs_per_day
                FROM daily_intelligence_reports
                WHERE report_date >= CURRENT_DATE - make_interval(days => $1)
                """,
                days
            )
            return row_to_dict(row) if row else {}

        return await self._execute_query(query, "Failed to get stats summary")

    async def get_today_report(self) -> Optional[Dict[str, Any]]:
        """
        Get today's report.

        Returns:
            Today's report or None if not created yet
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM daily_intelligence_reports
                WHERE report_date = CURRENT_DATE
                """
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to get today's report")

    async def increment_stats(
        self,
        report_date: date,
        companies_scraped_delta: int = 0,
        companies_matched_delta: int = 0,
        companies_enriched_delta: int = 0,
        jobs_discovered_delta: int = 0
    ) -> None:
        """
        Increment stats for a report (useful for streaming updates).

        Creates report if it doesn't exist.

        Args:
            report_date: Date of the report
            companies_scraped_delta: Amount to add to companies_scraped
            companies_matched_delta: Amount to add to companies_matched
            companies_enriched_delta: Amount to add to companies_enriched
            jobs_discovered_delta: Amount to add to jobs_discovered
        """
        async def query(conn):
            await conn.execute(
                """
                INSERT INTO daily_intelligence_reports (
                    report_date, companies_scraped, companies_matched,
                    companies_enriched, jobs_discovered
                )
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (report_date) DO UPDATE
                SET companies_scraped = daily_intelligence_reports.companies_scraped + $2,
                    companies_matched = daily_intelligence_reports.companies_matched + $3,
                    companies_enriched = daily_intelligence_reports.companies_enriched + $4,
                    jobs_discovered = daily_intelligence_reports.jobs_discovered + $5,
                    updated_at = NOW()
                """,
                report_date,
                companies_scraped_delta,
                companies_matched_delta,
                companies_enriched_delta,
                jobs_discovered_delta
            )

        await self._execute_query(query, "Failed to increment report stats")


# Global singleton instance
intelligence_dao = IntelligenceDAO()
