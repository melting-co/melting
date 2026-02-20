"""
Job Fetcher - Smart Routing for Job Scraping

Provides two main functions:
- fetch_company_jobs(): Get all jobs from a company's career page
- fetch_job_content(): Get full content of a single job listing

Routes to appropriate method based on job board type:
- Known ATS platforms (Ashby, Lever, Greenhouse, YC, Dover) -> HTTP APIs (fast)
- Custom career pages -> Playwright + LLM extraction (slower)
"""

import re
from typing import Dict, List, Optional, Tuple

from ats.ashby import client as ashby_client
from ats.dover import client as dover_client
from ats.greenhouse import client as greenhouse_client
from ats.lever import client as lever_client
from ats.registry import detect as _detect_ats_url
from ats.yc import client as yc_client
from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from scrapers.playwright import browser_pool


# =============================================================================
# ATS Configuration (shared by both functions)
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
    "greenhouse": lambda client: client.fetch_jobs,
    "yc": lambda client: client.fetch_jobs,
    "dover": lambda client: client.fetch_jobs,
}

# Methods to fetch company website from HTML (for verification)
# Only Ashby and Lever need this - YC/Dover return it from API, Greenhouse doesn't have it
ATS_WEBSITE_FETCHERS = {
    "ashby": lambda client: client.fetch_company_website,
    "lever": lambda client: client.fetch_company_website,
}

# URL patterns to detect ATS type from job URLs
ATS_URL_PATTERNS = {
    "ashbyhq.com": "ashby",
    "greenhouse.io": "greenhouse",
    "lever.co": "lever",
    "ycombinator.com": "yc",
    "app.dover.com": "dover",
}

# Content size limit for job details (100KB)
MAX_CONTENT_SIZE = 100_000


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
    """Check if company website matches expected domain (exact or subdomain)."""
    if not expected_domain or not company_website:
        return False

    # Normalize expected domain
    expected = expected_domain.lower().replace("www.", "")

    # Extract domain from URL
    website = company_website.lower()
    if "://" in website:
        website = website.split("://")[1]
    website = website.split("/")[0].replace("www.", "")

    # Exact match
    if expected == website:
        return True

    # Subdomain match: app.lovable.dev matches lovable.dev
    if website.endswith("." + expected):
        return True
    if expected.endswith("." + website):
        return True

    return False


# =============================================================================
# ATS Discovery
# =============================================================================

