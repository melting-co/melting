"""
Lever job board HTTP client.
Fetches job listings from Lever's public JSON API.
"""
import json
import os
import re
from typing import Dict, Optional
from urllib.parse import urlparse

import httpx

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.infrastructure.rate_limiter import InMemoryRateLimiter


class LeverClient:
    """HTTP client for fetching jobs from Lever's public API."""

    # Lever's public API endpoint
    API_BASE = "https://api.lever.co/v0/postings"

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

    async def close(self) -> None:
        """Close the HTTP client connection."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _extract_company_slug(self, lever_url: str) -> str:
        """Extract company slug from Lever URL."""
        # https://jobs.lever.co/duffel -> duffel
        parsed = urlparse(lever_url)
        path = parsed.path.strip("/")
        return path.split("/")[0] if path else ""

    async def fetch_jobs(self, lever_url: str) -> Dict:
        """
        Fetch jobs from Lever's public JSON API.

        Uses https://api.lever.co/v0/postings/{company} which returns all jobs.

        Args:
            lever_url: Full Lever URL (e.g., 'https://jobs.lever.co/duffel')

        Returns:
            Dict with:
                - total_jobs: Total number of jobs
                - jobs: List of job dictionaries

        Raises:
            ScraperException: On HTTP errors (except 404) or parsing failures

        Note:
            Returns empty result on 404 (company doesn't use Lever)
        """
        await self._rate_limiter.acquire()

        company_slug = self._extract_company_slug(lever_url)
        if not company_slug:
            raise ScraperException(f"Could not extract company slug from Lever URL: {lever_url}")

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

            # API returns a list of job postings directly
            jobs = []
            for posting in data:
                # Extract location from categories
                categories = posting["categories"]
                location = categories.get("location")

                # Handle allLocations if available
                all_locations = categories.get("allLocations")
                if all_locations and not location:
                    location = ", ".join(all_locations)

                # Extract workplace type (remote/hybrid/onsite)
                workplace_type = None
                if posting.get("workplaceType"):
                    workplace_type = posting["workplaceType"].replace("_", " ").title()

                jobs.append({
                    "id": posting.get("id"),
                    "title": posting.get("text"),
                    "location": location,
                    "department": categories.get("department"),
                    "absolute_url": posting.get("hostedUrl") or posting.get("applyUrl"),
                    "employment_type": categories.get("commitment"),
                    "workplace_type": workplace_type,
                    "content": posting.get("descriptionPlain"),
                    "published_at": posting.get("createdAt"),
                })

            logger.info(f"Fetched {len(jobs)} jobs from Lever API: {lever_url}")

            return {"total_jobs": len(jobs), "jobs": jobs}

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.info(f"No Lever job board found at {lever_url}")
                return {"total_jobs": 0, "jobs": []}
            elif e.response.status_code == 429:
                retry_after = e.response.headers.get("Retry-After") or "unknown"
                raise ScraperException(
                    f"Rate limited by Lever API. Retry after {retry_after} seconds.",
                    e,
                )
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Lever jobs from {api_url}",
                e,
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch jobs from Lever API for {company_slug}",
                e,
            )

    async def fetch_company_website(self, lever_url: str) -> Optional[str]:
        """
        Extract company website from Lever job board HTML.

        Lever career pages include a "Home Page" link in the footer that
        points to the company's main website.

        Called by job_fetcher when multiple ATS candidates exist
        and we need to verify which one matches the target domain.

        Args:
            lever_url: Full Lever URL (e.g., 'https://jobs.lever.co/duffel')

        Returns:
            Company website URL (e.g., 'https://duffel.com') or None if not found
        """
        await self._rate_limiter.acquire()

        try:
            client = await self._get_client()
            response = await client.get(
                lever_url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            )
            response.raise_for_status()

            html = response.text

            # Look for "Home Page" link in footer
            match = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*>[^<]*Home Page</a>', html)
            if match is None:
                logger.debug(f"No Home Page link found in Lever page: {lever_url}")
                return None

            website = match.group(1)
            logger.debug(f"Found Lever company website: {website}")
            return website

        except Exception as e:
            logger.warning(f"Failed to fetch company website from Lever: {lever_url}: {e}")
            return None

    async def fetch_job_content(self, job_url: str) -> Dict:
        """
        Fetch job content via HTTP - no browser needed.

        Lever embeds job data as JSON-LD (Schema.org JobPosting) for SEO.
        """
        await self._rate_limiter.acquire()

        client = await self._get_client()
        response = await client.get(
            job_url,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        )
        response.raise_for_status()

        html = response.text

        # Find application/ld+json script tag
        match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL)
        if not match:
            raise ScraperException(f"No ld+json found in Lever page: {job_url}")

        data = json.loads(match.group(1))

        # Extract location from nested structure
        location = None
        job_location = data.get('jobLocation', {})
        if isinstance(job_location, dict):
            address = job_location.get('address', {})
            if isinstance(address, dict):
                location = address.get('addressLocality')

        return {
            "content": data.get("description", ""),
            "content_type": "html",
            "title": data.get("title"),
            "location": location,
            "company": data.get("hiringOrganization", {}).get("name"),
        }


# Singleton instance
lever_client = LeverClient()
