"""Scraper State Data Access Object"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from melting.core.dao.base_dao import BaseDAO


class ScraperStateDAO(BaseDAO):
    """Data access object for scraper_state table"""

    async def get_last_run(self, scraper_name: str) -> Optional[Dict[str, Any]]:
        """
        Get the last run state for a scraper.

        Args:
            scraper_name: Name of the scraper (e.g., 'startups_gallery')

        Returns:
            Scraper state dict or None if not found
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT * FROM scraper_state
                WHERE scraper_name = $1
                """,
                scraper_name
            )
            return dict(row) if row else None

        return await self._execute_query(query, "Failed to get scraper state")

    async def update_last_run(
        self,
        scraper_name: str,
        items_processed: int,
        items_queued: int = 0
    ) -> None:
        """
        Update the last run time and stats for a scraper.

        Uses upsert to handle both new and existing scrapers.

        Args:
            scraper_name: Name of the scraper
            items_processed: Number of items processed in this run
            items_queued: Number of items queued for enrichment
        """
        async def query(conn):
            await conn.execute(
                """
                INSERT INTO scraper_state (
                    scraper_name, last_successful_run_at, items_processed, items_queued
                )
                VALUES ($1, NOW(), $2, $3)
                ON CONFLICT (scraper_name) DO UPDATE
                SET last_successful_run_at = NOW(),
                    items_processed = $2,
                    items_queued = $3,
                    updated_at = NOW()
                """,
                scraper_name,
                items_processed,
                items_queued
            )

        await self._execute_query(query, "Failed to update scraper state")

    async def get_cutoff_time(
        self,
        scraper_name: str,
        default_hours_ago: int = 24
    ) -> datetime:
        """
        Get the cutoff time for incremental scraping.

        Returns the last_successful_run_at if available,
        otherwise returns now - default_hours_ago.

        Args:
            scraper_name: Name of the scraper
            default_hours_ago: Default hours to look back if no previous run

        Returns:
            Cutoff datetime for filtering items
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT last_successful_run_at FROM scraper_state
                WHERE scraper_name = $1
                """,
                scraper_name
            )
            if row and row['last_successful_run_at']:
                dt = row['last_successful_run_at']
                # Ensure timezone-aware (UTC)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt

            # No previous run - return default cutoff
            cutoff = await conn.fetchval(
                "SELECT NOW() - make_interval(hours => $1)",
                default_hours_ago
            )
            # Ensure timezone-aware (UTC)
            if cutoff.tzinfo is None:
                cutoff = cutoff.replace(tzinfo=timezone.utc)
            return cutoff

        return await self._execute_query(query, "Failed to get cutoff time")

    async def get_all_states(self) -> list[Dict[str, Any]]:
        """
        Get state for all scrapers.

        Returns:
            List of all scraper states
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT * FROM scraper_state
                ORDER BY updated_at DESC
                """
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get all scraper states")

    async def reset_scraper(self, scraper_name: str, hours_ago: int = 24) -> None:
        """
        Reset a scraper's last run time (useful for re-processing).

        Args:
            scraper_name: Name of the scraper
            hours_ago: Set last_successful_run_at to this many hours ago
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE scraper_state
                SET last_successful_run_at = NOW() - make_interval(hours => $2),
                    items_processed = 0,
                    items_queued = 0,
                    updated_at = NOW()
                WHERE scraper_name = $1
                """,
                scraper_name,
                hours_ago
            )

        await self._execute_query(query, "Failed to reset scraper state")


# Global singleton instance
scraper_state_dao = ScraperStateDAO()
