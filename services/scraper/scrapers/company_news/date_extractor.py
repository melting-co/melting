"""
Article Date Extraction

Extracts publication dates from article HTML using multiple strategies
in order of reliability:
1. JSON-LD structured data (Schema.org)
2. <time> elements with datetime attribute
3. Meta tags (Open Graph, Schema.org)
4. Visible text patterns

Returns dates as timezone-aware datetime objects (UTC).
"""

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from bs4 import BeautifulSoup

from core.infrastructure.logging import logger


def parse_iso_date(date_str: str) -> Optional[datetime]:
    """
    Parse ISO 8601 format dates.

    Handles:
    - Standard ISO format (2024-01-15T10:30:00)
    - Z suffix (2024-01-15T10:30:00Z)
    - Timezone offsets (2024-01-15T10:30:00+00:00)
    - Date only (2024-01-15)

    Args:
        date_str: Date string in ISO 8601 format

    Returns:
        Timezone-aware datetime in UTC, or None if parsing fails
    """
    if not date_str:
        return None

    # Clean up the string
    date_str = date_str.strip()

    # Handle 'Z' suffix
    if date_str.endswith("Z"):
        date_str = date_str[:-1] + "+00:00"

    # Try Python's fromisoformat first (handles most ISO variants)
    try:
        dt = datetime.fromisoformat(date_str)
        # Ensure timezone-aware (UTC if not specified)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        pass

    # Fallback: try common ISO formats
    iso_formats = [
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
    ]

    for fmt in iso_formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue

    return None


