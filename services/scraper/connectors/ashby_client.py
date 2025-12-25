"""
Ashby job board HTTP client.
Fetches job listings from Ashby's public REST API.
"""
import os
from typing import Dict, Optional
from urllib.parse import urlparse

import httpx

from core.exceptions import ScraperException
from core.logging import logger
from core.rate_limiter import InMemoryRateLimiter


class AshbyClient:
    """HTTP client for fetching jobs from Ashby's public API."""

    # Ashby's public API endpoint
    API_BASE = "https://api.ashbyhq.com/posting-api/job-board"

    def __init__(self):
        self.timeout = 30.0
        contact_email = os.getenv("SYSTEM_GMAIL_EMAIL", "support@melting.live")
        self.user_agent = f"Melting Job Aggregator (contact: {contact_email})"

        # Thread-safe rate limiting (1 second min delay between requests)
        self._rate_limiter = InMemoryRateLimiter(min_delay_seconds=1.0)

        # Persistent client for connection reuse
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the persistent HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    def _extract_company_slug(self, ashby_url: str) -> str:
        """Extract company slug from Ashby URL."""
        # https://jobs.ashbyhq.com/ditto -> ditto
        parsed = urlparse(ashby_url)
        path = parsed.path.strip("/")
        return path.split("/")[0] if path else ""

    async def fetch_jobs(self, ashby_url: str) -> Dict:
        """
        Fetch jobs from Ashby's public REST API.

        Uses https://api.ashbyhq.com/posting-api/job-board/{company} which returns all jobs.

        Args:
            ashby_url: Full Ashby URL (e.g., 'https://jobs.ashbyhq.com/ditto')

        Returns:
            Dict with:
                - total_jobs: Total number of jobs
                - jobs: List of job dictionaries
                - company_slug: Company slug extracted from URL

        Raises:
            ScraperException: On HTTP errors (except 404) or parsing failures

        Note:
            Returns empty result on 404 (company doesn't use Ashby)
        """
        await self._rate_limiter.acquire()

        company_slug = self._extract_company_slug(ashby_url)
        if not company_slug:
            raise ScraperException(f"Could not extract company slug from Ashby URL: {ashby_url}")

        api_url = f"{self.API_BASE}/{company_slug}"

        try:
            client = await self._get_client()
            response = await client.get(
                api_url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            )
            response.raise_for_status()

            data = response.json()

            # API returns {"jobs": [...]} with all job postings
            jobs = data["jobs"]

            # Filter to only listed jobs (isListed field is always present in API response)
            listed_jobs = [job for job in jobs if job["isListed"]]

            logger.info(f"Fetched {len(listed_jobs)} jobs from Ashby API: {ashby_url}")

            return {
                "total_jobs": len(listed_jobs),
                "jobs": listed_jobs,
                "company_slug": company_slug,
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.info(f"No Ashby job board found at {ashby_url}")
                return {"total_jobs": 0, "jobs": [], "company_slug": ""}
            elif e.response.status_code == 429:
                retry_after = e.response.headers.get("Retry-After") or "unknown"
                raise ScraperException(
                    f"Rate limited by Ashby API. Retry after {retry_after} seconds.",
                    e,
                )
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Ashby jobs from {api_url}",
                e,
            )
        except KeyError as e:
            raise ScraperException(
                f"Unexpected JSON structure in Ashby API response. Missing key: {e}",
                e,
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch jobs from Ashby API for {company_slug}",
                e,
            )


# Singleton instance
ashby_client = AshbyClient()
