"""
Y Combinator Signal Scraper - Extracts hiring signals from Work at a Startup.

This scraper:
1. Scrapes https://www.workatastartup.com/companies for YC company listings
2. Extracts company name, job count, job titles, YC batch, location, headcount
3. Groups jobs by company and returns structured signals
4. Tracks previously seen jobs to only emit signals for NEW job postings

Usage:
    from local.signals.yc_scraper import YCombinatorSignalScraper

    scraper = YCombinatorSignalScraper()
    signals = await scraper.scrape()

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Page

from .models import Signal

logger = logging.getLogger(__name__)


class YCLoginError(Exception):
    """Raised when YC login fails."""
    pass


# ============================================================================
# Constants
# ============================================================================

BASE_URL = "https://www.workatastartup.com"
COMPANIES_URL = f"{BASE_URL}/companies"

# State file to track previously seen jobs (prevents duplicate signals)
STATE_FILE = Path(__file__).parent.parent.parent / "yc_scraper_state.json"


# ============================================================================
# Data Models
# ============================================================================


@dataclass
class YCJob:
    """A job listing from Work at a Startup."""

    title: str
    job_url: str
    employment_type: Optional[str] = None  # fulltime, intern
    location: Optional[str] = None
    salary: Optional[str] = None
    experience: Optional[str] = None


@dataclass
class YCCompany:
    """A YC company with job listings."""

    name: str
    yc_batch: Optional[str] = None  # e.g., "W24", "S23", "F25"
    company_url: Optional[str] = None  # URL on workatastartup.com
    description: Optional[str] = None
    location: Optional[str] = None
    headcount: Optional[str] = None
    industry: Optional[str] = None
    jobs: list[YCJob] = field(default_factory=list)

    @property
    def job_count(self) -> int:
        return len(self.jobs)

    @property
    def job_titles(self) -> list[str]:
        return [job.title for job in self.jobs]


# ============================================================================
# Scraper
# ============================================================================


class YCombinatorSignalScraper:
    """
    Scraper for extracting hiring signals from Work at a Startup.

    Uses Playwright for browser-based scraping since the site requires JavaScript.
    Supports authentication to access more job listings.
    """

    # Fallback credentials for Work at a Startup (prefer env vars YC_EMAIL / YC_PASSWORD)
    _FALLBACK_EMAIL = "daviscohen090@gmail.com"
    _FALLBACK_PASSWORD = "Shifty33!3"

    def __init__(
        self,
        headless: bool = True,
        request_delay: float = 1.5,
        email: Optional[str] = None,
        password: Optional[str] = None,
    ):
        """
        Initialize the scraper.

        Args:
            headless: Run browser in headless mode
            request_delay: Seconds to wait between requests (rate limiting)
            email: Email for Work at a Startup login (uses env var YC_EMAIL or fallback)
            password: Password for Work at a Startup login (uses env var YC_PASSWORD or fallback)
        """
        self.headless = headless
        self.request_delay = request_delay
        self.email = email or os.environ.get("YC_EMAIL") or self._FALLBACK_EMAIL
        self.password = password or os.environ.get("YC_PASSWORD") or self._FALLBACK_PASSWORD
        self.source = "yc_workatastartup"

    def _load_state(self) -> dict[str, list[str]]:
        """Load previously seen job titles per company from state file."""
        if not STATE_FILE.exists():
            return {}
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load state file: {e}")
            return {}

    def _save_state(self, state: dict[str, list[str]]) -> None:
        """Save seen job titles per company to state file."""
        try:
            with open(STATE_FILE, "w") as f:
                json.dump(state, f, indent=2)
            logger.info(f"Saved state for {len(state)} companies to {STATE_FILE}")
        except Exception as e:
            logger.error(f"Failed to save state file: {e}")

    def _get_new_jobs(
        self,
        company: "YCCompany",
        seen_jobs: dict[str, list[str]],
    ) -> list["YCJob"]:
        """Return only jobs that haven't been seen before for this company."""
        # If company not in state, all jobs are new
        if company.name not in seen_jobs:
            return company.jobs
        seen_titles = set(seen_jobs[company.name])
        return [job for job in company.jobs if job.title not in seen_titles]

    async def _login(self, page: Page) -> None:
        """
        Login to Work at a Startup via YC's central authentication.

        Raises:
            YCLoginError: If login fails for any reason (bad credentials, timeout, etc.)
        """
        # YC uses central auth at account.ycombinator.com
        login_url = "https://account.ycombinator.com/?continue=https%3A%2F%2Fwww.workatastartup.com%2F"
        logger.info(f"Logging in via YC auth: {login_url}")

        try:
            await page.goto(login_url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            raise YCLoginError(f"Failed to load login page: {e}") from e

        await asyncio.sleep(1)

        try:
            # Fill in username/email
            email_input = page.get_by_role("textbox", name="Username or email")
            await email_input.fill(self.email)

            # Fill in password
            password_input = page.get_by_role("textbox", name="Password")
            await password_input.fill(self.password)

            # Click login button
            login_button = page.get_by_role("button", name="Log in")
            await login_button.click()
        except Exception as e:
            raise YCLoginError(f"Failed to fill login form: {e}") from e

        # Wait for redirect - give it time to complete
        await asyncio.sleep(5)

        # Check if we're logged in by verifying we're on workatastartup
        current_url = page.url
        if "workatastartup.com" in current_url:
            logger.info(f"Login successful - redirected to {current_url}")
            return
        elif "account.ycombinator.com" in current_url:
            raise YCLoginError("Still on login page - credentials may be incorrect")
        else:
            raise YCLoginError(f"Unexpected redirect to: {current_url}")

    async def _scroll_to_load_all(self, page: Page, max_scrolls: int = 200) -> int:
        """
        Scroll down to load more companies (infinite scroll).

        Args:
            page: Playwright page
            max_scrolls: Maximum number of scroll attempts

        Returns:
            Number of companies found after scrolling
        """
        logger.info("Scrolling to load all companies...")

        previous_count = 0
        no_change_count = 0

        for i in range(max_scrolls):
            # Count company cards by looking for company links
            current_count = await page.evaluate("""
                () => {
                    // Count unique company cards - they have links to /companies/slug
                    const companyLinks = document.querySelectorAll('a[href^="/companies/"]');
                    const uniqueCompanies = new Set();
                    for (const link of companyLinks) {
                        const href = link.getAttribute('href');
                        // Only count direct company links, not /companies/slug/jobs etc
                        if (href && href.match(/^\\/companies\\/[^/]+$/)) {
                            uniqueCompanies.add(href);
                        }
                    }
                    return uniqueCompanies.size;
                }
            """)

            if current_count == previous_count:
                no_change_count += 1
                if no_change_count >= 10:
                    logger.info(f"No new companies after {i+1} scrolls, stopping at {current_count} companies")
                    break
            else:
                no_change_count = 0
                if i % 10 == 0:
                    logger.info(f"Scroll {i+1}: {current_count} companies loaded")

            previous_count = current_count

            # Scroll down
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(0.7)

        return previous_count

    async def scrape(
        self,
        min_jobs_per_company: int = 1,
        max_scrolls: int = 200,
        track_state: bool = True,
    ) -> list[dict]:
        """
        Scrape Work at a Startup for hiring signals.

        Args:
            min_jobs_per_company: Minimum jobs per company to create a signal
            max_scrolls: Maximum number of scroll attempts
            track_state: If True, only emit signals for NEW jobs not seen before.
                         If False, emit signals for all jobs (useful for first run).

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info("Starting Y Combinator scraper")
        logger.info(f"Min jobs per company: {min_jobs_per_company}")
        logger.info(f"Track state (deduplicate): {track_state}")

        # Load previous state if tracking
        seen_jobs: dict[str, list[str]] = {}
        if track_state:
            seen_jobs = self._load_state()
            logger.info(f"Loaded state with {len(seen_jobs)} companies")

        signals = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()

            try:
                # Login first (optional - scraper works without auth but gets fewer results)
                try:
                    await self._login(page)
                except YCLoginError as e:
                    logger.warning(
                        f"Login failed, continuing without authentication (will get fewer results): {e}"
                    )

                # Scrape the companies page
                all_companies = await self._scrape_companies_page(page, max_scrolls)
                logger.info(f"Found {len(all_companies)} companies with jobs")

                # Process companies and filter for new jobs
                companies_with_new_jobs = 0
                new_state: dict[str, list[str]] = {}

                for company in all_companies:
                    # Update state with all current job titles
                    new_state[company.name] = company.job_titles

                    if track_state:
                        # Only consider NEW jobs
                        new_jobs = self._get_new_jobs(company, seen_jobs)
                        if len(new_jobs) >= min_jobs_per_company:
                            # Create a modified company with only new jobs
                            company_with_new = YCCompany(
                                name=company.name,
                                yc_batch=company.yc_batch,
                                company_url=company.company_url,
                                description=company.description,
                                location=company.location,
                                headcount=company.headcount,
                                industry=company.industry,
                                jobs=new_jobs,
                            )
                            signal = self._create_hiring_signal(company_with_new, is_new=True)
                            signals.append(signal.to_dict())
                            companies_with_new_jobs += 1
                            logger.info(f"  {company.name} ({company.yc_batch}): {len(new_jobs)} NEW jobs")
                    else:
                        # Emit all jobs (no deduplication)
                        if company.job_count >= min_jobs_per_company:
                            signal = self._create_hiring_signal(company, is_new=False)
                            signals.append(signal.to_dict())

                # Save updated state
                if track_state:
                    self._save_state(new_state)
                    logger.info(f"Companies with new jobs: {companies_with_new_jobs}")

            finally:
                await browser.close()

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _scrape_companies_page(
        self,
        page: Page,
        max_scrolls: int = 200,
    ) -> list[YCCompany]:
        """Scrape the Work at a Startup companies directory page."""
        logger.info(f"Navigating to {COMPANIES_URL}")

        try:
            await page.goto(COMPANIES_URL, wait_until="networkidle", timeout=60000)
        except Exception as e:
            logger.error(f"Error loading companies page: {e}")
            return []

        # Wait for content to load
        logger.info("Waiting for companies to load...")
        await asyncio.sleep(3)

        # Scroll to load all companies
        await self._scroll_to_load_all(page, max_scrolls)

        # Extract all company data using page.evaluate
        logger.info("Extracting company data...")
        raw_companies = await page.evaluate("""
            () => {
                const results = [];

                // Find all company cards - they're divs containing company links
                // Looking for the pattern: company link with (batch) in text
                const allLinks = document.querySelectorAll('a[href^="/companies/"]');
                const processedCompanies = new Set();

                for (const link of allLinks) {
                    const href = link.getAttribute('href');

                    // Skip if not a direct company link or already processed
                    if (!href || !href.match(/^\\/companies\\/[^/]+$/) || processedCompanies.has(href)) {
                        continue;
                    }

                    // Check if this link has company name with batch
                    const linkText = link.innerText?.trim() || '';
                    const batchMatch = linkText.match(/(.+?)\\(([SWFXswfx]\\d{2})\\)/);

                    if (!batchMatch) continue;

                    processedCompanies.add(href);

                    const companyName = batchMatch[1].trim();
                    const ycBatch = batchMatch[2];

                    // Find the parent card container
                    let card = link.closest('div');
                    for (let i = 0; i < 10 && card; i++) {
                        // Look for a card that contains job links
                        if (card.querySelector('a[href*="/jobs/"]')) {
                            break;
                        }
                        card = card.parentElement;
                    }

                    if (!card) continue;

                    // Extract description - usually right after the batch
                    let description = '';
                    const descElem = link.parentElement?.querySelector('div:not(:has(a))');
                    if (descElem) {
                        description = descElem.innerText?.trim() || '';
                    }

                    // Extract location, headcount, industry from card
                    let location = '';
                    let headcount = '';
                    let industry = '';

                    const infoElements = card.querySelectorAll('div');
                    for (const elem of infoElements) {
                        const text = elem.innerText?.trim() || '';
                        if (text.match(/^\\d+ (people|person)$/)) {
                            headcount = text;
                        } else if (text.match(/^(Remote|[A-Z][a-zA-Z\s]+,\s*[A-Z])/)) {
                            location = text;
                        } else if (text.match(/^(B2B|Consumer|Healthcare|Fintech|Real Estate|Industrials)/i)) {
                            industry = text;
                        }
                    }

                    // Extract jobs from this card
                    const jobs = [];
                    const jobLinks = card.querySelectorAll('a[href*="/jobs/"]');

                    for (const jobLink of jobLinks) {
                        const jobTitle = jobLink.innerText?.trim();
                        const jobUrl = jobLink.href;

                        if (!jobTitle || !jobUrl || jobTitle === 'View job') continue;

                        // Get job details from surrounding elements
                        let jobLocation = '';
                        let employmentType = '';
                        let salary = '';
                        let experience = '';

                        // Job details are usually in a sibling or parent div
                        const jobCard = jobLink.closest('div');
                        if (jobCard) {
                            const detailDivs = jobCard.querySelectorAll('div');
                            for (const div of detailDivs) {
                                const text = div.innerText?.trim() || '';
                                if (text === 'fulltime' || text === 'intern') {
                                    employmentType = text;
                                } else if (text.match(/\\$[\\d,]+K/)) {
                                    salary = text;
                                } else if (text.match(/\\d\\+ years|Any|new grads/i)) {
                                    experience = text;
                                } else if (text.match(/,.*US|Remote|CA|NY|GB|IN/)) {
                                    jobLocation = text;
                                }
                            }
                        }

                        jobs.push({
                            title: jobTitle,
                            url: jobUrl,
                            location: jobLocation,
                            employmentType: employmentType,
                            salary: salary,
                            experience: experience
                        });
                    }

                    if (jobs.length > 0) {
                        results.push({
                            name: companyName,
                            batch: ycBatch,
                            url: 'https://www.workatastartup.com' + href,
                            description: description,
                            location: location,
                            headcount: headcount,
                            industry: industry,
                            jobs: jobs
                        });
                    }
                }

                return results;
            }
        """)

        logger.info(f"Extracted {len(raw_companies)} companies with jobs")

        # Convert to YCCompany objects
        companies = []
        for raw in raw_companies:
            try:
                jobs = [
                    YCJob(
                        title=j["title"],
                        job_url=j["url"],
                        employment_type=j["employmentType"] or None,
                        location=j["location"] or None,
                        salary=j["salary"] or None,
                        experience=j["experience"] or None,
                    )
                    for j in raw["jobs"]
                ]

                company = YCCompany(
                    name=raw["name"],
                    yc_batch=raw["batch"] or None,
                    company_url=raw["url"] or None,
                    description=raw["description"] or None,
                    location=raw["location"] or None,
                    headcount=raw["headcount"] or None,
                    industry=raw["industry"] or None,
                    jobs=jobs,
                )
                companies.append(company)
            except Exception as e:
                logger.debug(f"Error processing company: {e}")
                continue

        return sorted(companies, key=lambda c: c.job_count, reverse=True)

    def _create_hiring_signal(self, company: YCCompany, is_new: bool = False) -> Signal:
        """Create a hiring signal from a YC company.

        Args:
            company: The company with job listings
            is_new: If True, these are newly detected jobs (for title formatting)
        """
        # Build the data dict
        data = {
            "new_jobs_count": company.job_count,
            "job_titles": company.job_titles[:10],  # Limit to 10 titles
            "is_new_jobs": is_new,
        }

        if company.yc_batch:
            data["yc_batch"] = company.yc_batch

        if company.company_url:
            data["yc_company_url"] = company.company_url

        if company.description:
            data["description"] = company.description

        if company.location:
            data["location"] = company.location

        if company.headcount:
            data["headcount"] = company.headcount

        if company.industry:
            data["industry"] = company.industry

        # Collect unique locations from jobs
        job_locations = list(set(job.location for job in company.jobs if job.location))
        if job_locations:
            data["job_locations"] = job_locations[:5]  # Limit to 5

        # Collect salary ranges
        salaries = [job.salary for job in company.jobs if job.salary]
        if salaries:
            data["salary_ranges"] = list(set(salaries))[:5]

        # Create title
        batch_str = f" ({company.yc_batch})" if company.yc_batch else ""
        position_word = "position" if company.job_count == 1 else "positions"
        if is_new:
            title = f"{company.name}{batch_str} posted {company.job_count} new {position_word}"
        else:
            title = f"{company.name}{batch_str} is hiring: {company.job_count} open {position_word}"

        return Signal(
            company_name=company.name,
            company_domain="",  # Users link via "Find company" in UI
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=company.company_url or COMPANIES_URL,
            title=title,
            signal_date=datetime.now().strftime("%Y-%m-%d"),
            data=data,
        )


# ============================================================================
# CLI
# ============================================================================


async def main():
    """Run the scraper as a standalone script."""
    import argparse
    import json

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    parser = argparse.ArgumentParser(description="Y Combinator Signal Scraper")
    parser.add_argument(
        "--min-jobs",
        type=int,
        default=1,
        help="Minimum jobs per company for hiring signals (default: 1)",
    )
    parser.add_argument(
        "--max-scrolls",
        type=int,
        default=200,
        help="Maximum scroll attempts to load companies (default: 200)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON file (default: stdout)",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Run browser in visible mode",
    )
    parser.add_argument(
        "--no-track-state",
        action="store_true",
        help="Disable state tracking (emit all jobs, not just new ones). "
             "Use this for the first run or to reset state.",
    )
    parser.add_argument(
        "--reset-state",
        action="store_true",
        help="Delete existing state file before running (starts fresh)",
    )

    args = parser.parse_args()

    # Handle state reset
    if args.reset_state and STATE_FILE.exists():
        STATE_FILE.unlink()
        print(f"Deleted state file: {STATE_FILE}")

    scraper = YCombinatorSignalScraper(
        headless=not args.no_headless,
    )

    signals = await scraper.scrape(
        min_jobs_per_company=args.min_jobs,
        max_scrolls=args.max_scrolls,
        track_state=not args.no_track_state,
    )

    output = json.dumps(signals, indent=2)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Wrote {len(signals)} signals to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    asyncio.run(main())
