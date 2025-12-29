"""
Job Fetcher - Smart Routing for Job Scraping

Routes job fetching to the appropriate method:
- Known job boards (Ashby, Lever, Greenhouse, YC, Dover) → API clients (no browser needed)
- Custom career pages → Playwright + LLM extraction

This keeps the background_worker focused on queue management and webhook delivery.
"""

import re
from collections import namedtuple
from typing import List, Optional, Tuple

from connectors.ashby_client import ashby_client
from connectors.dover_client import dover_client
from connectors.greenhouse_client import greenhouse_client
from connectors.lever_client import lever_client
from connectors.yc_client import yc_client
from core.logging import logger
from scrapers.infrastructure import browser_pool

from .job_board_router import detect_job_board

# Result from ATS discovery - used to pick best match
ATSCandidate = namedtuple('ATSCandidate', ['name', 'url', 'jobs', 'is_verified'])


# =============================================================================
# ATS Configuration
# =============================================================================

ATS_CLIENTS = {
    "ashby": ashby_client,
    "lever": lever_client,
    "greenhouse": greenhouse_client,
    "yc": yc_client,
    "dover": dover_client,
}

ATS_URL_BUILDERS = {
    "ashby": lambda slug: f"https://jobs.ashbyhq.com/{slug}",
    "lever": lambda slug: f"https://jobs.lever.co/{slug}",
    "greenhouse": lambda slug: f"https://job-boards.greenhouse.io/{slug}",
    "yc": lambda slug: f"https://www.ycombinator.com/companies/{slug}/jobs",
    "dover": lambda slug: f"https://app.dover.com/jobs/{slug}",
}

# Greenhouse uses different method name
ATS_FETCH_METHODS = {
    "ashby": lambda client: client.fetch_jobs,
    "lever": lambda client: client.fetch_jobs,
    "greenhouse": lambda client: client.fetch_all_jobs,
    "yc": lambda client: client.fetch_jobs,
    "dover": lambda client: client.fetch_jobs,
}


# =============================================================================
# Job Normalization Functions - Convert ATS-specific formats to standard
# =============================================================================

def _normalize_ashby_jobs(jobs: List[dict], slug: str) -> List[dict]:
    """Normalize Ashby job format to standard format."""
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


def _normalize_lever_jobs(jobs: List[dict], slug: str) -> List[dict]:
    """Normalize Lever job format to standard format."""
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


def _normalize_greenhouse_jobs(jobs: List[dict], slug: str) -> List[dict]:
    """Normalize Greenhouse job format to standard format."""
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


def _normalize_yc_jobs(jobs: List[dict], slug: str) -> List[dict]:
    """Normalize YC job format to standard format."""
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


def _normalize_dover_jobs(jobs: List[dict], slug: str) -> List[dict]:
    """Normalize Dover job format to standard format."""
    normalized = []
    for job in jobs:
        locations = job.get("locations") or []

        # Format location string
        location_parts = []
        for loc in locations:
            name = loc.get("name") or ""
            loc_type = loc.get("location_type") or ""
            if loc_type == "REMOTE":
                location_parts.append("Remote")
            elif name:
                location_parts.append(name)
        location_str = "; ".join(location_parts) if location_parts else None

        # Extract remote status
        types = {loc.get("location_type") for loc in locations}
        if "REMOTE" in types:
            remote_status = "Remote"
        elif "HYBRID" in types:
            remote_status = "Hybrid"
        elif "IN_OFFICE" in types:
            remote_status = "On-site"
        else:
            remote_status = None

        normalized.append({
            "title": job["title"],
            "application_url": f"https://app.dover.com/apply/{slug}/{job['id']}/",
            "location": location_str,
            "department": job.get("department"),
            "employment_type": None,
            "remote_status": remote_status,
        })
    return normalized


ATS_NORMALIZERS = {
    "ashby": _normalize_ashby_jobs,
    "lever": _normalize_lever_jobs,
    "greenhouse": _normalize_greenhouse_jobs,
    "yc": _normalize_yc_jobs,
    "dover": _normalize_dover_jobs,
}


# =============================================================================
# Slug Generation
# =============================================================================

