"""
Base scraper class for all ATS scrapers
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any
import httpx
from bs4 import BeautifulSoup

from melting.core.exceptions import SystemOperationException


class BaseScraper(ABC):
    """
    Abstract base class for all ATS scrapers

    Each scraper must implement:
    - can_handle(): Check if this scraper can handle a given URL
    - _parse_jobs(): Extract jobs from the HTML
    """

    def __init__(self, timeout: int = 30):
        """
        Initialize scraper

        Args:
            timeout: HTTP request timeout in seconds
        """
        self.timeout = timeout

    async def scrape(self, url: str) -> List[Dict[str, Any]]:
        """
        Scrape jobs from a career page URL

        Args:
            url: Career page URL to scrape

        Returns:
            List of job dicts with standardized fields:
            - title: Job title (required)
            - location: Job location (optional)
            - description: Job description (optional)
            - application_url: URL to apply (required)
            - scraper_source: Name of the scraper (e.g., "greenhouse")
            - scraper_metadata: Additional metadata as dict

        Raises:
            SystemOperationException: If scraping fails
        """
        html = await self._fetch_html(url)
        soup = BeautifulSoup(html, 'html.parser')
        jobs = await self._parse_jobs(soup, url)

        # Add scraper source to all jobs
        scraper_name = self.__class__.__name__.replace('Scraper', '').lower()
        for job in jobs:
            job['scraper_source'] = scraper_name
            if 'scraper_metadata' not in job:
                job['scraper_metadata'] = {}

        return jobs

    async def _fetch_html(self, url: str) -> str:
        """
        Fetch HTML from URL using httpx

        Args:
            url: URL to fetch

        Returns:
            HTML content as string

        Raises:
            SystemOperationException: If request fails
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(url)
                response.raise_for_status()
                return response.text
        except httpx.HTTPError as e:
            raise SystemOperationException(f"Failed to fetch career page", e)
        except Exception as e:
            raise SystemOperationException(f"Failed to fetch career page", e)

    @abstractmethod
    async def _parse_jobs(self, soup: BeautifulSoup, base_url: str) -> List[Dict[str, Any]]:
        """
        Parse jobs from BeautifulSoup object

        Must be implemented by subclasses to extract jobs from the specific ATS format.

        Args:
            soup: BeautifulSoup object with parsed HTML
            base_url: Base URL for constructing absolute URLs

        Returns:
            List of job dicts (before adding scraper_source)
        """
        pass

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """
        Check if this scraper can handle the given URL

        Must be implemented by subclasses to identify if they can scrape this URL.

        Args:
            url: Career page URL

        Returns:
            True if this scraper can handle the URL, False otherwise
        """
        pass
