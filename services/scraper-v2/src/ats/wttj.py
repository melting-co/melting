"""Welcome to the Jungle (WTTJ) ATS module."""

import json
import os
import re
from typing import Dict, List, Optional
from urllib.parse import urlparse

import httpx

from src.exceptions import ScraperException
from src.logging_config import service_logger
from src.rate_limiter import InMemoryRateLimiter

from .base import AtsMatch, is_valid_slug


def detect(url: str) -> Optional[AtsMatch]:
    """Detect if URL is a Welcome to the Jungle company page."""
    if not url:
        return None
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "welcometothejungle.com" not in host:
        return None

    # URL pattern: /en/companies/{slug} or /fr/companies/{slug} etc.
    path_parts = [p for p in parsed.path.strip("/").split("/") if p]

    # Find "companies" segment and extract slug after it
    try:
        idx = path_parts.index("companies")
        slug = path_parts[idx + 1] if idx + 1 < len(path_parts) else None
    except ValueError:
        return None

    if not is_valid_slug(slug):
        return None

    return AtsMatch(
        ats_type="wttj",
        slug=slug,
        url=f"https://www.welcometothejungle.com/en/companies/{slug}",
    )


def normalize(jobs: List[dict], slug: str) -> List[dict]:
    """Convert WTTJ job format to standard format."""
    normalized = []
    for job in jobs:
        office = job.get("office")
        location = None
        if office:
            country = office.get("country")
            location_parts = [office.get("city"), country.get("en") if country else None]
            location = ", ".join(p for p in location_parts if p) or None

        application_url = (
            f"https://www.welcometothejungle.com/en/companies/{slug}/jobs/{job['slug']}"
        )

        department = job.get("department")

        # Build scraper_metadata for extra fields (same pattern as YC)
        scraper_metadata = {}
        if job.get("remote"):
            scraper_metadata["remote"] = job["remote"]
        if job.get("salary_minimum"):
            scraper_metadata["salary_minimum"] = job["salary_minimum"]
        if job.get("salary_maximum"):
            scraper_metadata["salary_maximum"] = job["salary_maximum"]
        if job.get("salary_currency"):
            scraper_metadata["salary_currency"] = job["salary_currency"]
        if job.get("salary_period"):
            scraper_metadata["salary_period"] = job["salary_period"]

        normalized.append({
            "title": job["name"],
            "application_url": application_url,
            "location": location,
            "department": department["name"] if department else None,
            "employment_type": job.get("contract_type"),
            "remote_status": job.get("remote"),
            "description": job.get("description"),
            "scraper_metadata": scraper_metadata if scraper_metadata else None,
        })
    return normalized