def _generate_company_slugs(company_name: str, domain: Optional[str] = None) -> List[str]:
    """
    Generate possible company slugs from company name and optionally domain.

    Examples:
        "Circle So" -> ["circleso", "circle-so", "circle"]
        "LilaSciences" -> ["lilasciences", "lila-sciences", "lila"]
        "OpenAI" -> ["openai", "open-ai"]
        "Bluefish", domain="bluefishai.com" -> ["bluefish", "bluefishai", ...]
    """
    normalized = company_name.lower().strip()
    slugs = []

    # Slug 1: Remove all spaces and special chars (most common)
    clean = re.sub(r"[^a-z0-9]", "", normalized)
    if clean:
        slugs.append(clean)

    # Slug 2: Domain without TLD (if provided) - often more accurate
    if domain:
        domain_slug = domain.lower().strip()
        domain_slug = re.sub(r"\.(com|io|ai|co|net|org)$", "", domain_slug)
        domain_slug = re.sub(r"^www\.", "", domain_slug)
        domain_slug = re.sub(r"[^a-z0-9-]", "", domain_slug)
        if domain_slug and domain_slug not in slugs:
            slugs.append(domain_slug)

    # Slug 3: Replace spaces with hyphens
    hyphenated = re.sub(r"\s+", "-", normalized)
    hyphenated = re.sub(r"[^a-z0-9-]", "", hyphenated)
    if hyphenated and hyphenated not in slugs:
        slugs.append(hyphenated)

    # Slug 4: First word only (for multi-word companies)
    first_word = normalized.split()[0] if " " in normalized else None
    if first_word and len(first_word) > 2:
        first_word_clean = re.sub(r"[^a-z0-9]", "", first_word)
        if first_word_clean and first_word_clean not in slugs:
            slugs.append(first_word_clean)

    # Slug 5: camelCase split with hyphen (for tech companies like "LilaSciences")
    camel_split = re.sub(r"([a-z])([A-Z])", r"\1-\2", company_name).lower()
    camel_split = re.sub(r"[^a-z0-9-]", "", camel_split)
    if camel_split and camel_split not in slugs:
        slugs.append(camel_split)

    return slugs


def _domains_match(expected_domain: str, company_website: str) -> bool:
    """Check if company website matches expected domain."""
    if not expected_domain or not company_website:
        return False
    expected = expected_domain.lower().replace("www.", "")
    website = company_website.lower()
    if "://" in website:
        website = website.split("://")[1]
    website = website.split("/")[0].replace("www.", "")
    return expected == website or expected in website or website in expected


# =============================================================================
# ATS Discovery
# =============================================================================

async def _discover_via_api(
    company_name: str,
    domain: Optional[str],
) -> Optional[Tuple[str, str, list]]:
    """
    Discover ATS by trying API endpoints directly.

    Tries all ATS clients with generated slugs.
    Returns on first success with jobs, preferring verified domain matches.

    Args:
        company_name: Company name for slug generation
        domain: Optional company domain for slug generation and verification

    Returns:
        Tuple of (ats_type, career_url, normalized_jobs) or None if not found
    """
    slugs = _generate_company_slugs(company_name, domain)
    logger.info(f"ATS discovery for domain={domain} with slugs: {slugs}")

    for slug in slugs:
        candidates = []

        for ats_name, client in ATS_CLIENTS.items():
            url = ATS_URL_BUILDERS[ats_name](slug)
            fetch_method = ATS_FETCH_METHODS[ats_name](client)

            try:
                result = await fetch_method(url)

                if result["total_jobs"] > 0:
                    jobs = ATS_NORMALIZERS[ats_name](result["jobs"], slug)
                    company_website = result.get("company_website")
                    is_verified = _domains_match(domain, company_website)

                    logger.info(
                        f"ATS discovery: {ats_name} slug={slug} has {len(jobs)} jobs "
                        f"(verified={is_verified})"
                    )
                    candidates.append(ATSCandidate(ats_name, url, jobs, is_verified))

            except Exception as e:
                logger.debug(f"{ats_name} API failed for {slug}: {e}")
                continue

        # Pick best candidate: verified match wins, otherwise most jobs
        if candidates:
            verified = [c for c in candidates if c.is_verified]
            if verified:
                best = verified[0]
                logger.info(f"ATS discovery: using verified match {best.name}")
                return (best.name, best.url, best.jobs)

            best = max(candidates, key=lambda c: len(c.jobs))
            logger.info(f"ATS discovery: using {best.name} (most jobs: {len(best.jobs)})")
            return (best.name, best.url, best.jobs)

    logger.info(f"ATS discovery found no match for domain={domain}")
    return None


