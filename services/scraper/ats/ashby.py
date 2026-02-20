"""
Ashby ATS module.

Client + URL detection + job normalization for jobs.ashbyhq.com.
"""

import json
import os
from typing import Dict, List, Optional
from urllib.parse import urlparse

import httpx

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.infrastructure.rate_limiter import InMemoryRateLimiter

from .base import AtsMatch


def detect(url: str) -> Optional[AtsMatch]:
    """Detect if URL is an Ashby job board."""
    if not url:
        return None
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "ashbyhq.com" not in host:
        return None
    slug = parsed.path.strip("/").split("/")[0] if parsed.path.strip("/") else None
    if not slug:
        return None
    return AtsMatch(ats_type="ashby", slug=slug, url=f"https://jobs.ashbyhq.com/{slug}")


def normalize(jobs: List[dict], slug: str) -> List[dict]:
    """Convert Ashby job format to standard format."""
    normalized = []
    for job in jobs:
        location = job.get("location")
        if isinstance(location, dict):
            location = location.get("name")

        normalized.append({
            "title": job["title"],
            "application_url": job.get("hostedUrl") or f"https://jobs.ashbyhq.com/{slug}/{job['id']}",
            "location": location,
            "department": job.get("department"),
            "employment_type": job.get("employmentType"),
            "remote_status": None,
        })
    return normalized


class AshbyClient:
    """HTTP client for fetching jobs from Ashby's public API."""

    API_BASE = "https://api.ashbyhq.com/posting-api/job-board"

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

    def _extract_company_slug(self, ashby_url: str) -> str:
        parsed = urlparse(ashby_url)
        path = parsed.path.strip("/")
        return path.split("/")[0] if path else ""

    async def fetch_jobs(self, ashby_url: str) -> Dict:
        """
        Fetch jobs from Ashby's public REST API.

        Returns {"total_jobs": N, "jobs": [...], "company_slug": str}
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
            jobs = data["jobs"]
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
                    f"Rate limited by Ashby API. Retry after {retry_after} seconds.", e
                )
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Ashby jobs from {api_url}", e
            )
        except KeyError as e:
            raise ScraperException(
                f"Unexpected JSON structure in Ashby API response. Missing key: {e}", e
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch jobs from Ashby API for {company_slug}", e
            )

    async def fetch_company_website(self, ashby_url: str) -> Optional[str]:
        """Extract company website from Ashby job board HTML (window.__appData)."""
        await self._rate_limiter.acquire()

        try:
            client = await self._get_client()
            response = await client.get(
                ashby_url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            )
            response.raise_for_status()

            html = response.text

            start_idx = html.find('window.__appData = ')
            if start_idx == -1:
                logger.debug(f"No __appData found in Ashby page: {ashby_url}")
                return None

            json_start = start_idx + len('window.__appData = ')

            depth = 0
            json_end = json_start
            for i, c in enumerate(html[json_start:], json_start):
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        json_end = i + 1
                        break

            data = json.loads(html[json_start:json_end])

            organization = data.get('organization')
            if organization is None:
                logger.debug(f"No organization data in Ashby __appData: {ashby_url}")
                return None

            website = organization.get('publicWebsite')
            if website:
                logger.debug(f"Found Ashby company website: {website}")

            return website

        except Exception as e:
            logger.warning(f"Failed to fetch company website from Ashby: {ashby_url}: {e}")
            return None

    def _format_job_content(self, posting: Dict) -> str:
        """Format Ashby posting data into structured content."""
        sections = []

        comp_summary = posting.get("compensationTierSummary")
        if comp_summary:
            sections.append(f"Compensation: {comp_summary}")

        emp_type = posting.get("employmentType")
        if emp_type:
            formatted_type = emp_type.replace("_", "-").title()
            sections.append(f"Employment Type: {formatted_type}")

        dept = posting.get("departmentName")
        if dept:
            sections.append(f"Department: {dept}")

        location = posting.get("locationName")
        if location:
            sections.append(f"Location: {location}")

        workplace = posting.get("workplaceType")
        is_remote = posting.get("isRemote")
        if workplace:
            sections.append(f"Work Type: {workplace}")
        elif is_remote is not None:
            sections.append(f"Remote: {'Yes' if is_remote else 'No'}")

        benefits = posting.get("compensationPhilosophyPlainText")
        if benefits:
            sections.append(f"Benefits: {benefits}")

        description = posting.get("descriptionPlainText")
        if description:
            sections.append(f"\nJob Description:\n{description}")

        return "\n".join(sections)

    async def fetch_job_content(self, job_url: str) -> Dict:
        """Fetch job content via HTTP (Ashby embeds data in window.__appData)."""
        await self._rate_limiter.acquire()

        client = await self._get_client()
        response = await client.get(
            job_url,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        )
        response.raise_for_status()

        html = response.text

        start_idx = html.find('window.__appData = ')
        if start_idx == -1:
            raise ScraperException(f"No __appData found in Ashby page: {job_url}")

        json_start = start_idx + len('window.__appData = ')

        depth = 0
        json_end = json_start
        for i, c in enumerate(html[json_start:], json_start):
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    json_end = i + 1
                    break

        data = json.loads(html[json_start:json_end])
        posting = data['posting']

        content = self._format_job_content(posting)

        return {
            "content": content,
            "content_type": "text",
            "title": posting.get("title"),
            "location": posting.get("locationName"),
        }


client = AshbyClient()
