"""
Lever ATS module.

Client + URL detection + job normalization for jobs.lever.co.
"""

import json
import os
import re
from typing import Dict, List, Optional
from urllib.parse import urlparse

import httpx

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.infrastructure.rate_limiter import InMemoryRateLimiter

from .base import AtsMatch


def detect(url: str) -> Optional[AtsMatch]:
    """Detect if URL is a Lever job board."""
    if not url:
        return None
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "lever.co" not in host:
        return None
    slug = parsed.path.strip("/").split("/")[0] if parsed.path.strip("/") else None
    if not slug:
        return None
    return AtsMatch(ats_type="lever", slug=slug, url=f"https://jobs.lever.co/{slug}")


def normalize(jobs: List[dict], slug: str) -> List[dict]:
    """Convert Lever job format to standard format."""
    return [
        {
            "title": job["title"],
            "application_url": job["absolute_url"],
            "location": job.get("location"),
            "department": job.get("department"),
            "employment_type": job.get("employment_type"),
            "remote_status": job.get("workplace_type"),
            "description": job.get("description"),
        }
        for job in jobs
    ]


class LeverClient:
    """HTTP client for fetching jobs from Lever's public API."""

    API_BASE = "https://api.lever.co/v0/postings"

    def __init__(self):
        self.timeout = 30.0
        contact_email = os.getenv("SYSTEM_GMAIL_EMAIL", "support@melting.live")
        self.user_agent = f"Melting Job Aggregator (contact: {contact_email})"
        self._rate_limiter = InMemoryRateLimiter(min_delay_seconds=1.0)
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _extract_company_slug(self, lever_url: str) -> str:
        parsed = urlparse(lever_url)
        path = parsed.path.strip("/")
        return path.split("/")[0] if path else ""

    async def fetch_jobs(self, lever_url: str) -> Dict:
        """
        Fetch jobs from Lever's public JSON API.

        Returns {"total_jobs": N, "jobs": [...]}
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

            jobs = []
            for posting in data:
                categories = posting["categories"]
                location = categories.get("location")

                all_locations = categories.get("allLocations")
                if all_locations and not location:
                    location = ", ".join(all_locations)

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
                    f"Rate limited by Lever API. Retry after {retry_after} seconds.", e
                )
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Lever jobs from {api_url}", e
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch jobs from Lever API for {company_slug}", e
            )

    async def fetch_company_website(self, lever_url: str) -> Optional[str]:
        """Extract company website from Lever job board HTML (Home Page link)."""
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
        """Fetch job content via HTTP (Lever embeds JSON-LD for SEO)."""
        await self._rate_limiter.acquire()

        client = await self._get_client()
        response = await client.get(
            job_url,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        )
        response.raise_for_status()

        html = response.text

        match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL)
        if not match:
            raise ScraperException(f"No ld+json found in Lever page: {job_url}")

        data = json.loads(match.group(1))

        location = None
        job_location = data.get('jobLocation')
        if job_location:
            address = job_location.get('address')
            if address:
                location = address.get('addressLocality')

        hiring_org = data.get("hiringOrganization")
        company = hiring_org.get("name") if hiring_org else None

        return {
            "content": data["description"],
            "content_type": "html",
            "title": data.get("title"),
            "location": location,
            "company": company,
        }


client = LeverClient()