# =============================================================================
# Main Entry Points
# =============================================================================

async def fetch_jobs(payload: dict) -> dict:
    """
    Fetch jobs for a company using the best available method.

    Routes to ATS API for known job boards (Ashby, Lever, Greenhouse, YC, Dover),
    falls back to Playwright + LLM extraction for custom career pages.

    Args:
        payload: Job payload containing:
            - domain: Company domain
            - company_name: Company name
            - career_page_url: Known career page URL (optional)

    Returns:
        {
            "jobs": [...],
            "career_page_url": "...",
            "source": "ashby" | "lever" | "greenhouse" | "yc" | "dover" | "company_site",
        }
    """
    domain = payload["domain"]
    company_name = payload["company_name"]
    career_page_url = payload.get("career_page_url")

    # Step 1: If we have a career page URL, check if it's a known job board
    if career_page_url:
        job_board, slug = detect_job_board(career_page_url)

        if job_board:
            # Fast path - use API, no browser needed
            logger.info(f"Using {job_board} API for {company_name} (no browser)")
            return await _fetch_from_api(job_board, slug, career_page_url, domain, company_name)

    # Step 2: No career URL provided - try API-based discovery
    # This avoids launching Playwright if the company uses a known ATS
    if not career_page_url:
        logger.info(f"No career_page_url for {company_name}, trying API discovery...")
        discovered = await _discover_via_api(company_name, domain)

        if discovered:
            ats_type, career_url, normalized_jobs = discovered
            return {
                "jobs": normalized_jobs,
                "career_page_url": career_url,
                "source": ats_type,
            }

        logger.info(f"API discovery found no ATS for {company_name}, falling back to Playwright")

    # Step 3: Need browser - either to discover career page or to scrape custom page
    return await _scrape_with_browser(domain, company_name, career_page_url)


async def _fetch_from_api(
    job_board: str,
    slug: str,
    career_page_url: str,
    domain: str,
    company_name: str,
) -> dict:
    """
    Fetch jobs from ATS API - no browser needed.

    If the ATS URL redirects to a different domain (company doesn't use that ATS),
    falls back to browser scraping with the redirect URL.

    Args:
        job_board: "ashby", "lever", "greenhouse", "yc", or "dover"
        slug: Company slug for the job board
        career_page_url: Original career page URL
        domain: Company domain (for browser fallback)
        company_name: Company name (for browser fallback)

    Returns:
        Standardized result dict with jobs list
    """
    if job_board not in ATS_CLIENTS:
        raise ValueError(f"Unknown job board: {job_board}")

    try:
        client = ATS_CLIENTS[job_board]
        url = ATS_URL_BUILDERS[job_board](slug)
        fetch_method = ATS_FETCH_METHODS[job_board](client)

        result = await fetch_method(url)

        # Check if ATS redirected to a different domain (company doesn't use this ATS)
        if result.get("redirected_to"):
            logger.info(
                f"{job_board} URL redirected to {result['redirected_to']} - "
                f"falling back to browser scraping"
            )
            return await _scrape_with_browser(domain, company_name, result["redirected_to"])

        jobs = ATS_NORMALIZERS[job_board](result["jobs"], slug)
        logger.info(f"Fetched {len(jobs)} jobs via {job_board} API")

        return {
            "jobs": jobs,
            "career_page_url": career_page_url,
            "source": job_board,
        }

    except Exception as e:
        logger.error(f"API fetch failed for {job_board}/{slug}: {e}")
        raise


async def _scrape_with_browser(
    domain: str,
    company_name: str,
    career_page_url: Optional[str],
) -> dict:
    """
    Scrape jobs using Playwright + LLM extraction.

    Returns:
        Standardized result dict with jobs list
    """
    from scrapers.career_page.scraper import career_page_scraper

    async with browser_pool.acquire() as browser:
        logger.info(f"Using Playwright for {company_name}")

        result = await career_page_scraper.scrape_with_browser(
            domain=domain,
            company_name=company_name,
            browser=browser,
            career_page_url=career_page_url,
        )

        return {
            "jobs": [j.model_dump() for j in result.jobs],
            "career_page_url": result.career_page_url,
            "source": "company_site",
        }
