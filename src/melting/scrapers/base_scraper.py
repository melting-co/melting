"""
Base Scraper - Abstract Base Class for All Intelligence Scrapers

Provides the template method pattern for incremental scraping:
1. Get last run time from scraper_state
2. Call scrape_items() (source-specific implementation)
3. Update scraper_state

Each scraper implements:
- scraper_name: Unique identifier
- scrape_items(): Scrape items newer than cutoff, returning items WITH domains
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, List

from melting.core.dao.scraper_state_dao import scraper_state_dao
from melting.core.infrastructure.logging import app_logger


class BaseScraper(ABC):
    """
    Abstract base class for all intelligence scrapers.

    Implements the template method pattern where run_incremental_scrape()
    is the template method and subclasses implement scrape_items().
    """

    @property
    @abstractmethod
    def scraper_name(self) -> str:
        """
        Unique name for this scraper (e.g., 'startups_gallery').

        Used for:
        - scraper_state table lookups
        - Logging
        - Source attribution in enrichment_queue
        """

    @abstractmethod
    async def scrape_items(self, cutoff_time: datetime) -> List[Dict[str, Any]]:
        """
        Scrape items newer than cutoff time.

        Each scraper is responsible for extracting domains during scraping
        to allow efficient resource management (e.g., browser reuse).

        Args:
            cutoff_time: Only return items newer than this time

        Returns:
            List of item dicts with:
            - name: Company name
            - domain: Company domain (required)
            - source: Source identifier (e.g., 'startups_gallery_news')
            - event_date: datetime of the event/posting
            - Any additional source-specific fields

            Items without domains should be excluded.
        """

    async def run_incremental_scrape(self) -> List[Dict[str, Any]]:
        """
        Run incremental scrape for this source.

        This is the template method that orchestrates the scraping process:
        1. Get last run time from scraper_state
        2. Call scrape_items() (source-specific, returns items with domains)
        3. Update scraper_state with results

        Returns:
            List of items with domains ready for queueing
        """
        app_logger.info(f"[{self.scraper_name}] Starting incremental scrape")

        # 1. Get cutoff time from database
        cutoff_time = await scraper_state_dao.get_cutoff_time(
            self.scraper_name,
            default_hours_ago=24
        )
        app_logger.info(f"[{self.scraper_name}] Cutoff time: {cutoff_time}")

        # 2. Scrape items with domains (source-specific implementation)
        items = await self.scrape_items(cutoff_time)
        app_logger.info(f"[{self.scraper_name}] Found {len(items)} items with domains")

        # 3. Update scraper state
        await scraper_state_dao.update_last_run(
            scraper_name=self.scraper_name,
            items_processed=len(items),
            items_queued=len(items)
        )

        app_logger.info(f"[{self.scraper_name}] Scrape complete")

        return items