class DateExtractor:
    """
    Extract publication dates from article HTML.

    Usage:
        extractor = DateExtractor()
        published_date = extractor.extract_date(html)
    """

    # JSON-LD types that contain article dates
    JSONLD_ARTICLE_TYPES = [
        "Article",
        "NewsArticle",
        "BlogPosting",
        "TechArticle",
        "WebPage",
        "ReportageNewsArticle",
    ]

    def extract_date(self, html: str) -> Optional[datetime]:
        """
        Extract the publication date from article HTML.

        Tries multiple extraction strategies in order of reliability.

        Args:
            html: Raw HTML content of the article page

        Returns:
            Timezone-aware datetime in UTC, or None if no date found
        """
        soup = BeautifulSoup(html, "html.parser")

        # Strategy 1: JSON-LD structured data (most reliable)
        date = self._extract_from_jsonld(soup)
        if date:
            logger.debug(f"Date extracted from JSON-LD: {date}")
            return date

        # Strategy 2: <time> elements with datetime attribute
        date = self._extract_from_time_elements(soup)
        if date:
            logger.debug(f"Date extracted from <time> element: {date}")
            return date

        # Strategy 3: Meta tags (Open Graph, Schema.org)
        date = self._extract_from_meta_tags(soup)
        if date:
            logger.debug(f"Date extracted from meta tag: {date}")
            return date

        # Strategy 4: Visible text patterns (least reliable)
        date = self._extract_from_visible_text(soup)
        if date:
            logger.debug(f"Date extracted from visible text: {date}")
            return date

        logger.debug("No date found in article HTML")
        return None

    def _extract_from_jsonld(self, soup: BeautifulSoup) -> Optional[datetime]:
        """Extract date from JSON-LD structured data."""
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                if not script.string:
                    continue

                data = json.loads(script.string)

                # Handle both single objects and arrays
                items = data if isinstance(data, list) else [data]

                for item in items:
                    if not isinstance(item, dict):
                        continue

                    # Check @type for article-like content
                    if "@type" in item:
                        item_type = item["@type"]
                        if isinstance(item_type, list):
                            item_type = item_type[0] if item_type else None

                        if item_type in self.JSONLD_ARTICLE_TYPES:
                            # Prefer datePublished, fall back to dateModified
                            if "datePublished" in item:
                                parsed = self._parse_iso_date(item["datePublished"])
                                if parsed:
                                    return parsed
                            if "dateModified" in item:
                                parsed = self._parse_iso_date(item["dateModified"])
                                if parsed:
                                    return parsed

                    # Also check @graph structure
                    if "@graph" in item:
                        for graph_item in item["@graph"]:
                            if not isinstance(graph_item, dict):
                                continue
                            if "@type" not in graph_item:
                                continue

                            graph_type = graph_item["@type"]
                            if graph_type in self.JSONLD_ARTICLE_TYPES:
                                if "datePublished" in graph_item:
                                    parsed = self._parse_iso_date(
                                        graph_item["datePublished"]
                                    )
                                    if parsed:
                                        return parsed
                                if "dateModified" in graph_item:
                                    parsed = self._parse_iso_date(
                                        graph_item["dateModified"]
                                    )
                                    if parsed:
                                        return parsed

            except (json.JSONDecodeError, TypeError, KeyError) as e:
                # Malformed JSON-LD in external HTML - log and continue to next script
                logger.debug(f"Failed to parse JSON-LD block: {e}")
                continue

        return None

    def _extract_from_time_elements(self, soup: BeautifulSoup) -> Optional[datetime]:
        """Extract date from <time> elements with datetime attribute."""
        # Find all <time> elements with datetime attribute
        time_elements = soup.find_all("time", datetime=True)

        for time_el in time_elements:
            datetime_attr = time_el["datetime"]
            if datetime_attr:
                parsed = self._parse_iso_date(datetime_attr)
                if parsed:
                    return parsed

        return None

    def _extract_from_meta_tags(self, soup: BeautifulSoup) -> Optional[datetime]:
        """Extract date from meta tags."""
        # Common meta tag names for article dates
        meta_properties = [
            "article:published_time",  # Open Graph
            "og:published_time",
            "article:modified_time",
            "datePublished",  # Schema.org
            "date",
            "pubdate",
            "publish_date",
            "DC.date.issued",  # Dublin Core
        ]

        for prop in meta_properties:
            # Check both property and name attributes
            meta = soup.find("meta", property=prop) or soup.find(
                "meta", attrs={"name": prop}
            )
            if meta and "content" in meta.attrs:
                parsed = self._parse_iso_date(meta["content"])
                if parsed:
                    return parsed

        return None

    def _extract_from_visible_text(self, soup: BeautifulSoup) -> Optional[datetime]:
        """
        Extract date from visible text patterns.

        This is the least reliable method - only use as fallback.
        Looks for common date patterns in article header/byline areas.
        """
        # Common selectors for article metadata
        selectors = [
            ".post-date",
            ".article-date",
            ".entry-date",
            ".published",
            ".byline",
            ".meta",
            ".post-meta",
            ".article-meta",
            "time",
            ".timestamp",
            ".date",
            # Additional patterns for modern sites
            "[class*='date']",
            "[class*='time']",
            "[class*='publish']",
            ".agate",  # Anthropic uses this
            ".subtitle",
            ".article-info",
            ".post-info",
        ]

        for selector in selectors:
            elements = soup.select(selector)
            for el in elements[:3]:  # Limit to first 3 matches
                text = el.get_text(strip=True)
                parsed = self._parse_text_date(text)
                if parsed:
                    return parsed

        # Last resort: scan article header area for date patterns
        # Look in first 1000 chars of article/main content
        article = soup.find("article") or soup.find("main") or soup.find("body")
        if article:
            header_text = article.get_text(separator=" ", strip=True)[:1000]
            parsed = self._parse_text_date(header_text)
            if parsed:
                return parsed

        # Final fallback: look for any element containing a date-like pattern
        # near the title (h1) - common in modern blog layouts
        h1 = soup.find("h1")
        if h1:
            # Check siblings and parent's children near the h1
            parent = h1.parent
            if parent:
                # Get text from the parent container (usually contains title + meta)
                parent_text = parent.get_text(separator=" ", strip=True)[:500]
                parsed = self._parse_text_date(parent_text)
                if parsed:
                    return parsed

        return None

    def _parse_iso_date(self, date_str: str) -> Optional[datetime]:
        """Parse ISO 8601 format dates. Delegates to standalone function."""
        return parse_iso_date(date_str)

    def _parse_text_date(self, text: str) -> Optional[datetime]:
        """
        Parse date from natural language text.

        Handles formats like:
        - "December 25, 2024"
        - "Dec 25, 2024"
        - "25 December 2024"
        - "25 Dec 2024"
        - Relative dates: "2 days ago", "yesterday"
        """
        if not text:
            return None

        text = text.strip()
        text_lower = text.lower()

        # Handle relative dates
        relative_date = self._parse_relative_date(text_lower)
        if relative_date:
            return relative_date

        # Try month name formats
        # Pattern: "Month Day, Year" or "Month Day Year"
        month_pattern = r"(\w+)\s+(\d{1,2}),?\s+(\d{4})"
        match = re.search(month_pattern, text, re.IGNORECASE)
        if match:
            month_str, day_str, year_str = match.groups()
            for fmt in ["%B %d %Y", "%b %d %Y"]:  # Full and abbreviated month
                try:
                    dt = datetime.strptime(f"{month_str} {day_str} {year_str}", fmt)
                    return dt.replace(tzinfo=timezone.utc)
                except ValueError:
                    # Month name doesn't match format, try next
                    continue

        # Pattern: "Day Month Year"
        day_first_pattern = r"(\d{1,2})\s+(\w+)\s+(\d{4})"
        match = re.search(day_first_pattern, text, re.IGNORECASE)
        if match:
            day_str, month_str, year_str = match.groups()
            for fmt in ["%d %B %Y", "%d %b %Y"]:
                try:
                    dt = datetime.strptime(f"{day_str} {month_str} {year_str}", fmt)
                    return dt.replace(tzinfo=timezone.utc)
                except ValueError:
                    # Month name doesn't match format, try next
                    continue

        return None

    def _parse_relative_date(self, text: str) -> Optional[datetime]:
        """Parse relative dates like 'yesterday', '2 days ago'."""
        now = datetime.now(timezone.utc)

        if "today" in text:
            return now.replace(hour=0, minute=0, second=0, microsecond=0)

        if "yesterday" in text:
            return (now - timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )

        # Pattern: "X days/weeks/months ago"
        ago_pattern = r"(\d+)\s+(day|week|month|hour|minute)s?\s+ago"
        match = re.search(ago_pattern, text)
        if match:
            amount = int(match.group(1))
            unit = match.group(2)

            if unit == "day":
                return (now - timedelta(days=amount)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
            elif unit == "week":
                return (now - timedelta(weeks=amount)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
            elif unit == "month":
                return (now - timedelta(days=amount * 30)).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
            elif unit == "hour":
                return now - timedelta(hours=amount)
            elif unit == "minute":
                return now - timedelta(minutes=amount)

        return None


# Singleton instance for convenience
date_extractor = DateExtractor()
