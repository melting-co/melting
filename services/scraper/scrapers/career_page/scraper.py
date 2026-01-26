"""Career page scraper for extracting job listings from company websites."""

from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple, Union

from playwright.async_api import Page

from core.infrastructure.logging import logger
from scrapers.career_page.models import CareerScrapeResult, ExtractedJob
from scrapers.playwright.pagination_helpers import (
    paginate_and_collect_pages,
)
from scrapers.playwright.playwright_browser import PlaywrightBrowser


class CareerPageScraper:
    """
    Scrapes a company's career page for job listings.

    ONLY handles scraping - no business logic, no persistence.
    Returns CareerScrapeResult for the caller to process.

    Two entry points:
    - scrape_company(): Single company, creates its own browser
    - scrape_batch(): Multiple companies, shares one browser for efficiency
    """

    # Keywords with weights - higher weight = more likely to be actual careers page
    # "career/careers/jobs" are strong signals, "join" is weak (could be community page)
    CAREER_KEYWORDS_WEIGHTED = {
        "careers": 3,
        "career": 3,
        "jobs": 3,
        "job": 2,
        "opening": 2,
        "position": 2,
        "hiring": 2,
        "work-with-us": 2,
        "join-us": 2,
        "join": 1,  # Weak - could be "join our community"
    }

    # Keywords that indicate a link leads to actual job listings (not just the careers landing page)
    JOB_LISTINGS_KEYWORDS = [
        "see open", "view open", "open role", "open position", "current opening",
        "view job", "see job", "all job", "job opening", "job listing",
        "browse job", "explore job", "apply now", "join us", "we're hiring",
        "view all", "see all", "current role"
    ]

    async def scrape_company(
        self,
        domain: str,
        company_name: str,
        career_page_url: Optional[str] = None,
    ) -> CareerScrapeResult:
        """
        Scrape a single company's career page.

        Creates its own browser instance. Use for single-company operations.

        Args:
            domain: Company domain (for homepage fallback)
            company_name: For LLM context
            career_page_url: Known career page URL (optional)

        Returns:
            CareerScrapeResult with jobs and metadata
        """
        async with PlaywrightBrowser(headless=True) as browser:
            return await self.scrape_with_browser(domain, company_name, browser, career_page_url)

    async def scrape_batch(
        self,
        companies: List[Dict],
    ) -> AsyncGenerator[Tuple[Dict, Union[CareerScrapeResult, Exception]], None]:
        """
        Scrape multiple companies, sharing one browser for efficiency.

        Yields results as they complete, allowing the caller to process
        each result immediately.

        Args:
            companies: List of company dicts with 'id', 'name', 'domain', 'career_page_url'

        Yields:
            Tuple of (company_dict, result_or_exception)
            - On success: (company, CareerScrapeResult)
            - On failure: (company, Exception)
        """
        async with PlaywrightBrowser(headless=True) as browser:
            for company in companies:
                try:
                    result = await self.scrape_with_browser(
                        domain=company['domain'],
                        company_name=company['name'],
                        browser=browser,
                        career_page_url=company.get('career_page_url'),
                    )
                    yield (company, result)
                except Exception as e:
                    yield (company, e)

    async def scrape_with_browser(
        self,
        domain: str,
        company_name: str,
        browser: PlaywrightBrowser,
        career_page_url: Optional[str] = None,
    ) -> CareerScrapeResult:
        """
        Scrape a company's career page using an externally managed browser.

        Use this method when you have your own browser instance (e.g., from browser_pool).
        For standalone scraping, use scrape_company() instead.

        Args:
            domain: Company domain (for homepage fallback)
            company_name: For LLM context
            browser: Browser instance (managed by caller)
            career_page_url: Known career page URL (optional)

        Returns:
            CareerScrapeResult with jobs and metadata
        """
        page = await browser.new_page()

        try:
            # Step 1: Find career page if not provided
            if not career_page_url:
                logger.info(f"[CareerPageScraper] {company_name}: No career_page_url provided, searching...")
                career_page_url = await self._find_career_page(page, domain, browser)

            logger.info(f"[CareerPageScraper] {company_name}: Using career page URL: {career_page_url}")

            # Step 2: Navigate to career page
            await browser.navigate_with_rate_limit(page, career_page_url)

            # Step 3: Check if this is a landing page with a "See Jobs" link or iframe
            job_listings_url = await self._find_job_listings_link(page, company_name)
            if job_listings_url:
                # Check if the URL is already a job board (iframe detection returns job board URLs)
                is_job_board = any(p in job_listings_url.lower() for p in ["greenhouse.io", "lever.co", "ashbyhq.com"])

                if not is_job_board:
                    # It's a regular link - navigate and check for iframe there
                    logger.info(f"[CareerPageScraper] {company_name}: Found job listings link, navigating to: {job_listings_url}")
                    await browser.navigate_with_rate_limit(page, job_listings_url)
                    career_page_url = job_listings_url

                    # Step 3b: Check for iframe on the new page
                    iframe_url = await self._find_job_board_iframe(page, company_name)
                    if iframe_url:
                        logger.info(f"[CareerPageScraper] {company_name}: Found job board iframe on job listings page, navigating to: {iframe_url}")
                        await browser.navigate_with_rate_limit(page, iframe_url)
                        career_page_url = iframe_url
                else:
                    # It's already a job board URL (from iframe detection)
                    logger.info(f"[CareerPageScraper] {company_name}: Found job board URL, navigating to: {job_listings_url}")
                    await browser.navigate_with_rate_limit(page, job_listings_url)
                    career_page_url = job_listings_url

            # Step 4: Collect all pages via pagination
            pages = await paginate_and_collect_pages(page, max_pages=20)
            logger.info(f"[CareerPageScraper] {company_name}: Collected {len(pages)} pages")

            # Step 5: Extract jobs in batches
            jobs = await self._extract_jobs_in_batches(
                pages=pages,
                career_page_url=career_page_url,
                company_name=company_name
            )

            # Calculate total content length from all pages
            total_content_length = sum(len(page_data["text"]) for page_data in pages)

            return CareerScrapeResult(
                career_page_url=career_page_url,
                jobs=jobs,
                raw_content_length=total_content_length,
            )

        finally:
            await page.close()

    async def _extract_jobs_in_batches(
        self,
        pages: List[Dict[str, Any]],
        career_page_url: str,
        company_name: str,
        chunk_size: int = 3
    ) -> List[ExtractedJob]:
        """
        Extract jobs from multiple pages by processing them in batches.

        Chunks pages into groups, combines each group into a single payload,
        and sends to LLM for extraction.

        Args:
            pages: List of page content dicts from paginate_and_collect_pages()
            career_page_url: Base URL for job application links
            company_name: For LLM context
            chunk_size: Number of pages to process per batch (default: 3)

        Returns:
            List of extracted jobs from all batches combined
        """
        all_jobs = []

        # Chunk pages into groups
        chunks = [pages[i:i + chunk_size] for i in range(0, len(pages), chunk_size)]
        total_chunks = len(chunks)

        logger.info(f"[CareerPageScraper] {company_name}: Processing {len(pages)} pages in {total_chunks} batches")

        for chunk_idx, chunk in enumerate(chunks, start=1):
            # Calculate page range for logging
            start_page = (chunk_idx - 1) * chunk_size + 1
            end_page = start_page + len(chunk) - 1

            # Combine chunk pages into single payload
            combined_text = "\n\n".join(page_data["text"] for page_data in chunk)
            combined_links = []
            for page_data in chunk:
                # "links" is always present when extract_page_content() is called with include_links=True
                combined_links.extend(page_data["links"])

            combined_content = {
                "url": career_page_url,
                "text": combined_text,
                "links": combined_links
            }

            logger.info(
                f"[CareerPageScraper] {company_name}: Extracting jobs from batch {chunk_idx}/{total_chunks} "
                f"(pages {start_page}-{end_page})"
            )

            # Call LLM for extraction
            from scrapers.career_page.llm_extractor import (
                extract_jobs_from_page_content,
            )

            jobs = await extract_jobs_from_page_content(
                page_content=combined_content,
                base_url=career_page_url,
                company_name=company_name
            )

            logger.info(f"[CareerPageScraper] {company_name}: Batch {chunk_idx}/{total_chunks} extracted {len(jobs)} jobs")
            all_jobs.extend(jobs)

        logger.info(f"[CareerPageScraper] {company_name}: Total jobs extracted: {len(all_jobs)}")
        return all_jobs

    async def _find_career_page(
        self, page: Page, domain: str, browser: PlaywrightBrowser
    ) -> str:
        """
        Find careers page URL from company homepage.

        Scores links by career-related keywords.

        Args:
            page: Playwright page
            domain: Company domain
            browser: Browser instance for navigation

        Returns:
            Career page URL

        Raises:
            ValueError: If no careers page found
        """
        homepage_url = f"https://{domain}"
        logger.info(f"[CareerPageScraper] Searching for career page from: {homepage_url}")

        await browser.navigate_with_rate_limit(page, homepage_url)
        links = await page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")

        logger.info(f"[CareerPageScraper] Found {len(links)} links on homepage")

        # Score links by career-related keywords (weighted)
        def score_url(url: str) -> int:
            url_lower = url.lower()
            return sum(weight for kw, weight in self.CAREER_KEYWORDS_WEIGHTED.items() if kw in url_lower)

        scored = [(url, score_url(url)) for url in links]

        # Log top scoring links
        top_links = sorted(scored, key=lambda x: x[1], reverse=True)[:10]
        for url, score in top_links:
            if score > 0:
                logger.debug(f"[CareerPageScraper] Link score={score}: {url}")

        best = max(scored, key=lambda x: x[1], default=(None, 0))

        if best[0] and best[1] > 0:
            logger.info(f"[CareerPageScraper] Best career link (score={best[1]}): {best[0]}")
            return best[0]

        # No careers link found on homepage - try common fallback patterns
        logger.info("[CareerPageScraper] No careers link found on homepage, trying common URL patterns")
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
                logger.info(f"[CareerPageScraper] Trying fallback URL: {fallback_url}")
                response = await page.goto(fallback_url, wait_until="load", timeout=15000)

                # Check if page loaded successfully (not 404)
                if response and 200 <= response.status < 400:
                    # Wait for JS to execute
                    await page.wait_for_timeout(2000)

                    # Verify it's actually a careers page by checking page content
                    page_text = await page.evaluate("() => document.body.innerText.toLowerCase()")
                    if any(kw in page_text for kw in ["career", "job", "opening", "position", "hiring"]):
                        final_url = page.url
                        logger.info(f"[CareerPageScraper] Found careers page at: {final_url}")
                        return final_url
                    else:
                        logger.info(f"[CareerPageScraper] {fallback_url} loaded but doesn't appear to be a careers page")
            except Exception as e:
                logger.info(f"[CareerPageScraper] Fallback URL {fallback_url} failed: {str(e)}")
                continue

        raise ValueError(f"No careers page found for {domain}")

    # Known job board domains - links to these get a score boost
    JOB_BOARD_DOMAINS = ["greenhouse.io", "lever.co", "ashbyhq.com", "dover.com", "ycombinator.com"]

    async def _find_job_listings_link(self, page: Page, company_name: str) -> Optional[str]:
        """
        Look for a "See Open Roles" or similar link on the careers landing page.

        Also checks for embedded job board iframes (Greenhouse, Lever, etc.)

        Args:
            page: Playwright page (already navigated to careers page)
            company_name: For logging

        Returns:
            URL to job listings page, or None if not found
        """
        # First, check for job board iframes
        iframe_url = await self._find_job_board_iframe(page, company_name)
        if iframe_url:
            return iframe_url

        # Get all links with their text
        links_data = await page.eval_on_selector_all(
            "a[href]",
            "els => els.map(e => ({ href: e.href, text: (e.innerText || '').trim().toLowerCase() }))"
        )

        logger.debug(f"[CareerPageScraper] {company_name}: Checking {len(links_data)} links for job listings")

        # Score each link by job listing keywords + job board domain detection
        scored_links = []
        for link in links_data:
            # href and text are always present - defined in the JS evaluation above
            href = link["href"]
            text = link["text"]
            href_lower = href.lower()

            # Skip empty or javascript links
            if not href or href.startswith("javascript:") or href == "#":
                continue

            # Score by keyword matches in link text
            score = sum(1 for kw in self.JOB_LISTINGS_KEYWORDS if kw in text)

            # Boost score if URL points to a known job board (strong signal)
            if any(domain in href_lower for domain in self.JOB_BOARD_DOMAINS):
                score += 3
                logger.debug(f"[CareerPageScraper] {company_name}: Link to job board domain: '{text}' -> {href}")

            if score > 0:
                scored_links.append((href, text, score))
                logger.debug(f"[CareerPageScraper] {company_name}: Job link candidate (score={score}): '{text}' -> {href}")

        if not scored_links:
            logger.debug(f"[CareerPageScraper] {company_name}: No job listings link found on careers page")
            return None

        # Return the highest scoring link
        best = max(scored_links, key=lambda x: x[2])
        logger.info(f"[CareerPageScraper] {company_name}: Best job listings link (score={best[2]}): '{best[1]}' -> {best[0]}")
        return best[0]

    async def _find_job_board_iframe(self, page: Page, company_name: str) -> Optional[str]:
        """
        Check for embedded job board iframes (Greenhouse, Lever, Ashby, etc.)

        Args:
            page: Playwright page
            company_name: For logging

        Returns:
            Job board URL if found, None otherwise
        """
        JOB_BOARD_PATTERNS = ["greenhouse.io", "lever.co", "ashbyhq.com", "jobs.jobvite.com"]

        iframes = await page.eval_on_selector_all("iframe", "els => els.map(e => e.src)")

        for iframe_src in iframes:
            if not iframe_src:
                continue

            for pattern in JOB_BOARD_PATTERNS:
                if pattern in iframe_src.lower():
                    logger.info(f"[CareerPageScraper] {company_name}: Found job board iframe: {iframe_src}")
                    return iframe_src

        return None


# Singleton instance
career_page_scraper = CareerPageScraper()
