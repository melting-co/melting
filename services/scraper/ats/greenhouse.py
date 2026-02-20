"""
Greenhouse ATS module.

Client + URL detection + job normalization for greenhouse.io.
"""

import json
import os
import re
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import httpx

from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.infrastructure.rate_limiter import InMemoryRateLimiter

from .base import AtsMatch


def detect(url: str) -> Optional[AtsMatch]:
    """Detect if URL is a Greenhouse job board."""
    if not url:
        return None
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "greenhouse.io" not in host:
        return None

    path = parsed.path.strip("/")
    slug = path.split("/")[0] if path else None

    # Embed URL format: /embed/job_board?for={slug}
    if slug == "embed":
        params = parse_qs(parsed.query)
        if "for" in params and params["for"]:
            slug = params["for"][0]
        else:
            return None

    if not slug:
        return None
    return AtsMatch(ats_type="greenhouse", slug=slug, url=f"https://job-boards.greenhouse.io/{slug}")


def normalize(jobs: List[dict], slug: str) -> List[dict]:
    """Convert Greenhouse job format to standard format."""
    normalized = []
    for job in jobs:
        location = job["location"]
        location_name = location["name"] if location else None

        normalized.append({
            "title": job["title"],
            "application_url": job["absolute_url"],
            "location": location_name,
            "department": None,
            "employment_type": None,
            "remote_status": None,
        })
    return normalized


class GreenhouseClient:
    """HTTP client for fetching jobs from Greenhouse's public API."""

    API_BASE = "https://api.greenhouse.io/v1/boards"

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

    def _extract_company_slug(self, greenhouse_url: str) -> str:
        parsed = urlparse(greenhouse_url)
        path = parsed.path.strip("/")
        return path.split("/")[0] if path else ""

    async def fetch_jobs(self, greenhouse_url: str) -> Dict:
        """
        Fetch all jobs from Greenhouse's public REST API.

        Returns {"jobs": [...], "total_jobs": N}
        """
        await self._rate_limiter.acquire()

        company_slug = self._extract_company_slug(greenhouse_url)
        if not company_slug:
            raise ScraperException(f"Could not extract company slug from Greenhouse URL: {greenhouse_url}")

        api_url = f"{self.API_BASE}/{company_slug}/jobs"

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

            logger.info(f"Fetched {len(jobs)} jobs from Greenhouse API: {greenhouse_url}")

            return {"jobs": jobs, "total_jobs": len(jobs)}

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                logger.info(f"No Greenhouse job board found at {greenhouse_url}")
                return {"jobs": [], "total_jobs": 0}
            elif e.response.status_code == 429:
                retry_after = e.response.headers.get("Retry-After") or "unknown"
                raise ScraperException(
                    f"Rate limited by Greenhouse API. Retry after {retry_after} seconds.", e
                )
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching Greenhouse jobs from {api_url}", e
            )
        except KeyError as e:
            raise ScraperException(
                f"Unexpected JSON structure in Greenhouse API response. Missing key: {e}", e
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(
                f"Failed to fetch jobs from Greenhouse API for {company_slug}", e
            )

    async def fetch_job_content(self, job_url: str) -> Dict:
        """Fetch job content via HTTP (Greenhouse embeds data in window.__remixContext)."""
        await self._rate_limiter.acquire()

        client = await self._get_client()
        response = await client.get(
            job_url,
            headers={"User-Agent": self.user_agent},
            follow_redirects=True,
        )
        response.raise_for_status()

        html = response.text

        match = re.search(r'window\.__remixContext\s*=\s*(\{.*?\});\s*</script>', html, re.DOTALL)
        if not match:
            raise ScraperException(f"No __remixContext found in Greenhouse page: {job_url}")

        data = json.loads(match.group(1))

        job_post = data['state']['loaderData']['routes/$url_token_.jobs_.$job_post_id']['jobPost']

        full_content = ""
        if job_post.get("introduction"):
            full_content += job_post["introduction"] + "\n\n"
        if job_post.get("content"):
            full_content += job_post["content"]
        if job_post.get("conclusion"):
            full_content += "\n\n" + job_post["conclusion"]

        return {
            "content": full_content,
            "content_type": "html",
            "title": job_post.get("title"),
            "location": job_post.get("job_post_location"),
            "company": job_post.get("company_name"),
        }


client = GreenhouseClient()
