"""
Career discovery pipeline — find and extract jobs from a company.

Single entry point: discover_jobs()

4-path routing based on what we know:
  Path 1: Known ATS URL provided → ATS HTTP client (fast, no browser)
  Path 2: Known non-ATS URL provided → browser scraping with that URL
  Path 3: No URL, ATS detected on page → browser finds career page → ATS client
  Path 4: No URL, no ATS detected → browser finds career page → LLM extraction
"""

from typing import Any, Dict, List, Optional

from patchright.async_api import Page

from ats import registry
from ats.base import AtsMatch
from browser import browser_pool
from browser.browser import PlaywrightBrowser
from browser.pagination import paginate_and_collect_pages
from exceptions import ScraperException
from logging_config import logger
from jobs.models import DiscoveryResult, ExtractedJob, LLMUsage


_CAREER_KEYWORDS_WEIGHTED = {
    "careers": 3,
    "career": 3,
    "jobs": 3,
    "job": 2,
    "opening": 2,
    "position": 2,
    "hiring": 2,
    "work-with-us": 2,
    "join-us": 2,
    "join": 1,  # Weak — could be "join our community"
}

_JOB_LISTINGS_KEYWORDS = [
    "see open", "view open", "open role", "open position", "current opening",
    "view job", "see job", "all job", "job opening", "job listing",
    "browse job", "explore job", "apply now", "join us", "we're hiring",
    "view all", "see all", "current role",
]

_JOB_BOARD_DOMAINS = [
    "greenhouse.io", "lever.co", "ashbyhq.com", "dover.com", "ycombinator.com",
]

_JOB_BOARD_IFRAME_PATTERNS = [
    "greenhouse.io", "lever.co", "ashbyhq.com", "jobs.jobvite.com",
]


async def discover_jobs(
    domain: str,
    company_name: str,
    career_page_url: Optional[str] = None,
) -> DiscoveryResult:
    """
    Discover jobs from a company's career page.

    Routes to the fastest available method:
      Path 1: career_page_url is a known ATS → HTTP client (no browser)
      Path 2: career_page_url is not an ATS → browser scraping
      Path 3: No URL, ATS found on page → browser + ATS client
      Path 4: No URL, no ATS → browser + LLM extraction

    Args:
        domain: Company domain (e.g., "stripe.com")
        company_name: Company name (for logging and LLM context)
        career_page_url: Known career page URL (optional)

    Returns:
        DiscoveryResult with jobs, career_page_url, and source
    """
    # Path 1: Known ATS URL → fast API fetch, no browser needed
    if career_page_url:
        ats_match = registry.detect(career_page_url)
        if ats_match:
            logger.info(
                f"[discover] {company_name}: Path 1 — known ATS URL ({ats_match.ats_type})"
            )
            result = await _fetch_from_ats(ats_match, career_page_url)
            if result is not None:
                return result
            # ATS redirected — fall through to browser
            logger.info(
                f"[discover] {company_name}: ATS redirected, falling back to browser"
            )

    # Paths 2/3/4: Need a browser
    try:
        async with browser_pool.acquire() as browser:
            page = await browser.new_page()
            try:
                return await _discover_with_browser(
                    page, browser, domain, company_name, career_page_url
                )
            finally:
                await page.close()
    except ScraperException:
        # Browser failed (likely bot protection) — try ATS URL brute-force
        logger.warning(
            f"[discover] {company_name}: Bot protection blocked browser, "
            f"trying ATS URL fallback"
        )
        fallback_result = await _try_ats_fallback(domain, company_name)
        if fallback_result is not None:
            return fallback_result
        raise


async def _fetch_from_ats(
    ats_match: AtsMatch,
    career_page_url: str,
) -> Optional[DiscoveryResult]:
    """
    Fetch jobs via ATS HTTP client.

    Returns None if the ATS URL redirected (company no longer uses this ATS).
    """
    module = registry.get_by_type(ats_match.ats_type)
    result = await module.client.fetch_jobs(ats_match.url)

    if result.get("redirected_to"):
        logger.info(
            f"[discover] {ats_match.ats_type} redirected to {result['redirected_to']}"
        )
        return None

    jobs_raw = module.normalize(result["jobs"], ats_match.slug)
    jobs = [
        ExtractedJob(
            title=j["title"],
            application_url=j["application_url"],
            location=j.get("location"),
            department=j.get("department"),
            employment_type=j.get("employment_type"),
            remote_status=j.get("remote_status"),
        )
        for j in jobs_raw
    ]

    logger.info(
        f"[discover] Fetched {len(jobs)} jobs via {ats_match.ats_type} API"
    )

    return DiscoveryResult(
        career_page_url=career_page_url,
        jobs=jobs,
        raw_content_length=0,
        source=ats_match.ats_type,
    )


