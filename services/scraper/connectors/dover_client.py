"""
Dover ATS HTTP client.

Fetches jobs from Dover career pages (app.dover.com) via their public REST API.
"""

import os
from typing import Dict, List, Optional
from urllib.parse import urlparse

import httpx

from core.exceptions import ScraperException
from core.logging import logger
from core.rate_limiter import InMemoryRateLimiter


class DoverClient:
    """HTTP client for fetching jobs from Dover career pages."""

    BASE_URL = "https://app.dover.com/api/v1"

    def __init__(self):
        self.timeout = 30.0
        contact_email = os.getenv("SYSTEM_GMAIL_EMAIL", "support@melting.live")
        self.user_agent = f"Melting Job Aggregator (contact: {contact_email})"
        self._rate_limiter = InMemoryRateLimiter(min_delay_seconds=1.0)
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the persistent HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    def _extract_company_slug(self, dover_url: str) -> str:
        """Extract company slug from Dover URL."""
        # https://app.dover.com/jobs/tinyfish -> tinyfish
        parsed = urlparse(dover_url)
        path_parts = parsed.path.strip("/").split("/")
        # Path: jobs/{slug} or apply/{slug}
        if len(path_parts) >= 2 and path_parts[0] in ("jobs", "apply"):
            return path_parts[1]
        return ""

    def _flatten_job_groups(self, job_groups: List[dict]) -> List[dict]:
        """
        Flatten job groups into a list of jobs with department attached.

        Jobs are returned nested in groups - we need to flatten and add
        the group name as the department field.
        """
        jobs = []
        for group in job_groups:
            department = group.get("name")  # "Engineering", "Ungrouped", etc.
            if department == "Ungrouped":
                department = None

            for job in group["jobs"]:
                if job["is_published"]:  # Filter unpublished
                    job["department"] = department  # Attach department
                    jobs.append(job)
        return jobs

    async def fetch_jobs(self, dover_url: str) -> Dict:
        """
        Fetch jobs from Dover API (2-step process).

        1. GET /careers-page-slug/{slug} -> get company_id
        2. GET /job-groups/{company_id}/job-groups -> get jobs

        Returns:
            Dict with:
                - jobs: List of job dicts (flattened with department)
                - total_jobs: Number of jobs found
                - company_website: Primary domain (for verification)
        """
        await self._rate_limiter.acquire()

        slug = self._extract_company_slug(dover_url)
        if not slug:
            raise ScraperException(f"Could not extract company slug from Dover URL: {dover_url}")

        try:
            client = await self._get_client()
            headers = {"User-Agent": self.user_agent}

            # Step 1: Get company info
            company_response = await client.get(
                f"{self.BASE_URL}/careers-page-slug/{slug}",
                headers=headers,
            )
            company_response.raise_for_status()
            company_data = company_response.json()

            company_id = company_data["id"]
            primary_domain = company_data.get("primary_domain")

            # Step 2: Get job groups
            jobs_response = await client.get(
                f"{self.BASE_URL}/job-groups/{company_id}/job-groups",
                headers=headers,
            )
            jobs_response.raise_for_status()
            job_groups = jobs_response.json()

            # Flatten groups and filter unpublished
            jobs = self._flatten_job_groups(job_groups)

            logger.info(f"Fetched {len(jobs)} jobs from Dover: {dover_url}")

            return {
                "jobs": jobs,
                "total_jobs": len(jobs),
                "company_website": primary_domain,
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.info(f"No Dover company page found at {dover_url}")
                return {"jobs": [], "total_jobs": 0}
            elif e.response.status_code == 429:
                raise ScraperException(f"Rate limited by Dover API for {dover_url}", e)
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Dover jobs from {dover_url}",
                e,
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch jobs from Dover for {slug}",
                e,
            )


# Singleton instance
dover_client = DoverClient()
