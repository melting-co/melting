"""
BuiltIn Signal Scraper - Extracts funding and hiring signals from BuiltIn.

This scraper:
1. Scrapes BuiltIn articles page for funding-related articles
2. Visits each article to extract funding details and company info
3. Visits company profile pages to get hiring/company data
4. Returns structured signals ready for webhook upload

Usage:
    from builtin_scraper import BuiltInSignalScraper

    scraper = BuiltInSignalScraper()
    signals = await scraper.scrape(days=7)

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from urllib.parse import urljoin

from playwright.async_api import async_playwright, Page, Browser

from .models import Signal, ArticleInfo, FundingArticleDetails, CompanySnapshot, JobListing, CompanyJobs
from .utils import (
    extract_domain,
    parse_builtin_date,
    parse_funding_amount,
    parse_funding_round,
    parse_valuation,
    is_within_days,
    normalize_company_name,
)

logger = logging.getLogger(__name__)


# Region configurations
REGIONS = {
    "nyc": "https://www.builtinnyc.com",
    "sf": "https://www.builtinsf.com",
    "chicago": "https://www.builtinchicago.org",
    "boston": "https://www.builtinboston.com",
    "la": "https://www.builtinla.com",
    "austin": "https://www.builtinaustin.com",
    "seattle": "https://www.builtinseattle.com",
    "colorado": "https://www.builtincolorado.com",
}

# Known tech stack names for filtering
KNOWN_TECHS = {
    "Angular", "React", "Vue", "Node.js", "Python", "Java", "JavaScript", "TypeScript",
    "Go", "Golang", "Rust", "Ruby", "PHP", "C++", "C#", ".NET", "Swift", "Kotlin",
    "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch", "DynamoDB", "Cassandra",
    "AWS", "Google Cloud", "Azure", "Docker", "Kubernetes", "Terraform", "Jenkins",
    "Firebase", "Flask", "Django", "Rails", "Spring", "Express", "FastAPI",
    "GraphQL", "REST", "gRPC", "Kafka", "RabbitMQ", "Solidity", "Ethereum",
    "TensorFlow", "PyTorch", "Spark", "Hadoop", "Snowflake", "Databricks",
    "GitHub", "GitLab", "CircleCI", "Datadog", "Splunk", "New Relic",
    "Vercel", "Next.js", "Remix", "Svelte", "Tailwind", "Bootstrap",
}

# Funding-related keywords for article filtering
FUNDING_KEYWORDS = [
    "raises", "raised", "funding", "series", "invest", "investment",
    "acquisition", "acquires", "acquired", "seed round", "venture",
    "secures", "secured", "closes", "closed", "million", "billion",
]


class BuiltInSignalScraper:
    """
    Scraper for extracting funding and hiring signals from BuiltIn.

    Follows the flow: articles page -> article details -> company profile
    """

    def __init__(
        self,
        region: str = "nyc",
        headless: bool = True,
        request_delay: float = 1.5,
    ):
        """
        Initialize the scraper.

        Args:
            region: BuiltIn region to scrape (nyc, sf, chicago, etc.)
            headless: Run browser in headless mode
            request_delay: Seconds to wait between requests (rate limiting)
        """
        if region not in REGIONS:
            raise ValueError(f"Unknown region: {region}. Valid: {list(REGIONS.keys())}")

        self.region = region
        self.base_url = REGIONS[region]
        self.headless = headless
        self.request_delay = request_delay
        self.source = f"builtin_{region}"

    async def scrape(
        self,
        days: int = 7,
        max_articles_pages: int = 5,
    ) -> list[dict]:
        """
        Scrape BuiltIn for signals.

        Args:
            days: Only include articles from the last N days
            max_articles_pages: Maximum article pages to scrape

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info(f"Starting BuiltIn scraper for {self.region}")
        logger.info(f"Looking back {days} days, max {max_articles_pages} article pages")

        signals = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()

            try:
                # Step 1: Get funding articles from articles pages
                funding_articles = await self._scrape_articles_list(
                    page, max_pages=max_articles_pages
                )
                logger.info(f"Found {len(funding_articles)} funding articles")

                # Step 2: For each article, get details and company info
                for i, article in enumerate(funding_articles, 1):
                    logger.info(f"Processing article {i}/{len(funding_articles)}: {article.title[:50]}...")

                    try:
                        # Check date filter
                        if article.published_date and not is_within_days(article.published_date, days):
                            logger.info(f"  Skipping - older than {days} days")
                            continue

                        # Get article details
                        details = await self._scrape_article_page(page, article.url)
                        if not details:
                            logger.warning(f"  Could not extract details from article")
                            continue

                        # If we have a company profile URL, get company snapshot
                        company_snapshot = None
                        if details.company_builtin_url:
                            company_snapshot, _ = await self._scrape_company_profile(
                                page, details.company_builtin_url
                            )

                        # Create signal
                        signal = self._create_funding_signal(article, details, company_snapshot)
                        if signal:
                            signals.append(signal.to_dict())
                            logger.info(f"  Created signal for {signal.company_name}")

                        await asyncio.sleep(self.request_delay)

                    except Exception as e:
                        logger.error(f"  Error processing article: {e}")
                        continue

            finally:
                await browser.close()

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _scrape_articles_list(
        self,
        page: Page,
        max_pages: int = 5,
    ) -> list[ArticleInfo]:
        """Scrape articles list pages for funding-related articles."""
        articles = []
        seen_urls = set()

        for page_num in range(1, max_pages + 1):
            url = f"{self.base_url}/articles"
            if page_num > 1:
                url += f"?page={page_num}"

            logger.info(f"Scraping articles page {page_num}: {url}")

            try:
                await page.goto(url, wait_until="networkidle", timeout=30000)
            except Exception as e:
                logger.error(f"Error loading page {page_num}: {e}")
                break

            # Find all article links
            article_links = await page.query_selector_all('a[href*="/articles/"]')

            page_articles = 0
            for link in article_links:
                href = await link.get_attribute("href")
                if not href or href in seen_urls:
                    continue

                # Skip the articles index page itself
                if href.endswith("/articles") or href.endswith("/articles/"):
                    continue

                seen_urls.add(href)

                # Get title from h2 heading inside the link
                heading = await link.query_selector("h2")
                if not heading:
                    continue

                title = await heading.inner_text()
                if not title or len(title) < 10:
                    continue

                title = title.strip()

                # Check if it's funding-related
                title_lower = title.lower()
                is_funding = any(kw in title_lower for kw in FUNDING_KEYWORDS)
                if not is_funding:
                    continue

                # Try to get date from nearby text
                published_date = None
                parent = await link.evaluate_handle("el => el.closest('article') || el.parentElement")
                if parent:
                    parent_text = await parent.inner_text()
                    published_date = parse_builtin_date(parent_text)

                article = ArticleInfo(
                    title=title,
                    url=urljoin(self.base_url, href),
                    published_date=published_date,
                )
                articles.append(article)
                page_articles += 1

            logger.info(f"  Found {page_articles} funding articles on page {page_num}")

            await asyncio.sleep(self.request_delay)

        return articles

    async def _scrape_article_page(
        self,
        page: Page,
        url: str,
    ) -> Optional[FundingArticleDetails]:
        """Scrape an individual article page for funding details."""
        logger.debug(f"Scraping article: {url}")

        try:
            await page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception as e:
            logger.error(f"Error loading article: {e}")
            return None

        details = FundingArticleDetails(article_url=url)

        # Get title
        title_elem = await page.query_selector("h1")
        if title_elem:
            details.title = await title_elem.inner_text()
            details.title = details.title.strip() if details.title else None

        # Get page text for parsing
        page_text = await page.inner_text("body")

        # Get published date
        date_match = re.search(r'(?:Published|Updated|Posted)\s+on\s+(\w+\s+\d{1,2},?\s+\d{4})', page_text)
        if date_match:
            details.published_date = parse_builtin_date(date_match.group(0))

        # Extract company website URL from article body
        # Strategy: Find the first external link in the article that's not to BuiltIn
        # The company name is usually linked to their website in the first paragraph
        article_elem = await page.query_selector("article")
        if article_elem:
            article_links = await article_elem.query_selector_all("a[href]")
            for link in article_links:
                href = await link.get_attribute("href")
                if not href:
                    continue
                # Skip internal BuiltIn links
                if "builtin" in href.lower():
                    continue
                # Skip social media and news sites
                if any(domain in href.lower() for domain in [
                    "linkedin.com", "twitter.com", "facebook.com", "instagram.com",
                    "prnewswire.com", "businesswire.com", "globenewswire.com",
                    "techcrunch.com", "reuters.com", "bloomberg.com"
                ]):
                    continue
                # Must be an external URL (starts with http)
                if href.startswith("http"):
                    details.company_website_url = href
                    break

        # Extract company BuiltIn profile URL
        # Look for "View X Jobs" link or company profile link
        profile_links = await page.query_selector_all('a[href*="/company/"]')
        for link in profile_links:
            href = await link.get_attribute("href")
            if href and "/company/" in href:
                # Skip job-specific links
                if any(x in href for x in ["/jobs", "/benefits", "/teams", "/offices"]):
                    continue
                details.company_builtin_url = urljoin(self.base_url, href)
                break

        # Try to extract company name from the article
        # Usually it's the first company mentioned or in the title
        if details.title:
            # Pattern: "CompanyName Raises/Secures/Closes..."
            company_match = re.match(
                r'^([A-Z][A-Za-z0-9\s&\-\.]+?)\s+(?:Raises|Secures|Closes|to Invest|Acquires)',
                details.title
            )
            if company_match:
                details.company_name = normalize_company_name(company_match.group(1))

        # Extract funding amount
        if details.title:
            details.amount = parse_funding_amount(details.title)
        if not details.amount:
            # Try from first few paragraphs
            first_paragraphs = page_text[:2000]
            details.amount = parse_funding_amount(first_paragraphs)

        # Extract funding round
        if details.title:
            details.round = parse_funding_round(details.title)
        if not details.round:
            details.round = parse_funding_round(page_text[:2000])

        # Extract valuation
        details.valuation = parse_valuation(page_text)

        # Extract lead investor
        investor_patterns = [
            r'led by\s+([A-Z][A-Za-z\s&\-\.]+?)(?:,|\.|and|with)',
            r'([A-Z][A-Za-z\s&\-\.]+?)\s+led the (?:round|investment)',
        ]
        for pattern in investor_patterns:
            match = re.search(pattern, page_text)
            if match:
                details.lead_investor = normalize_company_name(match.group(1))
                break

        # Extract total funding
        total_match = re.search(
            r'(?:total|to date|bringing)\s+(?:of\s+)?\$?(\d+(?:\.\d+)?)\s*([MBK]|million|billion)',
            page_text,
            re.IGNORECASE
        )
        if total_match:
            amount = total_match.group(1)
            unit = total_match.group(2).upper()
            if unit == "MILLION":
                unit = "M"
            elif unit == "BILLION":
                unit = "B"
            details.total_funding = f"{amount}{unit}"

        return details

    async def _scrape_company_profile(
        self,
        page: Page,
        url: str,
    ) -> tuple[Optional[CompanySnapshot], Optional[str]]:
        """Scrape company profile page for snapshot data and website URL.

        Returns:
            Tuple of (CompanySnapshot, website_url)
        """
        logger.debug(f"Scraping company profile: {url}")

        try:
            # Use domcontentloaded instead of networkidle - faster and less prone to timeouts
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            # Wait a bit for dynamic content to load
            await asyncio.sleep(1)
        except Exception as e:
            logger.error(f"Error loading company profile: {e}")
            return None, None

        snapshot = CompanySnapshot()
        website_url = None

        # Extract company website URL - look for "View Website" link
        all_links = await page.query_selector_all('a')
        for link in all_links:
            link_text = await link.inner_text()
            if link_text and "view website" in link_text.lower():
                href = await link.get_attribute("href")
                if href and href.startswith("http"):
                    website_url = href
                    break

        # Fallback: look for link with utm_source=BuiltIn
        if not website_url:
            for link in all_links:
                href = await link.get_attribute("href")
                if href and "utm_source=BuiltIn" in href:
                    # Make sure it's not a builtin internal link
                    if "builtin" not in href.lower().split("utm_source")[0]:
                        website_url = href
                        break

        # Get page text for parsing
        page_text = await page.inner_text("body")

        # Employee count: "70 Total Employees"
        emp_match = re.search(r'(\d+(?:,\d+)?)\s*Total\s*Employees', page_text)
        if emp_match:
            snapshot.employee_count = int(emp_match.group(1).replace(",", ""))

        # Year founded: "Year Founded: 2021"
        year_match = re.search(r'Year Founded:\s*(\d{4})', page_text)
        if year_match:
            snapshot.year_founded = int(year_match.group(1))

        # Location: Look for HQ pattern
        location_match = re.search(
            r'HQ\s*\n?\s*([A-Za-z][^0-9\n]+(?:,\s*[A-Za-z][^0-9\n]+)+)',
            page_text
        )
        if location_match:
            snapshot.location = location_match.group(1).strip()
        else:
            # Try city, state, country format
            loc_match = re.search(
                r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*USA)',
                page_text
            )
            if loc_match:
                snapshot.location = loc_match.group(1).strip()

        # Industries from tags: links to /companies/type/...
        industry_links = await page.query_selector_all('a[href*="/companies/type/"]')
        for link in industry_links:
            industry = await link.inner_text()
            if industry and industry.strip():
                industry_clean = industry.strip()
                if industry_clean not in snapshot.industries:
                    snapshot.industries.append(industry_clean)

        # Tech stack from "Technology We Use" section
        # Look for images with alt text that matches known tech
        tech_images = await page.query_selector_all('img[alt]')
        for img in tech_images:
            alt = await img.get_attribute("alt")
            if alt and alt.strip():
                alt_clean = alt.strip()
                # Only include known tech stack items
                if alt_clean in KNOWN_TECHS:
                    if alt_clean not in snapshot.tech_stack:
                        snapshot.tech_stack.append(alt_clean)

        # Jobs by department: links with companyId parameter
        # Format: "Engineering 7", "Sales 2"
        dept_links = await page.query_selector_all('a[href*="companyId="]')
        for link in dept_links:
            text = await link.inner_text()
            match = re.match(r'(.+?)\s+(\d+)', text.strip())
            if match:
                dept = match.group(1).strip()
                count = int(match.group(2))
                if dept and dept.lower() not in ["view all jobs", "view all", "all jobs"]:
                    snapshot.jobs_by_department[dept] = count

        # Calculate total open positions
        snapshot.open_positions = sum(snapshot.jobs_by_department.values())

        await asyncio.sleep(self.request_delay)

        return snapshot, website_url

    def _create_funding_signal(
        self,
        article: ArticleInfo,
        details: FundingArticleDetails,
        company_snapshot: Optional[CompanySnapshot],
    ) -> Optional[Signal]:
        """Create a funding signal from scraped data."""

        # We need at minimum a company name and domain
        company_name = details.company_name
        if not company_name:
            logger.warning("No company name found in article")
            return None

        # Extract domain from website URL
        company_domain = None
        if details.company_website_url:
            company_domain = extract_domain(details.company_website_url)

        if not company_domain:
            logger.warning(f"Could not extract domain for {company_name}")
            return None

        # Build the data dict
        data = {}

        # Funding-specific data
        if details.amount:
            data["amount"] = details.amount
        if details.round:
            data["round"] = details.round
        if details.valuation:
            data["valuation"] = details.valuation
        if details.lead_investor:
            data["lead_investor"] = details.lead_investor
        if details.total_funding:
            data["total_funding"] = details.total_funding

        # Company snapshot data (from profile)
        if company_snapshot:
            if company_snapshot.employee_count:
                data["employee_count"] = company_snapshot.employee_count
            if company_snapshot.year_founded:
                data["year_founded"] = company_snapshot.year_founded
            if company_snapshot.location:
                data["location"] = company_snapshot.location
            if company_snapshot.industries:
                data["industries"] = company_snapshot.industries
            if company_snapshot.tech_stack:
                data["tech_stack"] = company_snapshot.tech_stack
            if company_snapshot.open_positions:
                data["open_positions"] = company_snapshot.open_positions
            if company_snapshot.jobs_by_department:
                data["jobs_by_department"] = company_snapshot.jobs_by_department

        # Determine signal date
        signal_date = details.published_date or article.published_date
        if not signal_date:
            signal_date = datetime.now().strftime("%Y-%m-%d")

        return Signal(
            company_name=company_name,
            company_domain=company_domain,
            category="company_funding",
            signal_type="funding",
            source=self.source,
            source_url=article.url,
            title=details.title or article.title,
            signal_date=signal_date,
            data=data,
        )

    async def scrape_hiring(
        self,
        max_jobs_pages: int = 5,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape BuiltIn jobs page for hiring signals.

        Args:
            max_jobs_pages: Maximum job pages to scrape
            min_jobs_per_company: Minimum jobs to create a signal for a company

        Returns:
            List of hiring signal dicts ready for webhook upload
        """
        logger.info(f"Starting BuiltIn hiring scraper for {self.region}")
        logger.info(f"Scraping {max_jobs_pages} job pages, min {min_jobs_per_company} jobs per company")

        signals = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()

            try:
                # Step 1: Scrape jobs from jobs pages
                jobs = await self._scrape_jobs_list(page, max_pages=max_jobs_pages)
                logger.info(f"Found {len(jobs)} total job listings")

                # Step 2: Group jobs by company
                companies = self._group_jobs_by_company(jobs)
                logger.info(f"Found {len(companies)} unique companies")

                # Step 3: Filter companies by minimum job count
                companies = [c for c in companies if c.job_count >= min_jobs_per_company]
                logger.info(f"{len(companies)} companies have >= {min_jobs_per_company} jobs")

                # Step 4: Create signals from job data (no company profile scraping)
                # Apollo will enrich with domain/employee count in production
                for i, company in enumerate(companies, 1):
                    logger.info(f"Processing company {i}/{len(companies)}: {company.company_name} ({company.job_count} jobs)")

                    signal = self._create_hiring_signal(company)
                    if signal:
                        signals.append(signal.to_dict())
                        logger.info(f"  Created hiring signal for {signal.company_name}")

            finally:
                await browser.close()

        logger.info(f"Hiring scrape complete. Found {len(signals)} signals.")
        return signals

    async def _scrape_jobs_list(
        self,
        page: Page,
        max_pages: int = 5,
    ) -> list[JobListing]:
        """Scrape jobs from the jobs list pages."""
        jobs = []
        seen_urls = set()

        for page_num in range(1, max_pages + 1):
            url = f"{self.base_url}/jobs"
            if page_num > 1:
                url += f"?page={page_num}"

            logger.info(f"Scraping jobs page {page_num}: {url}")

            try:
                await page.goto(url, wait_until="networkidle", timeout=30000)
            except Exception as e:
                logger.error(f"Error loading jobs page {page_num}: {e}")
                break

            # Find all job cards - they contain links to /job/ and /company/
            # Each job listing has: company logo, company name, job title, posted time, work type, location
            job_links = await page.query_selector_all('a[href*="/job/"]')

            page_jobs = 0
            for job_link in job_links:
                href = await job_link.get_attribute("href")
                if not href or href in seen_urls:
                    continue

                seen_urls.add(href)

                # Get job title directly from the link text
                # (the link IS the job title - structure is h2 > a)
                job_title = await job_link.inner_text()
                if not job_title:
                    continue

                job_title = job_title.strip()
                if len(job_title) < 3:
                    continue

                # Find the parent container to get company info
                # Navigate up multiple levels to find the job card container
                parent = await job_link.evaluate_handle(
                    "el => el.closest('div[class]')?.parentElement?.parentElement?.parentElement || el.parentElement?.parentElement?.parentElement?.parentElement"
                )

                company_name = None
                company_url = None
                posted_time = None
                work_type = None
                location = None

                if parent:
                    parent_text = await parent.inner_text()

                    # Get company link - find any link to /company/ that's not a Logo link
                    company_links = await parent.query_selector_all('a[href*="/company/"]')
                    for company_link in company_links:
                        link_text = await company_link.inner_text()
                        link_href = await company_link.get_attribute("href")
                        # Skip logo links (they have no text or just "Logo" in text)
                        if link_text and "logo" not in link_text.lower() and len(link_text.strip()) > 0:
                            company_name = link_text.strip()
                            company_url = link_href
                            break

                    # Get posted time - look for text like "An Hour Ago", "3 Hours Ago"
                    time_match = re.search(r'((?:Reposted\s+)?(?:\d+\s+)?(?:An?\s+)?(?:Minutes?|Hours?|Days?|Weeks?)\s+Ago)', parent_text, re.IGNORECASE)
                    if time_match:
                        posted_time = time_match.group(1).strip()

                    # Get work type - Remote, Hybrid, In-Office
                    if "Remote" in parent_text:
                        work_type = "Remote"
                    elif "Hybrid" in parent_text:
                        work_type = "Hybrid"
                    elif "In-Office" in parent_text:
                        work_type = "In-Office"

                    # Get location
                    loc_match = re.search(r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*[A-Z]{2})', parent_text)
                    if loc_match:
                        location = loc_match.group(1)

                if not company_name or not company_url:
                    continue

                job = JobListing(
                    title=job_title,
                    job_url=urljoin(self.base_url, href),
                    company_name=company_name,
                    company_builtin_url=urljoin(self.base_url, company_url),
                    posted_time=posted_time or "Unknown",
                    work_type=work_type,
                    location=location,
                )
                jobs.append(job)
                page_jobs += 1

            logger.info(f"  Found {page_jobs} jobs on page {page_num}")

            await asyncio.sleep(self.request_delay)

        return jobs

    def _group_jobs_by_company(self, jobs: list[JobListing]) -> list[CompanyJobs]:
        """Group job listings by company."""
        company_map: dict[str, CompanyJobs] = {}

        for job in jobs:
            key = job.company_builtin_url
            if key not in company_map:
                company_map[key] = CompanyJobs(
                    company_name=job.company_name,
                    company_builtin_url=job.company_builtin_url,
                )
            company_map[key].jobs.append(job)

        # Sort by job count descending
        return sorted(company_map.values(), key=lambda c: c.job_count, reverse=True)

    def _create_hiring_signal(
        self,
        company: CompanyJobs,
    ) -> Signal:
        """Create a hiring signal from job listings.

        Note: company_domain is left empty - Apollo will enrich in production.
        """
        # Build the data dict
        data = {
            "new_jobs_count": company.job_count,
            "job_titles": company.job_titles[:10],  # Limit to 10 titles
            "builtin_company_url": company.company_builtin_url,
        }

        # Categorize jobs by work type
        work_types = {}
        for job in company.jobs:
            if job.work_type:
                work_types[job.work_type] = work_types.get(job.work_type, 0) + 1
        if work_types:
            data["jobs_by_work_type"] = work_types

        # Get locations from jobs
        locations = list(set(job.location for job in company.jobs if job.location))
        if locations:
            data["locations"] = locations

        # Create title
        title = f"{company.company_name} is hiring: {company.job_count} new positions"

        return Signal(
            company_name=company.company_name,
            company_domain="",  # Apollo will enrich in production
            category="company_hiring",
            signal_type="new_jobs",
            source=self.source,
            source_url=company.company_builtin_url,
            title=title,
            signal_date=datetime.now().strftime("%Y-%m-%d"),
            data=data,
        )


async def main():
    """Run the scraper as a standalone script."""
    import argparse
    import json

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    parser = argparse.ArgumentParser(description="BuiltIn Signal Scraper")
    parser.add_argument("--type", default="funding", choices=["funding", "hiring", "all"],
                        help="Signal type to scrape (default: funding)")
    parser.add_argument("--region", default="nyc", choices=list(REGIONS.keys()),
                        help="Region to scrape (default: nyc)")
    parser.add_argument("--days", type=int, default=7,
                        help="Days to look back for funding articles (default: 7)")
    parser.add_argument("--pages", type=int, default=5,
                        help="Pages to scrape (default: 5)")
    parser.add_argument("--min-jobs", type=int, default=1,
                        help="Minimum jobs per company for hiring signals (default: 1)")
    parser.add_argument("--output", default=None,
                        help="Output JSON file (default: stdout)")
    parser.add_argument("--no-headless", action="store_true",
                        help="Run browser in visible mode")

    args = parser.parse_args()

    scraper = BuiltInSignalScraper(
        region=args.region,
        headless=not args.no_headless,
    )

    signals = []

    if args.type in ["funding", "all"]:
        funding_signals = await scraper.scrape(
            days=args.days,
            max_articles_pages=args.pages,
        )
        signals.extend(funding_signals)
        print(f"Found {len(funding_signals)} funding signals")

    if args.type in ["hiring", "all"]:
        hiring_signals = await scraper.scrape_hiring(
            max_jobs_pages=args.pages,
            min_jobs_per_company=args.min_jobs,
        )
        signals.extend(hiring_signals)
        print(f"Found {len(hiring_signals)} hiring signals")

    output = json.dumps(signals, indent=2)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Wrote {len(signals)} total signals to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    asyncio.run(main())