class WttjClient:
    """HTTP client for Welcome to the Jungle APIs."""

    ALGOLIA_URL = "https://csekhvms53-dsn.algolia.net/1/indexes/wttj_jobs_production_en/query"
    ALGOLIA_APP_ID = "CSEKHVMS53"
    # NOTE: Public key embedded in WTTJ pages — could rotate without notice
    ALGOLIA_API_KEY = "4bd8f6215d0cc52b26430765769e65a0"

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

    def _extract_slug(self, url: str) -> str:
        """Extract company slug from WTTJ URL."""
        parsed = urlparse(url)
        path_parts = [p for p in parsed.path.strip("/").split("/") if p]
        try:
            idx = path_parts.index("companies")
            return path_parts[idx + 1] if idx + 1 < len(path_parts) else ""
        except (ValueError, IndexError):
            return ""

    async def _fetch_via_algolia(self, slug: str) -> Dict:
        """Fetch jobs via Algolia search API (fallback)."""
        client = await self._get_client()

        all_jobs = []
        page = 0
        total_pages = 1

        while page < total_pages:
            response = await client.post(
                self.ALGOLIA_URL,
                headers={
                    "x-algolia-api-key": self.ALGOLIA_API_KEY,
                    "x-algolia-application-id": self.ALGOLIA_APP_ID,
                    "Content-Type": "application/json",
                    "Referer": "https://www.welcometothejungle.com/",
                },
                json={
                    "query": "",
                    "hitsPerPage": 100,
                    "page": page,
                    "filters": f"organization.slug:{slug}",
                },
            )
            response.raise_for_status()

            data = response.json()
            all_jobs.extend(data["hits"])
            total_pages = data["nbPages"]
            page += 1

            if page < total_pages:
                await self._rate_limiter.acquire()

        # Transform Algolia hits into our internal job format
        jobs = []
        for hit in all_jobs:
            contract_type = hit.get("contract_type")
            if isinstance(contract_type, dict):
                contract_type = contract_type["en"]

            # offices[] (array) → office (single dict with city/country)
            offices = hit.get("offices")
            office = None
            if offices and len(offices) > 0:
                first = offices[0]
                office = {
                    "city": first.get("city"),
                    "country": {"en": first.get("country")} if first.get("country") else None,
                }

            # new_profession.category_name → department
            new_profession = hit.get("new_profession")
            department = None
            if new_profession:
                department = {"name": new_profession["category_name"]}

            jobs.append({
                "name": hit["name"],
                "slug": hit.get("slug") or hit["objectID"],
                "description": hit.get("summary"),
                "contract_type": contract_type,
                "department": department,
                "office": office,
                "remote": hit.get("remote"),
                "salary_minimum": hit.get("salary_minimum"),
                "salary_maximum": hit.get("salary_maximum"),
                "salary_currency": hit.get("salary_currency"),
                "salary_period": hit.get("salary_period"),
                "published_at": hit.get("published_at"),
            })

        return {"total_jobs": len(jobs), "jobs": jobs}

    async def fetch_jobs(self, wttj_url: str) -> Dict:
        """Fetch all jobs from WTTJ via Algolia search API."""
        await self._rate_limiter.acquire()

        slug = self._extract_slug(wttj_url)
        if not slug:
            raise ScraperException(f"Could not extract company slug from WTTJ URL: {wttj_url}")

        try:
            result = await self._fetch_via_algolia(slug)
            service_logger.info(f"Fetched {result['total_jobs']} jobs from WTTJ: {slug}")
            return result

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                service_logger.info(f"No WTTJ company found: {slug}")
                return {"total_jobs": 0, "jobs": []}
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching WTTJ jobs for {slug}"
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(f"Failed to fetch jobs from WTTJ for {slug}: {e}")

    async def fetch_job_content(self, job_url: str) -> Dict:
        """Fetch individual job content from WTTJ."""
        await self._rate_limiter.acquire()

        try:
            client = await self._get_client()
            response = await client.get(
                job_url,
                headers={"User-Agent": self.user_agent},
                follow_redirects=True,
            )
            response.raise_for_status()

            html = response.text

            # Extract job data from embedded JSON-LD
            match = re.search(
                r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
            )
            if match:
                data = json.loads(match.group(1))

                location = None
                job_location = data.get("jobLocation")
                if job_location:
                    address = job_location.get("address")
                    if address:
                        location = address.get("addressLocality")

                hiring_org = data.get("hiringOrganization")
                return {
                    "content": data["description"],
                    "content_type": "html",
                    "title": data.get("title"),
                    "location": location,
                    "company": hiring_org["name"] if hiring_org else None,
                }

            # Fallback: extract from page HTML
            title_match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.DOTALL)
            desc_match = re.search(
                r'data-testid="job-section-description"[^>]*>(.*?)</div>', html, re.DOTALL
            )

            return {
                "content": desc_match.group(1) if desc_match else "",
                "content_type": "html",
                "title": title_match.group(1).strip() if title_match else None,
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ScraperException(f"WTTJ job not found: {job_url}")
            raise ScraperException(
                f"HTTP {e.response.status_code} error fetching WTTJ job: {job_url}"
            )
        except ScraperException:
            raise
        except Exception as e:
            raise ScraperException(f"Failed to fetch WTTJ job content: {job_url}: {e}")


client = WttjClient()
