"""
Dover ATS HTTP client.

Fetches jobs from Dover career pages (app.dover.com) via their public REST API.
"""

import os
import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.infrastructure.rate_limiter import InMemoryRateLimiter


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

    async def close(self) -> None:
        """Close the HTTP client connection."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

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

    def _extract_job_id_from_url(self, job_url: str) -> Tuple[str, str]:
        """
        Extract company slug and job ID from Dover job URL.

        Handles formats:
        - https://app.dover.com/apply/{company_slug}/{job_id}/

        Returns:
            Tuple of (company_slug, job_id)
        """
        parsed = urlparse(job_url)
        path = parsed.path.strip("/")

        # Expected format: apply/{company}/{job_id}
        match = re.match(r"apply/([^/]+)/([^/]+)", path)
        if match:
            return match.group(1), match.group(2)

        raise ScraperException(f"Could not extract job ID from Dover URL: {job_url}")

    def _format_job_content(self, data: Dict) -> str:
        """
        Format Dover API data into structured content for LLM extraction.

        Includes all available metadata fields that the LLM can parse.
        """
        sections = []

        # Compensation
        comp = data.get("compensation")
        if comp:
            lower = comp.get("lower_bound")
            upper = comp.get("upper_bound")
            currency = comp.get("currency_code", "USD")
            if lower and upper:
                sections.append(f"Salary: ${lower:,} - ${upper:,} {currency}")
            elif lower:
                sections.append(f"Salary: ${lower:,}+ {currency}")

            # Equity
            equity_lower = comp.get("equity_lower_bound")
            equity_upper = comp.get("equity_upper_bound")
            if equity_lower and equity_upper:
                sections.append(f"Equity: {equity_lower}% - {equity_upper}%")
            elif equity_lower:
                sections.append(f"Equity: {equity_lower}%+")

            # Employment type (FULL_TIME -> Full-Time)
            emp_type = comp.get("employment_type")
            if emp_type:
                formatted_type = emp_type.replace("_", "-").title()
                sections.append(f"Employment Type: {formatted_type}")

        # Location and remote policy from locations array
        locations = data.get("locations", [])
        location_parts = []
        remote_types = set()
        for loc in locations:
            name = loc.get("name", "")
            loc_type = loc.get("location_type", "")
            if loc_type:
                remote_types.add(loc_type)
            if loc_type == "REMOTE":
                location_parts.append(f"Remote ({name})" if name else "Remote")
            elif name:
                location_parts.append(name)

        if location_parts:
            sections.append(f"Location: {'; '.join(location_parts)}")

        # Work type summary
        if "REMOTE" in remote_types and "HYBRID" in remote_types:
            sections.append("Work Type: Remote or Hybrid")
        elif "REMOTE" in remote_types:
            sections.append("Work Type: Remote")
        elif "HYBRID" in remote_types:
            sections.append("Work Type: Hybrid")
        elif "ON_SITE" in remote_types:
            sections.append("Work Type: On-site")

        # Visa support
        visa_support = data.get("visa_support")
        if visa_support is not None:
            sections.append(f"Visa Sponsorship: {'Yes' if visa_support else 'No'}")

        # Main description
        description = data.get("user_provided_description", "")
        if description:
            sections.append(f"\nJob Description:\n{description}")

        return "\n".join(sections)

    async def fetch_job_content(self, job_url: str) -> Dict:
        """
        Fetch detailed job content from Dover API.

        Uses Dover's job detail API to get full job description.
        Extracts all available metadata including salary, equity,
        employment type, remote policy, and visa sponsorship.

        Args:
            job_url: Full Dover job URL (e.g., 'https://app.dover.com/apply/company/job_id/')

        Returns:
            Dict with:
                - content: Formatted job content with metadata
                - content_type: 'html'
                - title: Job title
                - location: Job location

        Raises:
            ScraperException: On HTTP errors or parsing failures
        """
        await self._rate_limiter.acquire()

        company_slug, job_id = self._extract_job_id_from_url(job_url)

        try:
            client = await self._get_client()
            headers = {"User-Agent": self.user_agent}

            # Get job detail from Dover's public application portal API
            # Note: /job/{id} requires auth, /inbound/application-portal-job/{id} is public
            response = await client.get(
                f"{self.BASE_URL}/inbound/application-portal-job/{job_id}",
                headers=headers,
            )
            response.raise_for_status()

            data = response.json()

            # Format content with all available metadata
            content = self._format_job_content(data)

            # Build location string from locations array (for return value)
            locations = data.get("locations", [])
            location_parts = []
            for loc in locations:
                name = loc.get("name", "")
                loc_type = loc.get("location_type", "")
                if loc_type == "REMOTE":
                    location_parts.append("Remote")
                elif name:
                    location_parts.append(name)
            location = "; ".join(location_parts) if location_parts else None

            logger.info(f"Fetched job content from Dover API: {job_url}")

            return {
                "content": content,
                "content_type": "html",
                "title": data.get("title"),
                "location": location,
                "company": data.get("client_name"),
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ScraperException(f"Job not found at {job_url}")
            elif e.response.status_code == 429:
                raise ScraperException(f"Rate limited by Dover API", e)
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Dover job from {job_url}",
                e,
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch job content from Dover: {job_url}",
                e,
            )


# Singleton instance
dover_client = DoverClient()
