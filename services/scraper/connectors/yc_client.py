"""
Y Combinator job board HTTP client.
Fetches job listings by extracting embedded JSON from YC company pages.
"""
import html
import json
import os
import re
from typing import Dict, Optional
from urllib.parse import urlparse

import httpx

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.infrastructure.rate_limiter import InMemoryRateLimiter


class YCClient:
    """HTTP client for fetching jobs from Y Combinator company pages."""

    BASE_URL = "https://www.ycombinator.com/companies"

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

    def _extract_company_slug(self, yc_url: str) -> str:
        """Extract company slug from YC URL."""
        # https://www.ycombinator.com/companies/agave/jobs -> agave
        parsed = urlparse(yc_url)
        path_parts = parsed.path.strip("/").split("/")
        # Path: companies/{slug}/jobs
        if len(path_parts) >= 2 and path_parts[0] == "companies":
            return path_parts[1]
        return ""

    async def fetch_jobs(self, yc_url: str) -> Dict:
        """
        Fetch jobs from YC company page by extracting embedded JSON.

        YC embeds complete job data in a React component's data-page attribute.

        Args:
            yc_url: Full YC URL (e.g., 'https://www.ycombinator.com/companies/agave/jobs')

        Returns:
            Dict with:
                - jobs: List of job dicts from YC
                - total_jobs: Total job count

        Raises:
            ScraperException: On HTTP errors (except 404) or parsing failures

        Note:
            Returns empty result on 404 (company not on YC)
        """
        await self._rate_limiter.acquire()

        company_slug = self._extract_company_slug(yc_url)
        if not company_slug:
            raise ScraperException(f"Could not extract company slug from YC URL: {yc_url}")

        try:
            client = await self._get_client()
            response = await client.get(
                yc_url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            )
            response.raise_for_status()

            # Extract JSON from data-page attribute
            match = re.search(r'data-page="([^"]+)"', response.text)
            if not match:
                logger.info(f"No job data found on YC page: {yc_url}")
                return {"jobs": [], "total_jobs": 0}

            raw_json = html.unescape(match.group(1))
            data = json.loads(raw_json)

            jobs = data["props"]["jobPostings"]
            company = data["props"].get("company", {})
            company_website = company.get("website")

            logger.info(f"Fetched {len(jobs)} jobs from YC: {yc_url}")

            return {
                "jobs": jobs,
                "total_jobs": len(jobs),
                "company_website": company_website,
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.info(f"No YC company page found at {yc_url}")
                return {"jobs": [], "total_jobs": 0}
            elif e.response.status_code == 429:
                raise ScraperException(f"Rate limited by YC", e)
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching YC jobs from {yc_url}",
                e,
            )
        except (KeyError, json.JSONDecodeError) as e:
            raise ScraperException(
                f"Failed to parse YC job data from {yc_url}",
                e,
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch jobs from YC for {company_slug}",
                e,
            )

    def _format_job_content(self, data: Dict) -> str:
        """
        Format YC JSON-LD data into structured content for LLM extraction.

        Includes all available metadata fields that the LLM can parse.
        """
        sections = []

        # Salary from baseSalary (Schema.org MonetaryAmount)
        base_salary = data.get("baseSalary")
        if isinstance(base_salary, dict):
            value = base_salary.get("value", {})
            if isinstance(value, dict):
                min_val = value.get("minValue")
                max_val = value.get("maxValue")
                currency = base_salary.get("currency", "USD")
                if min_val and max_val:
                    sections.append(f"Salary: ${min_val:,} - ${max_val:,} {currency}")
                elif min_val:
                    sections.append(f"Salary: ${min_val:,}+ {currency}")

        # Employment type
        emp_type = data.get("employmentType")
        if emp_type:
            formatted_type = emp_type.replace("_", " ").title()
            sections.append(f"Employment Type: {formatted_type}")

        # Remote policy (jobLocationType: "TELECOMMUTE" means remote available)
        location_type = data.get("jobLocationType")
        if location_type == "TELECOMMUTE":
            sections.append("Remote: Available")

        # Location
        location = None
        job_locations = data.get('jobLocation', [])
        if isinstance(job_locations, list) and job_locations:
            address = job_locations[0].get('address', {})
            if isinstance(address, dict):
                locality = address.get('addressLocality')
                region = address.get('addressRegion')
                if locality and region:
                    location = f"{locality}, {region}"
                elif locality:
                    location = locality
        if location:
            sections.append(f"Location: {location}")

        # Experience requirements
        experience = data.get("experienceRequirements")
        if experience:
            sections.append(f"Experience: {experience}")

        # Skills
        skills = data.get("skills")
        if skills:
            if isinstance(skills, list):
                sections.append(f"Skills: {', '.join(skills)}")
            else:
                sections.append(f"Skills: {skills}")

        # Benefits
        benefits = data.get("jobBenefits")
        if benefits:
            sections.append(f"Benefits: {benefits}")

        # Main description (contains visa sponsorship, equity, and full details)
        description = data.get("description", "")
        if description:
            sections.append(f"\nJob Description:\n{description}")

        return "\n".join(sections)

    async def fetch_job_content(self, job_url: str) -> Dict:
        """
        Fetch job content via HTTP - no browser needed.

        YC embeds job data as JSON-LD (Schema.org JobPosting) for SEO.
        Extracts all available metadata including salary, experience,
        remote policy, skills, and benefits.
        """
        await self._rate_limiter.acquire()

        client = await self._get_client()
        response = await client.get(
            job_url,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        )
        response.raise_for_status()

        html_text = response.text

        # Find application/ld+json script tag
        match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html_text, re.DOTALL)
        if not match:
            raise ScraperException(f"No ld+json found in YC page: {job_url}")

        data = json.loads(match.group(1))

        # Extract location from array structure (YC uses array, not single object)
        location = None
        job_locations = data.get('jobLocation', [])
        if isinstance(job_locations, list) and job_locations:
            address = job_locations[0].get('address', {})
            if isinstance(address, dict):
                location = address.get('addressLocality')

        # Format content with all available metadata
        content = self._format_job_content(data)

        return {
            "content": content,
            "content_type": "html",
            "title": data.get("title"),
            "location": location,
            "company": data.get("hiringOrganization", {}).get("name"),
        }


# Singleton instance
yc_client = YCClient()
