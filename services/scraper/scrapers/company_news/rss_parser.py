"""
RSS/Atom Feed Detection and Parsing

Detects RSS/Atom feeds from HTML pages and parses them to extract articles
with reliable publication dates.

RSS feeds provide more reliable date information than HTML scraping.
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator, List, Optional
from urllib.parse import urljoin, urlparse

import feedparser
import httpx
from bs4 import BeautifulSoup

from core.infrastructure.logging import logger
from scrapers.company_news.config import CrawlConfig
from scrapers.company_news.date_extractor import parse_iso_date
from scrapers.company_news.models import NewsArticle


# Common feed paths to probe if no link is found in HTML
FEED_PATHS = [
    "/feed",
    "/rss",
    "/rss.xml",
    "/atom.xml",
    "/feed.xml",
    "/index.xml",
    "/blog/feed",
    "/blog/rss",
    "/news/feed",
    "/feed/atom",
]


class RSSParser:
    """
    Detect and parse RSS/Atom feeds from websites.

    Usage:
        parser = RSSParser()
        feed_url = await parser.detect_feed_url(html, page_url)
        if feed_url:
            articles = await parser.parse_feed(feed_url)
    """

    def __init__(self, http_client: Optional[httpx.AsyncClient] = None):
        """
        Initialize RSS parser.

        Args:
            http_client: Optional httpx client. If not provided, creates one per request.
        """
        self._http_client = http_client

    @asynccontextmanager
    async def _get_http_client(self) -> AsyncIterator[httpx.AsyncClient]:
        """Get HTTP client, using injected client or creating a temporary one."""
        if self._http_client:
            yield self._http_client
        else:
            async with httpx.AsyncClient(
                timeout=CrawlConfig.RSS_FETCH_TIMEOUT_SECONDS, follow_redirects=True
            ) as client:
                yield client

    async def detect_feed_url(self, html: str, page_url: str) -> Optional[str]:
        """
        Detect RSS/Atom feed URL from HTML page.

        Checks:
        1. <link rel="alternate" type="application/rss+xml"> tags
        2. <link rel="alternate" type="application/atom+xml"> tags
        3. Common feed paths (probing)

        Args:
            html: HTML content of the page
            page_url: URL of the page (for resolving relative URLs)

        Returns:
            Feed URL if found, None otherwise
        """
        soup = BeautifulSoup(html, "html.parser")

        # Strategy 1: Look for RSS link tags
        rss_link = soup.find("link", rel="alternate", type="application/rss+xml")
        if rss_link and "href" in rss_link.attrs:
            feed_url = urljoin(page_url, rss_link["href"])
            logger.debug(f"Found RSS feed link: {feed_url}")
            return feed_url

        # Strategy 2: Look for Atom link tags
        atom_link = soup.find("link", rel="alternate", type="application/atom+xml")
        if atom_link and "href" in atom_link.attrs:
            feed_url = urljoin(page_url, atom_link["href"])
            logger.debug(f"Found Atom feed link: {feed_url}")
            return feed_url

        # Strategy 3: Probe common feed paths
        parsed = urlparse(page_url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        feed_url = await self._probe_feed_paths(base_url)
        if feed_url:
            logger.debug(f"Found feed via probing: {feed_url}")
            return feed_url

        logger.debug(f"No RSS/Atom feed found for {page_url}")
        return None

    async def _probe_feed_paths(self, base_url: str) -> Optional[str]:
        """
        Probe common feed paths to find a valid feed.

        Args:
            base_url: Base URL of the site (scheme + netloc)

        Returns:
            Feed URL if found, None otherwise
        """
        async with self._get_http_client() as client:
            for path in FEED_PATHS:
                url = f"{base_url}{path}"
                try:
                    response = await client.head(url)
                    if response.status_code == 200:
                        content_type = (
                            response.headers["content-type"]
                            if "content-type" in response.headers
                            else ""
                        )
                        if any(
                            t in content_type
                            for t in ["xml", "rss", "atom", "application/feed"]
                        ):
                            return url
                except httpx.RequestError:
                    continue

        return None

    async def parse_feed(
        self, feed_url: str, max_articles: int = 10
    ) -> List[NewsArticle]:
        """
        Parse RSS/Atom feed and extract articles.

        Args:
            feed_url: URL of the RSS/Atom feed
            max_articles: Maximum number of articles to return

        Returns:
            List of NewsArticle objects with publication dates
        """
        try:
            # Fetch feed content
            async with self._get_http_client() as client:
                response = await client.get(feed_url)
                response.raise_for_status()
                feed_content = response.text

            # Parse with feedparser
            feed = feedparser.parse(feed_content)

            if feed.bozo and not feed.entries:
                # Feed is malformed and has no entries
                logger.warning(f"Malformed feed at {feed_url}: {feed.bozo_exception}")
                return []

            articles: List[NewsArticle] = []

            for entry in feed.entries[:max_articles]:
                # Extract title
                title = entry["title"] if "title" in entry else "Untitled"

                # Extract URL
                if "link" not in entry:
                    continue
                url = entry["link"]
                if not url:
                    continue

                # Extract publication date
                published_date = self._extract_entry_date(entry)

                # Extract content preview
                content_preview = self._extract_content_preview(entry)

                articles.append(
                    NewsArticle(
                        url=url,
                        title=title,
                        content_preview=content_preview,
                        published_date=published_date.isoformat() if published_date else None,
                    )
                )

            logger.info(f"Parsed {len(articles)} articles from feed: {feed_url}")
            return articles

        except httpx.RequestError as e:
            logger.error(f"Failed to fetch feed {feed_url}: {e}")
            return []

    def _extract_entry_date(self, entry: dict) -> Optional[datetime]:
        """
        Extract publication date from feed entry.

        Feedparser normalizes dates into time.struct_time in published_parsed
        or updated_parsed fields.

        Args:
            entry: Feedparser entry dict

        Returns:
            Timezone-aware datetime in UTC, or None if no date found
        """
        # Try published_parsed first (most common)
        if "published_parsed" in entry and entry["published_parsed"]:
            return self._struct_time_to_datetime(entry["published_parsed"])

        # Fall back to updated_parsed
        if "updated_parsed" in entry and entry["updated_parsed"]:
            return self._struct_time_to_datetime(entry["updated_parsed"])

        # Try raw date strings as last resort
        for field in ["published", "updated", "date"]:
            if field in entry and entry[field]:
                parsed = self._parse_rss_date_string(entry[field])
                if parsed:
                    return parsed

        return None

    def _struct_time_to_datetime(self, struct_time) -> Optional[datetime]:
        """Convert time.struct_time to timezone-aware datetime."""
        try:
            # struct_time is a named tuple with tm_year, tm_mon, etc.
            dt = datetime(
                year=struct_time.tm_year,
                month=struct_time.tm_mon,
                day=struct_time.tm_mday,
                hour=struct_time.tm_hour,
                minute=struct_time.tm_min,
                second=struct_time.tm_sec,
                tzinfo=timezone.utc,
            )
            return dt
        except (AttributeError, TypeError, ValueError) as e:
            logger.debug(f"Failed to convert struct_time: {e}")
            return None

    def _parse_rss_date_string(self, date_str: str) -> Optional[datetime]:
        """
        Parse common RSS date formats.

        RSS uses RFC 822 dates, Atom uses RFC 3339 (ISO 8601).
        """
        if not date_str:
            return None

        # Try ISO format first (Atom feeds use ISO 8601)
        parsed = parse_iso_date(date_str)
        if parsed:
            return parsed

        # RFC 822 formats (RSS feeds)
        rfc822_formats = [
            "%a, %d %b %Y %H:%M:%S %z",
            "%a, %d %b %Y %H:%M:%S %Z",
            "%d %b %Y %H:%M:%S %z",
        ]

        for fmt in rfc822_formats:
            try:
                dt = datetime.strptime(date_str, fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except ValueError:
                continue

        return None

    def _extract_content_preview(self, entry: dict) -> str:
        """
        Extract content preview from feed entry.

        Tries summary, then content, then description.
        Strips HTML tags and limits to 500 chars.
        """
        content = ""

        # Try summary first (usually a clean excerpt)
        if "summary" in entry and entry["summary"]:
            content = entry["summary"]
        # Try content (may be full article)
        elif "content" in entry and entry["content"]:
            # content is a list of dicts with 'value' key
            content_list = entry["content"]
            if content_list and isinstance(content_list, list):
                first_content = content_list[0]
                if isinstance(first_content, dict) and "value" in first_content:
                    content = first_content["value"]
        # Try description
        elif "description" in entry and entry["description"]:
            content = entry["description"]

        # Strip HTML tags
        if content:
            soup = BeautifulSoup(content, "html.parser")
            content = soup.get_text(separator=" ", strip=True)

        return content[:CrawlConfig.CONTENT_PREVIEW_LENGTH] if content else ""


# Singleton instance for convenience
rss_parser = RSSParser()
