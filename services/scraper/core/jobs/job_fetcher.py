"""
Job Fetcher - Smart Routing for Job Scraping

Routes job fetching to the appropriate method:
- Known job boards (Ashby, Lever, Greenhouse) → API clients (no browser needed)
- Custom career pages → Playwright + LLM extraction

This keeps the background_worker focused on queue management and webhook delivery.
"""

import re
from typing import List, Optional, Tuple

from connectors.ashby_client import ashby_client
from connectors.greenhouse_client import greenhouse_client
from connectors.lever_client import lever_client
from core.browser_manager import acquire_browser_slot
from core.logging import logger

from .job_board_router import build_job_board_url, detect_job_board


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


async def _discover_via_api(
    company_name: str,
    domain: Optional[str],
) -> Optional[Tuple[str, str, list]]:
    """
    Discover ATS by trying API endpoints directly.

    Tries each ATS API with generated slugs. Returns on first success with jobs.

    Args:
        company_name: Company name for slug generation
        domain: Optional company domain for slug generation
    """
    slugs = _generate_company_slugs(company_name, domain)
    logger.info(f"API discovery for {company_name} with slugs: {slugs}")

    # Try each slug against each ATS API
    # Order: Ashby > Lever > Greenhouse (arbitrary, could be optimized)
    for slug in slugs:
        # Try Ashby
        ashby_url = build_job_board_url("ashby", slug)
        try:
            result = await ashby_client.fetch_jobs(ashby_url)
            if result["total_jobs"] > 0:
                logger.info(f"API discovery found Ashby for {company_name}: {ashby_url} ({result['total_jobs']} jobs)")
                return ("ashby", ashby_url, result["jobs"])
        except Exception as e:
            logger.debug(f"Ashby API failed for {slug}: {e}")

        # Try Lever
        lever_url = build_job_board_url("lever", slug)
        try:
            result = await lever_client.fetch_jobs(lever_url)
            if result["total_jobs"] > 0:
                logger.info(f"API discovery found Lever for {company_name}: {lever_url} ({result['total_jobs']} jobs)")
                return ("lever", lever_url, result["jobs"])
        except Exception as e:
            logger.debug(f"Lever API failed for {slug}: {e}")

        # Try Greenhouse
        greenhouse_url = build_job_board_url("greenhouse", slug)
        try:
            result = await greenhouse_client.fetch_all_jobs(greenhouse_url)
            if result["total_jobs"] > 0:
                logger.info(f"API discovery found Greenhouse for {company_name}: {greenhouse_url} ({result['total_jobs']} jobs)")
                return ("greenhouse", greenhouse_url, result["jobs"])
        except Exception as e:
            logger.debug(f"Greenhouse API failed for {slug}: {e}")

    logger.info(f"API discovery found no ATS for {company_name}")
    return None


async def fetch_jobs(payload: dict) -> dict:
    """
    Fetch jobs for a company using the best available method.

    Routes to ATS API for known job boards (Ashby, Lever, Greenhouse),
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
            "source": "ashby_api" | "lever_api" | "greenhouse_api" | "playwright",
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
            ats_type, career_url, jobs = discovered
            # Normalize jobs and return - we already have the data!
            if ats_type == "ashby":
                job_board, slug = detect_job_board(career_url)
                normalized_jobs = _normalize_ashby_jobs(jobs, slug)
            elif ats_type == "lever":
                normalized_jobs = _normalize_lever_jobs(jobs)
            elif ats_type == "greenhouse":
                normalized_jobs = _normalize_greenhouse_jobs(jobs)

            return {
                "jobs": normalized_jobs,
                "career_page_url": career_url,
                "source": f"{ats_type}_api",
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
        job_board: "ashby", "lever", or "greenhouse"
        slug: Company slug for the job board
        career_page_url: Original career page URL
        domain: Company domain (for browser fallback)
        company_name: Company name (for browser fallback)

    Returns:
        Standardized result dict with jobs list
    """
    try:
        if job_board == "ashby":
            url = build_job_board_url("ashby", slug)
            result = await ashby_client.fetch_jobs(url)

        elif job_board == "lever":
            url = build_job_board_url("lever", slug)
            result = await lever_client.fetch_jobs(url)

        elif job_board == "greenhouse":
            url = build_job_board_url("greenhouse", slug)
            result = await greenhouse_client.fetch_all_jobs(url)

        else:
            raise ValueError(f"Unknown job board: {job_board}")

        # Check if ATS redirected to a different domain (company doesn't use this ATS)
        # Fall back to browser scraping with the redirect URL
        if result.get("redirected_to"):
            redirect_url = result["redirected_to"]
            logger.info(
                f"{job_board} URL redirected to {redirect_url} - "
                f"falling back to browser scraping"
            )
            return await _scrape_with_browser(domain, company_name, redirect_url)

        # Normalize jobs based on job board type
        if job_board == "ashby":
            jobs = _normalize_ashby_jobs(result["jobs"], slug)
        elif job_board == "lever":
            jobs = _normalize_lever_jobs(result["jobs"])
        elif job_board == "greenhouse":
            jobs = _normalize_greenhouse_jobs(result["jobs"])

        logger.info(f"Fetched {len(jobs)} jobs via {job_board} API")

        return {
            "jobs": jobs,
            "career_page_url": career_page_url,
            "source": f"{job_board}_api",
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

    async with acquire_browser_slot():
        logger.info(f"Using Playwright for {company_name}")

        result = await career_page_scraper.scrape_company(
            domain=domain,
            company_name=company_name,
            career_page_url=career_page_url,
        )

        return {
            "jobs": [j.model_dump() for j in result.jobs],
            "career_page_url": result.career_page_url,
            "source": "playwright",
        }


def _normalize_ashby_jobs(jobs: list, slug: str) -> list:
    """Normalize Ashby job format to standard format."""
    normalized = []
    for job in jobs:
        location = job.get("location")
        if isinstance(location, dict):
            location = location.get("name")

        normalized.append({
            "title": job.get("title"),
            "application_url": job.get("hostedUrl") or f"https://jobs.ashbyhq.com/{slug}/{job.get('id')}",
            "location": location,
            "department": job.get("department"),
            "employment_type": job.get("employmentType"),
            "remote_status": None,
        })
    return normalized


def _normalize_lever_jobs(jobs: list) -> list:
    """Normalize Lever job format to standard format."""
    return [
        {
            "title": job.get("title"),
            "application_url": job.get("absolute_url"),
            "location": job.get("location"),
            "department": job.get("department"),
            "employment_type": job.get("employment_type"),
            "remote_status": job.get("workplace_type"),
        }
        for job in jobs
    ]


def _normalize_greenhouse_jobs(jobs: list) -> list:
    """Normalize Greenhouse job format to standard format."""
    normalized = []
    for job in jobs:
        # Greenhouse API returns location as {"name": "Remote"}
        location = job["location"]
        location_name = location["name"] if location else None

        normalized.append({
            "title": job["title"],
            "application_url": job["absolute_url"],
            "location": location_name,
            "department": None,  # Not in API response
            "employment_type": None,
            "remote_status": None,
        })
    return normalized
