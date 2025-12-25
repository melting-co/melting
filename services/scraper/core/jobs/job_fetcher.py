"""
Job Fetcher - Smart Routing for Job Scraping

Routes job fetching to the appropriate method:
- Known job boards (Ashby, Lever, Greenhouse) → API clients (no browser needed)
- Custom career pages → Playwright + LLM extraction

This keeps the background_worker focused on queue management and webhook delivery.
"""

import re
from typing import List, Optional, Tuple

from core.logging import logger
from scrapers.infrastructure import browser_pool

from .ats_clients import ats_registry
from .job_board_router import detect_job_board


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

    Uses the ATS registry to try all registered ATS clients with generated slugs.
    Returns on first success with jobs.

    Args:
        company_name: Company name for slug generation
        domain: Optional company domain for slug generation

    Returns:
        Tuple of (ats_type, career_url, normalized_jobs) or None if not found
    """
    slugs = _generate_company_slugs(company_name, domain)
    return await ats_registry.discover_jobs(slugs, domain)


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
            ats_type, career_url, normalized_jobs = discovered
            # Registry already normalized the jobs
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
        result = await ats_registry.fetch_from_known_ats(job_board, slug)

        if result is None:
            raise ValueError(f"Unknown job board: {job_board}")

        url, jobs, redirected_to = result

        # Check if ATS redirected to a different domain (company doesn't use this ATS)
        # Fall back to browser scraping with the redirect URL
        if redirected_to:
            logger.info(
                f"{job_board} URL redirected to {redirected_to} - "
                f"falling back to browser scraping"
            )
            return await _scrape_with_browser(domain, company_name, redirected_to)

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
            "source": "playwright",
        }