# ATS URL patterns for brute-force fallback (slug-based only)
_ATS_FALLBACK_PATTERNS = [
    ("greenhouse", "https://job-boards.greenhouse.io/{slug}"),
    ("ashby", "https://jobs.ashbyhq.com/{slug}"),
    ("lever", "https://jobs.lever.co/{slug}"),
    ("dover", "https://app.dover.com/jobs/{slug}"),
    ("yc", "https://www.ycombinator.com/companies/{slug}/jobs"),
]


async def _try_ats_fallback(
    domain: str,
    company_name: str,
) -> Optional[DiscoveryResult]:
    """
    Brute-force ATS URL detection when bot protection blocks the browser.

    Extracts a slug from the domain and tries known ATS URL patterns.
    Returns DiscoveryResult if any ATS has jobs, None otherwise.
    """
    slug = domain.split(".")[0]

    for ats_type, url_template in _ATS_FALLBACK_PATTERNS:
        url = url_template.format(slug=slug)
        logger.info(f"[discover] {company_name}: Trying {ats_type} fallback: {url}")

        try:
            ats_match = registry.detect(url)
            if not ats_match:
                continue

            result = await _fetch_from_ats(ats_match, url)
            if result is not None and len(result.jobs) > 0:
                logger.info(
                    f"[discover] {company_name}: ATS fallback succeeded via "
                    f"{ats_type} ({len(result.jobs)} jobs)"
                )
                return result
        except Exception as e:
            logger.warning(
                f"[discover] {company_name}: {ats_type} fallback failed: {e}"
            )
            continue

    return None


async def _discover_with_browser(
    page: Page,
    browser: PlaywrightBrowser,
    domain: str,
    company_name: str,
    career_page_url: Optional[str],
) -> DiscoveryResult:
    """
    Browser-based discovery with ATS detection at every step.

    Checks for ATS URLs at each navigation point so we can hand off
    to the fast HTTP client whenever possible.
    """
    # Step 1: Find career page if not provided
    if not career_page_url:
        try:
            career_page_url = await _find_career_page(page, domain, browser)
        except ValueError:
            logger.info(f"[discover] {company_name}: No careers page found, trying ATS fallback")
            fallback_result = await _try_ats_fallback(domain, company_name)
            if fallback_result is not None:
                return fallback_result
            logger.info(f"[discover] {company_name}: ATS fallback also failed")
            return DiscoveryResult(source="company_site")

        # Check if the discovered URL is itself an ATS URL (Path 3)
        ats_match = registry.detect(career_page_url)
        if ats_match:
            logger.info(
                f"[discover] {company_name}: Path 3 — career URL is ATS ({ats_match.ats_type})"
            )
            result = await _fetch_from_ats(ats_match, career_page_url)
            if result is not None:
                return result

    # Step 2: Navigate to career page
    logger.info(f"[discover] {company_name}: Navigating to {career_page_url}")
    await browser.navigate_with_rate_limit(page, career_page_url)

    # Step 3: Detect ATS in iframes/links on this page (Path 3)
    ats_match = await registry.detect_on_page(page)
    if ats_match:
        logger.info(
            f"[discover] {company_name}: Path 3 — ATS detected on page ({ats_match.ats_type})"
        )
        result = await _fetch_from_ats(ats_match, career_page_url)
        if result is not None:
            return result

    # Step 4: Look for "See Jobs" / "View Open Roles" link
    job_listings_url = await _find_job_listings_link(page, company_name)
    if job_listings_url:
        # Check if the link target is an ATS URL
        ats_match = registry.detect(job_listings_url)
        if ats_match:
            logger.info(
                f"[discover] {company_name}: Path 3 — job listings link is ATS ({ats_match.ats_type})"
            )
            result = await _fetch_from_ats(ats_match, career_page_url)
            if result is not None:
                return result

        # Navigate to listings page
        logger.info(
            f"[discover] {company_name}: Following job listings link: {job_listings_url}"
        )
        await browser.navigate_with_rate_limit(page, job_listings_url)
        career_page_url = job_listings_url

        # Check for ATS on the new page
        ats_match = await registry.detect_on_page(page)
        if ats_match:
            logger.info(
                f"[discover] {company_name}: Path 3 — ATS on job listings page ({ats_match.ats_type})"
            )
            result = await _fetch_from_ats(ats_match, career_page_url)
            if result is not None:
                return result

    # Path 4: No ATS found → paginate + LLM extraction
    logger.info(
        f"[discover] {company_name}: Path 4 — LLM extraction from {career_page_url}"
    )
    pages = await paginate_and_collect_pages(page, max_pages=20)
    logger.info(f"[discover] {company_name}: Collected {len(pages)} pages")

    jobs, llm_usage = await _extract_jobs_in_batches(pages, career_page_url, company_name)
    total_content_length = sum(len(p["text"]) for p in pages)

    return DiscoveryResult(
        career_page_url=career_page_url,
        jobs=jobs,
        raw_content_length=total_content_length,
        source="company_site",
        llm_usage=llm_usage,
    )


