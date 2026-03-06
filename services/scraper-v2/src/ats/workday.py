"""Workday ATS module."""

import os
import re
from typing import Dict, List, Optional
from urllib.parse import urlparse

import httpx

from src.exceptions import ScraperException
from src.logging_config import service_logger
from src.rate_limiter import InMemoryRateLimiter

from .base import AtsMatch

_WORKDAY_RE = re.compile(r"(\w[\w-]*)\.wd(\d+)\.myworkdayjobs\.com", re.IGNORECASE)
_LOCALE_RE = re.compile(r"^[a-zA-Z]{2}-[a-zA-Z]{2}$")


def _parse_workday_url(url: str) -> Optional[tuple]:
    """Parse Workday URL into (tenant, dc, site_id) or None."""
    parsed = urlparse(url)
    m = _WORKDAY_RE.search(parsed.netloc)
    if not m:
        return None
    tenant = m.group(1)
    dc = m.group(2)

    path_parts = [p for p in parsed.path.strip("/").split("/") if p]
    # Strip locale prefix (en-US, fr-FR, etc.)
    if path_parts and _LOCALE_RE.match(path_parts[0]):
        path_parts = path_parts[1:]

    # Skip internal API paths
    if path_parts and path_parts[0] == "wday":
        return None

    site_id = path_parts[0] if path_parts else None
    return (tenant, dc, site_id)


def detect(url: str) -> Optional[AtsMatch]:
    """Detect if URL is a Workday career page."""
    if not url:
        return None
    result = _parse_workday_url(url)
    if not result:
        return None
    tenant, dc, site_id = result
    if not site_id:
        return None
    return AtsMatch(
        ats_type="workday",
        slug=tenant,
        url=f"https://{tenant}.wd{dc}.myworkdayjobs.com/{site_id}",
    )


def normalize(jobs: List[dict], slug: str) -> List[dict]:
    """Convert Workday job format to standard format."""
    normalized = []
    for job in jobs:
        # Build application URL from injected base_url and site_id
        base_url = job["_base_url"]
        site_id = job["_site_id"]
        external_path = job["externalPath"]
        application_url = f"{base_url}/{site_id}{external_path}"

        # Build scraper_metadata for extra fields (same pattern as WTTJ/YC)
        scraper_metadata = {}
        if job.get("postedOn"):
            scraper_metadata["postedOn"] = job["postedOn"]
        if job.get("bulletFields"):
            scraper_metadata["bulletFields"] = job["bulletFields"]

        normalized.append({
            "title": job["title"],
            "application_url": application_url,
            "location": job.get("locationsText"),
            "department": None,
            "employment_type": job.get("timeType"),
            "remote_status": None,
            "scraper_metadata": scraper_metadata if scraper_metadata else None,
        })
    return normalized


class WorkdayClient:
    """HTTP client for Workday CXS API."""

    MAX_PER_PAGE = 20
    MAX_TOTAL = 2000  # Workday API caps results at 2000

    def __init__(self):
        self.timeout = 30.0
        contact_email = os.getenv("SYSTEM_GMAIL_EMAIL", "support@melting.live")
        self.user_agent = f"Melting Job Aggregator (contact: {contact_email})"
        self._rate_limiter = InMemoryRateLimiter(min_delay_seconds=0.5)
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _parse_url(self, url: str) -> tuple:
        """Extract (tenant, dc, site_id) from Workday URL."""
        result = _parse_workday_url(url)
        if not result or not result[2]:
            raise ScraperException(f"Could not parse Workday URL: {url}")
        return result

    async def fetch_jobs(self, workday_url: str) -> Dict:
        """Fetch all jobs from Workday CXS API with pagination."""
        await self._rate_limiter.acquire()

        tenant, dc, site_id = self._parse_url(workday_url)
        base_url = f"https://{tenant}.wd{dc}.myworkdayjobs.com"
        api_url = f"{base_url}/wday/cxs/{tenant}/{site_id}/jobs"

        all_jobs = []
        offset = 0
        total = None

        try:
            client = await self._get_client()

            while True:
                response = await client.post(
                    api_url,
                    headers={"Content-Type": "application/json", "User-Agent": self.user_agent},
                    json={"appliedFacets": {}, "limit": self.MAX_PER_PAGE, "offset": offset},
                )
                response.raise_for_status()

                data = response.json()
                postings = data["jobPostings"]

                if total is None:
                    total = min(data["total"], self.MAX_TOTAL)

                for posting in postings:
                    posting["_base_url"] = base_url
                    posting["_site_id"] = site_id

                all_jobs.extend(postings)
                offset += len(postings)

                if not postings or offset >= total:
                    break

                await self._rate_limiter.acquire()

            service_logger.info(f"Fetched {len(all_jobs)} jobs from Workday: {tenant}/{site_id}")
            return {"jobs": all_jobs, "total_jobs": len(all_jobs)}

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                service_logger.info(f"No Workday site found: {tenant}/{site_id}")
                return {"jobs": [], "total_jobs": 0}
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Workday jobs for {tenant}/{site_id}"
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(f"Failed to fetch jobs from Workday for {tenant}/{site_id}: {e}")

    async def fetch_job_content(self, job_url: str) -> Dict:
        """Fetch individual job content from Workday CXS API."""
        await self._rate_limiter.acquire()

        tenant, dc, site_id = self._parse_url(job_url)

        # Extract job path from URL (everything after siteId)
        # Career page: /{locale?}/{siteId}/job/Location/Title_ID
        # CXS API:     /wday/cxs/{tenant}/{siteId}/job/Location/Title_ID
        parsed = urlparse(job_url)
        path_parts = [p for p in parsed.path.strip("/").split("/") if p]
        if path_parts and _LOCALE_RE.match(path_parts[0]):
            path_parts = path_parts[1:]
        # path_parts: [siteId, "job", "Location", "Title_ID"]
        job_path = "/".join(path_parts[1:]) if len(path_parts) > 1 else ""

        base_url = f"https://{tenant}.wd{dc}.myworkdayjobs.com"
        api_url = f"{base_url}/wday/cxs/{tenant}/{site_id}/{job_path}"

        try:
            client = await self._get_client()
            response = await client.get(
                api_url,
                headers={"Content-Type": "application/json", "User-Agent": self.user_agent},
            )
            response.raise_for_status()
            data = response.json()

            # Extract from jobPostingInfo envelope
            job_info = data["jobPostingInfo"]

            return {
                "content": job_info.get("jobDescription"),
                "content_type": "html",
                "title": job_info.get("title"),
                "location": job_info.get("location"),
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ScraperException(f"Workday job not found: {job_url}")
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Workday job: {job_url}"
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(f"Failed to fetch Workday job content: {job_url}: {e}")


client = WorkdayClient()
