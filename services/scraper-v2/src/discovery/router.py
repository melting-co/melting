"""
Discovery router — 2-path routing with fallback support.

Path 1: URL matches ATS pattern -> ATS HTTP client (fast, no browser)
Path 2: Everything else -> Browser + LLM extraction

Fallback: If primary URL fails, try alternative_sources sequentially.
Each URL goes through full routing (may switch between ATS and browser).
"""

from typing import List, Optional
from urllib.parse import urlparse

from src.ats import detect as detect_ats
from src.ats import get_by_type
from src.discovery.models import DiscoveryResult, ExtractedJob
from src.exceptions import ScraperException
from src.logging_config import service_logger

from .browser import discover_via_browser


def _extract_slug_from_url(url: str) -> str:
    """Extract company slug from ATS URL path."""
    path = urlparse(url).path.strip("/")
    return path.split("/")[0] if path else ""


def _normalize_ats_jobs(jobs_raw: list[dict], ats_type: str) -> list[ExtractedJob]:
    """Convert raw ATS job dicts to ExtractedJob models."""
    return [
        ExtractedJob(
            title=j["title"],
            application_url=j["application_url"],
            location=j.get("location"),
            department=j.get("department"),
            employment_type=j.get("employment_type"),
            remote_status=j.get("remote_status"),
            scraper_metadata=j.get("scraper_metadata"),
        )
        for j in jobs_raw
    ]


async def discover_jobs(
    url: str,
    company_name: str,
    detected_ats: Optional[str] = None,
    alternative_sources: Optional[List[str]] = None,
) -> DiscoveryResult:
    """
    Discover jobs from a career page URL with fallback support.

    Two-path routing:
    1. ATS path: URL matches known ATS -> direct API call (no browser)
    2. Browser path: Everything else -> Playwright + LLM

    Fallback: If primary URL fails and alternative_sources provided,
    try each alternative sequentially. Each URL goes through full routing.
    """
    urls_to_try = [url] + (alternative_sources or [])
    last_error: Optional[Exception] = None

    for attempt_url in urls_to_try:
        try:
            result = await _discover_from_url(attempt_url, company_name, detected_ats)
            result.career_page_url = attempt_url  # Always set to URL that worked
            return result
        except ScraperException as e:
            service_logger.warning(
                f"[discover] {company_name}: URL failed ({attempt_url}): {e}"
            )
            last_error = e
            continue

    # All URLs failed
    raise ScraperException(
        f"All URLs failed for {company_name}. Last error: {last_error}"
    )


async def _discover_from_url(
    url: str,
    company_name: str,
    detected_ats: Optional[str] = None,
) -> DiscoveryResult:
    """
    Discover jobs from a single URL.

    Two-path routing:
    1. ATS path: URL matches known ATS -> direct API call (no browser)
    2. Browser path: Everything else -> Playwright + LLM
    """
    # Path 1: Check if URL is a known ATS
    ats_match = detect_ats(url)
    if ats_match:
        service_logger.info(f"[discover] {company_name}: ATS path ({ats_match.ats_type})")
        return await _discover_via_ats(ats_match.ats_type, ats_match.url, company_name)

    # Also check if detected_ats was provided (even if URL doesn't match pattern)
    if detected_ats:
        module = get_by_type(detected_ats)
        if module:
            service_logger.info(f"[discover] {company_name}: ATS path via detected_ats ({detected_ats})")
            return await _discover_via_ats(detected_ats, url, company_name)

    # Path 2: Browser + LLM extraction
    service_logger.info(f"[discover] {company_name}: Browser path")
    return await discover_via_browser(url, company_name)


async def _discover_via_ats(
    ats_type: str,
    url: str,
    company_name: str,
) -> DiscoveryResult:
    """Fetch jobs via ATS HTTP API."""
    module = get_by_type(ats_type)
    if not module:
        raise ScraperException(f"Unknown ATS type: {ats_type}")

    try:
        result = await module.client.fetch_jobs(url)
        slug = _extract_slug_from_url(url)
        jobs_raw = module.normalize(result["jobs"], slug)
        jobs = _normalize_ats_jobs(jobs_raw, ats_type)

        service_logger.info(f"[discover] {company_name}: {len(jobs)} jobs via {ats_type}")

        return DiscoveryResult(
            career_page_url=url,
            jobs=jobs,
            source=ats_type,
            pages_scraped=1,
        )

    except Exception as e:
        service_logger.error(f"[discover] {company_name}: ATS fetch failed: {e}")
        raise ScraperException(f"ATS fetch failed for {ats_type}: {e}")