async def _find_career_page(
    page: Page,
    domain: str,
    browser: PlaywrightBrowser,
) -> str:
    """
    Find careers page URL from company homepage.

    Navigates to the homepage, scores links by career-related keywords,
    and falls back to common URL patterns if no link is found.

    Raises:
        ValueError: If no careers page found
    """
    homepage_url = f"https://{domain}"
    logger.info(f"[discover] Searching for career page from: {homepage_url}")

    await browser.navigate_with_rate_limit(page, homepage_url)

    # Wait for JS SPAs to render navigation links
    await page.wait_for_timeout(3000)
    try:
        await page.wait_for_selector("a[href]", timeout=5000)
    except Exception:
        logger.info("[discover] No links appeared after waiting for JS render")

    links = await page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")

    logger.info(f"[discover] Found {len(links)} links on homepage")

    # Score links by career-related keywords (weighted)
    def score_url(url: str) -> int:
        url_lower = url.lower()
        return sum(
            weight for kw, weight in _CAREER_KEYWORDS_WEIGHTED.items() if kw in url_lower
        )

    scored = [(url, score_url(url)) for url in links]

    # Log top scoring links
    top_links = sorted(scored, key=lambda x: x[1], reverse=True)[:10]
    for url, score in top_links:
        if score > 0:
            logger.debug(f"[discover] Link score={score}: {url}")

    best = max(scored, key=lambda x: x[1], default=(None, 0))

    if best[0] and best[1] > 0:
        logger.info(f"[discover] Best career link (score={best[1]}): {best[0]}")
        return best[0]

    # No careers link found on homepage — try common fallback patterns
    logger.info("[discover] No careers link found on homepage, trying common URL patterns")
    fallback_patterns = [
        f"https://careers.{domain}",
        f"https://{domain}/careers",
        f"https://{domain}/careers/search",
        f"https://{domain}/company/careers",
        f"https://{domain}/about/careers",
        f"https://jobs.{domain}",
        f"https://{domain}/jobs",
    ]

    for fallback_url in fallback_patterns:
        try:
            logger.info(f"[discover] Trying fallback URL: {fallback_url}")
            await browser.navigate_with_rate_limit(page, fallback_url)

            page_text = await page.evaluate(
                "() => document.body.innerText.toLowerCase()"
            )
            if any(
                kw in page_text
                for kw in ["career", "job", "opening", "position", "hiring"]
            ):
                final_url = page.url
                logger.info(f"[discover] Found careers page at: {final_url}")
                return final_url
            else:
                preview = page_text[:500] if page_text else "(empty)"
                logger.info(
                    f"[discover] {fallback_url} loaded but no career keywords. "
                    f"Page text ({len(page_text)} chars): {preview}"
                )
        except Exception as e:
            logger.info(f"[discover] Fallback URL {fallback_url} failed: {e}")
            continue

    raise ValueError(f"No careers page found for {domain}")