async def _discover_via_api(
    company_name: str,
    domain: Optional[str],
) -> Optional[Tuple[str, str, list]]:
    """
    Discover ATS by trying API endpoints directly.

    Tries all ATS clients with generated slugs. When multiple ATS platforms
    have jobs for the same slug, fetches company website from Ashby/Lever HTML
    to verify which one matches the target domain.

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

        # Step 1: Collect all candidates via API (no HTML fetch yet)
        for ats_name, client in ATS_CLIENTS.items():
            url = ATS_URL_BUILDERS[ats_name](slug)
            fetch_method = ATS_FETCH_METHODS[ats_name](client)

            try:
                result = await fetch_method(url)

                if result["total_jobs"] > 0:
                    jobs = ATS_NORMALIZERS[ats_name](result["jobs"], slug)
                    # YC and Dover return company_website from API
                    company_website = result.get("company_website")

                    logger.info(f"ATS discovery: {ats_name} slug={slug} has {len(jobs)} jobs")
                    candidates.append({
                        "name": ats_name,
                        "url": url,
                        "jobs": jobs,
                        "company_website": company_website,  # May be None for Ashby/Lever/Greenhouse
                    })

            except Exception as e:
                logger.debug(f"{ats_name} API failed for {slug}: {e}")
                continue

        if not candidates:
            continue

        # Step 2: If multiple candidates, fetch company website for Ashby/Lever
        # (optimization: skip HTML fetch if only one candidate)
        if len(candidates) > 1:
            logger.info(f"Multiple ATS candidates found, fetching company websites for verification")
            for candidate in candidates:
                if candidate["company_website"] is None and candidate["name"] in ATS_WEBSITE_FETCHERS:
                    try:
                        client = ATS_CLIENTS[candidate["name"]]
                        fetcher = ATS_WEBSITE_FETCHERS[candidate["name"]](client)
                        candidate["company_website"] = await fetcher(candidate["url"])
                        logger.info(f"Fetched company_website for {candidate['name']}: {candidate['company_website']}")
                    except Exception as e:
                        logger.warning(f"Failed to fetch company website for {candidate['name']}: {e}")

        # Step 3: Verify candidates and pick best
        for candidate in candidates:
            candidate["is_verified"] = _domains_match(domain, candidate["company_website"])

        verified = [c for c in candidates if c["is_verified"]]
        if verified:
            # Multiple verified? Pick the one with most jobs
            best = max(verified, key=lambda c: len(c["jobs"]))
            logger.info(f"ATS discovery: using verified match {best['name']} ({len(best['jobs'])} jobs)")
            return (best["name"], best["url"], best["jobs"])

        # No verified candidates - fall back to most jobs (Phase 1 behavior)
        # Phase 2 will change this to return None and use Playwright
        best = max(candidates, key=lambda c: len(c["jobs"]))
        logger.info(
            f"ATS discovery: no verified match, using {best['name']} with most jobs ({len(best['jobs'])})"
        )
        return (best["name"], best["url"], best["jobs"])

    logger.info(f"ATS discovery found no candidates for domain={domain}")
    return None


# =============================================================================
# Internal Helpers
# =============================================================================

def _detect_ats_from_url(url: str) -> Optional[str]:
    """Detect ATS type from URL patterns."""
    url_lower = url.lower()
    for pattern, ats_name in ATS_URL_PATTERNS.items():
        if pattern in url_lower:
            return ats_name
    return None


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
            return await _scrape_jobs_with_browser(domain, company_name, result["redirected_to"])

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


async def _scrape_jobs_with_browser(
    domain: str,
    company_name: str,
    career_page_url: Optional[str],
) -> dict:
    """Scrape all jobs using Playwright + LLM extraction."""
    from scrapers.career_page.scraper import career_page_scraper

    async with browser_pool.acquire() as browser:
        logger.info(f"Using Playwright for {company_name}")

        try:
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
        except ValueError as e:
            # No careers page found - this is expected for some companies
            if "No careers page found" in str(e):
                logger.info(f"No careers page found for {company_name} ({domain})")
                return {
                    "jobs": [],
                    "career_page_url": None,
                    "source": "company_site",
                }
            raise


async def _fetch_content_with_playwright(application_url: str) -> Dict:
    """
    Fetch single job content using Playwright browser.

    Used for custom career pages that don't use a known ATS.
    """
    from scrapers.playwright.page_extractor import extract_page_content

    async with browser_pool.acquire() as browser:
        page = await browser.new_page()
        try:
            await page.goto(application_url, wait_until="domcontentloaded", timeout=30000)

            # Wait for dynamic content and Cloudflare challenges to clear
            await page.wait_for_timeout(5000)

            # Wait for page content to render (React/SPA apps need this)
            try:
                await page.wait_for_selector("h1, h2, [role='main'], article", timeout=10000)
            except Exception:
                logger.warning(f"No main content selector found, continuing anyway")

            # Extract the page content
            extracted = await extract_page_content(page, max_text_length=MAX_CONTENT_SIZE)
            content = extracted["text"]

            # Fallback: if inner_text returns empty but page has content, use text_content
            if not content.strip():
                logger.warning("inner_text returned empty, trying text_content fallback")
                content = await page.text_content("body") or ""

            # Enforce content size limit
            if len(content) > MAX_CONTENT_SIZE:
                logger.warning(
                    f"Content exceeded size limit "
                    f"({len(content)} > {MAX_CONTENT_SIZE}), truncating"
                )
                content = content[:MAX_CONTENT_SIZE]

            return {
                "content": content,
                "content_type": "text",
                "source": "company_site",
            }

        except Exception as e:
            raise ScraperException(f"Playwright failed to fetch {application_url}", e)

        finally:
            await page.close()


# =============================================================================
# Main Entry Points
# =============================================================================

async def fetch_company_jobs(payload: dict) -> dict:
    """
    Fetch all jobs from a company's career page.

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
        ats_match = _detect_ats_url(career_page_url)
        job_board = ats_match.ats_type if ats_match else None
        slug = ats_match.slug if ats_match else None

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
    return await _scrape_jobs_with_browser(domain, company_name, career_page_url)


async def fetch_job_content(application_url: str, scraper_source: Optional[str] = None) -> Dict:
    """
    Fetch full content of a single job listing.

    Routes to HTTP clients for known ATS platforms (fast, no browser needed).
    Falls back to Playwright for custom career pages.

    Args:
        application_url: Job application URL to fetch content from
        scraper_source: Source hint - if it's a known ATS type, uses HTTP client

    Returns:
        {
            "content": "...",       # Job description content
            "content_type": "html" | "text",
            "source": "ashby" | "greenhouse" | "lever" | "yc" | "dover" | "company_site",
            "title": "...",         # Optional - from HTTP clients
            "location": "...",      # Optional - from HTTP clients
        }

    Raises:
        ScraperException: If fetching fails
    """
    # Determine ATS type from source hint or URL detection
    ats_type = None

    if scraper_source and scraper_source in ATS_CLIENTS:
        ats_type = scraper_source
    else:
        ats_type = _detect_ats_from_url(application_url)

    # Route to appropriate fetcher
    if ats_type:
        logger.info(f"Fetching job content via {ats_type} HTTP client: {application_url}")
        client = ATS_CLIENTS[ats_type]
        result = await client.fetch_job_content(application_url)
        result["source"] = ats_type
        return result
    else:
        logger.info(f"Fetching job content via Playwright: {application_url}")
        return await _fetch_content_with_playwright(application_url)
