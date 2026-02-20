"""
Y Combinator ATS module.

Client + URL detection + job normalization for ycombinator.com/companies.
"""

import html as html_lib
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
    """Detect if URL is a YC company jobs page."""
    if not url:
        return None
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "ycombinator.com" not in host and "workatastartup.com" not in host:
        return None
    path_parts = parsed.path.strip("/").split("/")
    if len(path_parts) >= 2 and path_parts[0] == "companies":
        slug = path_parts[1]
        return AtsMatch(
            ats_type="yc",
            slug=slug,
            url=f"https://www.ycombinator.com/companies/{slug}/jobs",
        )
    return None


def normalize(jobs: List[dict], slug: str) -> List[dict]:
    """Convert YC job format to standard format."""
    normalized = []
    for job in jobs:
        scraper_metadata = {}
        if job.get("salaryRange"):
            scraper_metadata["salary_range"] = job["salaryRange"]
        if job.get("equityRange"):
            scraper_metadata["equity_range"] = job["equityRange"]
        if job.get("visa"):
            scraper_metadata["visa_sponsorship"] = job["visa"]
        if job.get("minExperience"):
            scraper_metadata["min_experience"] = job["minExperience"]
        if job.get("skills"):
            scraper_metadata["skills"] = job["skills"]

        normalized.append({
            "title": job["title"],
            "application_url": f"https://www.ycombinator.com{job['url']}",
            "location": job.get("location"),
            "department": job.get("prettyRole"),
            "employment_type": job.get("type"),
            "remote_status": None,
            "scraper_metadata": scraper_metadata if scraper_metadata else None,
        })
    return normalized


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
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _extract_company_slug(self, yc_url: str) -> str:
        parsed = urlparse(yc_url)
        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) >= 2 and path_parts[0] == "companies":
            return path_parts[1]
        return ""

    async def fetch_jobs(self, yc_url: str) -> Dict:
        """
        Fetch jobs from YC company page by extracting embedded JSON.

        Returns {"jobs": [...], "total_jobs": N, "company_website": str}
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

            match = re.search(r'data-page="([^"]+)"', response.text)
            if not match:
                logger.info(f"No job data found on YC page: {yc_url}")
                return {"jobs": [], "total_jobs": 0}

            raw_json = html_lib.unescape(match.group(1))
            data = json.loads(raw_json)

            jobs = data["props"]["jobPostings"]
            company = data["props"].get("company")
            company_website = company.get("website") if company else None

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
                f"HTTP {e.response.status_code} error fetching YC jobs from {yc_url}", e
            )
        except (KeyError, json.JSONDecodeError) as e:
            raise ScraperException(f"Failed to parse YC job data from {yc_url}", e)
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(f"Failed to fetch jobs from YC for {company_slug}", e)

    def _format_job_content(self, data: Dict) -> str:
        """Format YC JSON-LD data into structured content."""
        sections = []

        base_salary = data.get("baseSalary")
        if base_salary:
            value = base_salary.get("value")
            if value:
                min_val = value.get("minValue")
                max_val = value.get("maxValue")
                currency = base_salary.get("currency") or "USD"
                if min_val and max_val:
                    sections.append(f"Salary: ${min_val:,} - ${max_val:,} {currency}")
                elif min_val:
                    sections.append(f"Salary: ${min_val:,}+ {currency}")

        emp_type = data.get("employmentType")
        if emp_type:
            formatted_type = emp_type.replace("_", " ").title()
            sections.append(f"Employment Type: {formatted_type}")

        location_type = data.get("jobLocationType")
        if location_type == "TELECOMMUTE":
            sections.append("Remote: Available")

        location = None
        job_locations = data.get('jobLocation')
        if isinstance(job_locations, list) and job_locations:
            address = job_locations[0].get('address')
            if address:
                locality = address.get('addressLocality')
                region = address.get('addressRegion')
                if locality and region:
                    location = f"{locality}, {region}"
                elif locality:
                    location = locality
        if location:
            sections.append(f"Location: {location}")

        experience = data.get("experienceRequirements")
        if experience:
            sections.append(f"Experience: {experience}")

        skills = data.get("skills")
        if skills:
            skill_list = skills if isinstance(skills, list) else [skills]
            sections.append(f"Skills: {', '.join(skill_list)}")

        benefits = data.get("jobBenefits")
        if benefits:
            sections.append(f"Benefits: {benefits}")

        description = data.get("description")
        if description:
            sections.append(f"\nJob Description:\n{description}")

        return "\n".join(sections)

    async def fetch_job_content(self, job_url: str) -> Dict:
        """Fetch job content via HTTP (YC embeds JSON-LD for SEO)."""
        await self._rate_limiter.acquire()

        client = await self._get_client()
        response = await client.get(
            job_url,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        )
        response.raise_for_status()

        html_text = response.text

        match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html_text, re.DOTALL)
        if not match:
            raise ScraperException(f"No ld+json found in YC page: {job_url}")

        data = json.loads(match.group(1))

        location = None
        job_locations = data.get('jobLocation')
        if isinstance(job_locations, list) and job_locations:
            address = job_locations[0].get('address')
            if address:
                location = address.get('addressLocality')

        content = self._format_job_content(data)

        hiring_org = data.get("hiringOrganization")
        company = hiring_org.get("name") if hiring_org else None

        return {
            "content": content,
            "content_type": "html",
            "title": data.get("title"),
            "location": location,
            "company": company,
        }


client = YCClient()