async def _find_job_listings_link(
    page: Page,
    company_name: str,
) -> Optional[str]:
    """
    Look for a "See Open Roles" or similar link on the careers landing page.

    Also checks for embedded job board iframes (Greenhouse, Lever, etc.)
    """
    # First, check for job board iframes
    iframe_url = await _find_job_board_iframe(page, company_name)
    if iframe_url:
        return iframe_url

    # Get all links with their text
    links_data = await page.eval_on_selector_all(
        "a[href]",
        "els => els.map(e => ({ href: e.href, text: (e.innerText || '').trim().toLowerCase() }))",
    )

    logger.debug(
        f"[discover] {company_name}: Checking {len(links_data)} links for job listings"
    )

    # Score each link by job listing keywords + job board domain detection
    scored_links = []
    for link in links_data:
        href = link["href"]
        text = link["text"]
        href_lower = href.lower()

        if not href or href.startswith("javascript:") or href == "#":
            continue

        score = sum(1 for kw in _JOB_LISTINGS_KEYWORDS if kw in text)

        if any(d in href_lower for d in _JOB_BOARD_DOMAINS):
            score += 3
            logger.debug(
                f"[discover] {company_name}: Link to job board domain: '{text}' -> {href}"
            )

        if score > 0:
            scored_links.append((href, text, score))
            logger.debug(
                f"[discover] {company_name}: Job link candidate (score={score}): '{text}' -> {href}"
            )

    if not scored_links:
        logger.debug(
            f"[discover] {company_name}: No job listings link found on careers page"
        )
        return None

    best = max(scored_links, key=lambda x: x[2])
    logger.info(
        f"[discover] {company_name}: Best job listings link (score={best[2]}): '{best[1]}' -> {best[0]}"
    )
    return best[0]


async def _find_job_board_iframe(
    page: Page,
    company_name: str,
) -> Optional[str]:
    """Check for embedded job board iframes (Greenhouse, Lever, Ashby, etc.)"""
    iframes = await page.eval_on_selector_all("iframe", "els => els.map(e => e.src)")

    for iframe_src in iframes:
        if not iframe_src:
            continue

        for pattern in _JOB_BOARD_IFRAME_PATTERNS:
            if pattern in iframe_src.lower():
                logger.info(
                    f"[discover] {company_name}: Found job board iframe: {iframe_src}"
                )
                return iframe_src

    return None


async def _extract_jobs_in_batches(
    pages: List[Dict[str, Any]],
    career_page_url: str,
    company_name: str,
    chunk_size: int = 3,
) -> tuple[List[ExtractedJob], Optional[LLMUsage]]:
    """
    Extract jobs from multiple pages by processing them in batches.

    Chunks pages into groups, combines each group into a single payload,
    and sends to LLM for extraction. Accumulates token usage across batches.

    Returns:
        Tuple of (jobs, aggregated_llm_usage)
    """
    from llm.job_parser import extract_jobs_from_page_content

    all_jobs: List[ExtractedJob] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_cost_cents = 0.0
    model_used = ""

    chunks = [pages[i : i + chunk_size] for i in range(0, len(pages), chunk_size)]
    total_chunks = len(chunks)

    logger.info(
        f"[discover] {company_name}: Processing {len(pages)} pages in {total_chunks} batches"
    )

    for chunk_idx, chunk in enumerate(chunks, start=1):
        start_page = (chunk_idx - 1) * chunk_size + 1
        end_page = start_page + len(chunk) - 1

        combined_text = "\n\n".join(page_data["text"] for page_data in chunk)
        combined_links: List[dict] = []
        for page_data in chunk:
            combined_links.extend(page_data["links"])

        combined_content = {
            "url": career_page_url,
            "text": combined_text,
            "links": combined_links,
        }

        logger.info(
            f"[discover] {company_name}: Extracting batch {chunk_idx}/{total_chunks} "
            f"(pages {start_page}-{end_page})"
        )

        extraction = await extract_jobs_from_page_content(
            page_content=combined_content,
            base_url=career_page_url,
            company_name=company_name,
        )

        logger.info(
            f"[discover] {company_name}: Batch {chunk_idx}/{total_chunks} "
            f"extracted {len(extraction.jobs)} jobs"
        )
        all_jobs.extend(extraction.jobs)

        if extraction.llm_usage:
            total_prompt_tokens += extraction.llm_usage.prompt_tokens
            total_completion_tokens += extraction.llm_usage.completion_tokens
            total_cost_cents += extraction.llm_usage.cost_cents
            model_used = extraction.llm_usage.model

    logger.info(f"[discover] {company_name}: Total jobs extracted: {len(all_jobs)}")

    aggregated_usage = None
    if total_prompt_tokens > 0 or total_completion_tokens > 0:
        aggregated_usage = LLMUsage(
            model=model_used,
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
            cost_cents=round(total_cost_cents, 4),
        )

    return all_jobs, aggregated_usage
