"""
TechCrunch Signal Scraper - Extracts funding signals from TechCrunch's Fundraising category.

This scraper:
1. Fetches the TechCrunch fundraising RSS feed (fast, no browser needed)
2. Filters articles to identify funding announcements
3. Extracts funding details (amount, round, company name) via regex
4. Visits article pages with httpx to find company website links
5. Returns structured signals ready for webhook upload

Usage:
    from local.signals.techcrunch_scraper import TechCrunchSignalScraper

    scraper = TechCrunchSignalScraper()

    # Scrape funding signals
    signals = await scraper.scrape(days=7)

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import httpx

from .models import Signal
from .utils import is_within_days

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================


@dataclass
class Article:
    """Raw article from RSS feed."""

    title: str
    link: str
    author: Optional[str] = None
    pub_date: Optional[str] = None
    categories: list[str] = field(default_factory=list)
    description: Optional[str] = None


# ============================================================================
# Constants
# ============================================================================

# RSS feed URL for TechCrunch fundraising category
RSS_FEED_URL = "https://techcrunch.com/category/fundraising/feed/"

# Keywords that indicate a SPECIFIC funding announcement (not just VC news)
FUNDING_KEYWORDS = [
    "raises",
    "raised",
    "secures",
    "secured",
    "closes",
    "closed",
    "lands",
    "landed",
    "nabs",
    "nabbed",
    "gets",
    "series a",
    "series b",
    "series c",
    "series d",
    "series e",
    "series f",
    "seed round",
    "seed funding",
    "pre-seed",
    "valuation",
    "valued at",
]

# Keywords that indicate generic VC/investor news (NOT a specific funding round)
NOISE_KEYWORDS = [
    "investors predict",
    "investors say",
    "investors share",
    "investors dish",
    "vcs predict",
    "vcs say",
    "vcs share",
    "vcs spill",
    "what to remember",
    "how to make",
    "according to investors",
    "predictions",
    "predicts",
    "will bring",
    "next year",
    "tips for",
    "advice for",
    "guide to",
    "what we learned",
    "lessons from",
    "top stories",
    "week in review",
    "roundup",
]

# Patterns for extracting funding amounts
AMOUNT_PATTERNS = [
    r"\$(\d+(?:\.\d+)?)\s*(million|billion|M|B|m|b)",  # $50 million, $1.5B
    r"\$(\d+(?:\.\d+)?)(M|B)",  # $50M, $1.5B (no space)
    r"(\d+(?:\.\d+)?)\s*(million|billion)\s*(?:dollars|\$)",  # 50 million dollars
]

# Patterns for round types
ROUND_PATTERNS = [
    r"(Series\s*[A-H])",  # Series A, Series B, etc.
    r"(Seed(?:\s+round)?)",  # Seed, Seed round
    r"(Pre-[Ss]eed)",  # Pre-Seed, Pre-seed
    r"(Bridge\s+round)",
    r"(Growth\s+round)",
    r"(Late-stage)",
    r"(Extension)",
]

class TechCrunchSignalScraper:
    """
    Scraper for extracting funding signals from TechCrunch.

    Uses RSS feed only (fast, no browser needed). Signals without domains
    stay unlinked; users can link via "Find company" in the UI.
    """

    def __init__(self, timeout: float = 30.0):
        """
        Initialize the scraper.

        Args:
            timeout: HTTP request timeout in seconds for RSS feed fetch
        """
        self.timeout = timeout
        self.source = "techcrunch"

    async def scrape(
        self,
        days: int = 7,
    ) -> list[dict]:
        """
        Scrape TechCrunch for funding signals.

        Args:
            days: Only include articles from the last N days

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info("Starting TechCrunch scraper")
        logger.info(f"Looking back {days} days")

        # Fetch and parse RSS feed
        articles = await self._fetch_rss_feed()
        logger.info(f"Found {len(articles)} articles in RSS feed")

        # Filter to funding articles
        funding_articles = [a for a in articles if self._is_funding_article(a)]
        logger.info(
            f"Filtered to {len(funding_articles)} funding announcements"
        )

        # Process each funding article
        signals = []
        for i, article in enumerate(funding_articles, 1):
            # Parse date and check filter
            signal_date = self._parse_pub_date(article.pub_date)
            if signal_date and not is_within_days(signal_date, days):
                logger.debug(f"Skipping (older than {days} days): {article.title[:50]}...")
                continue

            # Extract funding details from title/description
            details = self._extract_funding_details(article)

            # Create signal (domain left empty; users link via "Find company" in UI)
            signal = self._create_signal(article, details, signal_date)
            if signal:
                signals.append(signal.to_dict())
                amount_str = details["amount"] if "amount" in details else "N/A"
                logger.info(f"  {signal.company_name}: {amount_str}")

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _fetch_rss_feed(self) -> list[Article]:
        """Fetch and parse TechCrunch fundraising RSS feed."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                RSS_FEED_URL,
                headers={
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
                },
            )
            response.raise_for_status()
            xml_content = response.text

        return self._parse_rss(xml_content)

    def _parse_rss(self, xml_content: str) -> list[Article]:
        """Parse RSS XML into Article objects."""
        namespaces = {
            "dc": "http://purl.org/dc/elements/1.1/",
            "content": "http://purl.org/rss/1.0/modules/content/",
        }

        root = ET.fromstring(xml_content)
        articles = []

        for item in root.findall(".//item"):
            title_elem = item.find("title")
            link_elem = item.find("link")

            if title_elem is None or link_elem is None:
                continue

            article = Article(
                title=title_elem.text or "",
                link=link_elem.text or "",
            )

            # Author (dc:creator)
            creator = item.find("dc:creator", namespaces)
            if creator is not None and creator.text:
                article.author = creator.text

            # Publication date
            pub_date = item.find("pubDate")
            if pub_date is not None and pub_date.text:
                article.pub_date = pub_date.text

            # Categories
            for cat in item.findall("category"):
                if cat.text:
                    article.categories.append(cat.text)

            # Description (clean HTML tags)
            desc = item.find("description")
            if desc is not None and desc.text:
                article.description = re.sub(r"<[^>]+>", "", desc.text).strip()

            articles.append(article)

        return articles

    def _is_funding_article(self, article: Article) -> bool:
        """Check if article announces a specific funding round (not generic VC news)."""
        text = f"{article.title} {article.description or ''}".lower()

        # Exclude noise articles (predictions, tips, etc.)
        if any(kw in text for kw in NOISE_KEYWORDS):
            return False

        # Must have a funding keyword
        return any(kw in text for kw in FUNDING_KEYWORDS)

    def _extract_funding_details(self, article: Article) -> dict:
        """
        Extract funding amount, round type, company name from article.

        Returns dict with optional keys: amount, round, company_name, investors
        """
        details: dict = {}
        text = f"{article.title} {article.description or ''}"

        # Extract amount
        for pattern in AMOUNT_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                details["amount"] = self._normalize_amount(
                    match.group(1), match.group(2)
                )
                break

        # Extract round type
        for pattern in ROUND_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                details["round"] = match.group(1)
                break

        # Extract company name from title
        company_name = self._extract_company_name(article.title)
        if company_name:
            details["company_name"] = company_name

        # Extract lead investor
        investors = self._extract_investors(text)
        if investors:
            details["lead_investor"] = investors[0]  # First investor is usually lead

        return details

    def _normalize_amount(self, amount_str: str, unit: str) -> str:
        """Normalize funding amount to standard format (e.g., '50M', '1.5B')."""
        amount = float(amount_str)
        unit_lower = unit.lower()

        if unit_lower in ("b", "billion"):
            return f"{amount}B"
        elif unit_lower in ("m", "million"):
            return f"{amount}M"
        return f"{amount_str}{unit.upper()}"

    def _extract_company_name(self, title: str) -> Optional[str]:
        """Extract company name from article title."""
        # Patterns for different headline styles (order matters - more specific first)
        company_patterns = [
            # "X-backed CompanyName raises" - e.g., "Bill Gates-backed Type One Energy raises"
            r"(?:\w+[- ]backed|backed by \w+)\s+([A-Z][A-Za-z0-9\s]+?)\s+(?:raises|lands|secures|closes|hits|nabs|gets)",
            # "X maker CompanyName hits/raises" - e.g., "Robotics software maker Skild AI hits"
            r"(?:maker|startup|company)\s+([A-Z][A-Za-z0-9\s]+?)\s+(?:raises|lands|secures|closes|hits|nabs|gets|triples|doubles)",
            # "CompanyName triples/doubles its valuation" - e.g., "Parloa triples its valuation"
            r"^([A-Z][A-Za-z0-9\.\-]+(?:\s+[A-Z][A-Za-z0-9\.\-]+)?)\s+(?:triples|doubles|quadruples)\s+(?:its|their)",
            # "CompanyName raises $X" at start of headline (allow multi-word names)
            r"^([A-Z][A-Za-z0-9\.\-]+(?:\s+[A-Z][A-Za-z0-9\.\-]+){0,3})\s+(?:raises|lands|secures|closes|hits|nabs|gets)\s+\$",
            # "CompanyName, a startup..." or "CompanyName, the AI company..."
            r"^([A-Z][A-Za-z0-9\.\-]+(?:\s+[A-Z][A-Za-z0-9\.\-]+)?),\s+(?:a|the|an)",
            # "CompanyName's Series A" or "CompanyName's $50M round"
            r"^([A-Z][A-Za-z0-9\.\-]+(?:\s+[A-Z][A-Za-z0-9\.\-]+)?)['']s",
        ]

        # False positive prefixes to filter out
        false_positives = {
            "the",
            "a",
            "an",
            "this",
            "these",
            "how",
            "why",
            "what",
            "who",
            "when",
            "india",
            "indian",
            "european",
            "china",
            "chinese",
            "us",
            "uk",
            "investors",
            "vcs",
            "founders",
            "startups",
            "robotics",
            "software",
            "every",
            "all",
        }

        for pattern in company_patterns:
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                company = match.group(1).strip()
                if company.lower() not in false_positives and len(company) > 1:
                    return company

        return None

    def _extract_investors(self, text: str) -> list[str]:
        """Extract investor names from text."""
        investors = []

        investor_patterns = [
            r"led by ([A-Z][A-Za-z0-9\s\.\-&']+?)(?:'s|'s|\.|,|$)",
            r"from ([A-Z][A-Za-z0-9\s\.\-&]+?)(?:\.|,|$)",
            r"backed by ([A-Z][A-Za-z0-9\s\.\-&]+?)(?:\.|,|$)",
            r"with ([A-Z][A-Za-z0-9\s\.\-&]+?) (?:leading|participating)",
        ]

        for pattern in investor_patterns:
            matches = re.findall(pattern, text)
            for m in matches:
                investor = m.strip()
                # Clean up investor name
                investor = re.sub(r"['']s$", "", investor)
                if len(investor) > 2 and investor not in investors:
                    investors.append(investor)

        return investors

    def _parse_pub_date(self, pub_date: Optional[str]) -> Optional[str]:
        """
        Parse RSS pubDate to ISO format (YYYY-MM-DD).

        RSS format: "Thu, 16 Jan 2026 18:23:51 +0000"
        """
        if not pub_date:
            return None

        try:
            # Parse RFC 2822 format
            parsed = datetime.strptime(pub_date, "%a, %d %b %Y %H:%M:%S %z")
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            # Try alternative format without timezone
            try:
                parsed = datetime.strptime(
                    pub_date.rsplit(" ", 1)[0], "%a, %d %b %Y %H:%M:%S"
                )
                return parsed.strftime("%Y-%m-%d")
            except ValueError:
                return None

    def _create_signal(
        self,
        article: Article,
        details: dict,
        signal_date: Optional[str],
    ) -> Optional[Signal]:
        """
        Create a Signal from extracted data.

        Note: company_domain is left empty - users link via "Find company" in UI.
        """
        company_name = details["company_name"] if "company_name" in details else None

        # Build the data dict
        data = {}
        if "amount" in details:
            data["amount"] = details["amount"]
        if "round" in details:
            data["round"] = details["round"]
        if "lead_investor" in details:
            data["lead_investor"] = details["lead_investor"]
        if article.author:
            data["author"] = article.author

        # Use current date if no signal_date
        if not signal_date:
            signal_date = datetime.now().strftime("%Y-%m-%d")

        # Use original article title
        title = article.title

        return Signal(
            company_name=company_name if company_name else "Unknown",
            company_domain="",  # Users link via "Find company" in UI
            category="company_funding",
            signal_type="funding",
            source=self.source,
            source_url=article.link,
            title=title,
            signal_date=signal_date,
            data=data,
        )


async def main():
    """Run the scraper as a standalone script."""
    import argparse
    import json

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )

    parser = argparse.ArgumentParser(description="TechCrunch Signal Scraper")
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Days to look back (default: 7)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON file (default: stdout)",
    )

    args = parser.parse_args()

    scraper = TechCrunchSignalScraper()
    signals = await scraper.scrape(days=args.days)

    output = json.dumps(signals, indent=2)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Wrote {len(signals)} signals to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    asyncio.run(main())
