"""
Sitemap-Based Blog/News Discovery

Uses crawl4ai's AsyncUrlSeeder to find the blog/news listing page from XML sitemaps.
This is more reliable than probing subdomains/paths blindly.

Usage:
    listing_url = await discover_listing_from_sitemap("mistral.ai")
    if listing_url:
        # Use existing article extraction on this URL
        ...
"""

from typing import List, Optional
from urllib.parse import urlparse

from crawl4ai import AsyncUrlSeeder, SeedingConfig

from core.infrastructure.logging import logger


# URL patterns that indicate blog/news content
NEWS_PATTERNS = [
    "*/news/*",
    "*/blog/*",
    "*/blogs/*",
    "*/press/*",
    "*/newsroom/*",
    "*/insights/*",
    "*/articles/*",
    "*/announcements/*",
    "*/updates/*",
]


async def discover_listing_from_sitemap(domain: str) -> Optional[str]:
    """
    Discover the blog/news listing page URL from the site's XML sitemap.

    Uses crawl4ai's AsyncUrlSeeder to:
    1. Fetch and parse sitemap.xml (handles sitemap indexes automatically)
    2. Filter URLs matching news/blog patterns
    3. Extract the listing page URL from common prefix

    Args:
        domain: Company domain (e.g., "mistral.ai")

    Returns:
        The blog/news listing page URL (e.g., "https://mistral.ai/news")
        or None if sitemap not found or no matching URLs.
    """
    logger.info(f"Attempting sitemap discovery for {domain}...")

    all_urls: List[str] = []

    try:
        async with AsyncUrlSeeder() as seeder:
            # Try each pattern to find news/blog URLs
            for pattern in NEWS_PATTERNS:
                try:
                    config = SeedingConfig(
                        source="sitemap",
                        pattern=pattern,
                    )
                    results = await seeder.urls(domain, config)
                    if results:
                        # Extract URL strings from result dicts
                        urls = [r["url"] for r in results if isinstance(r, dict) and "url" in r]
                        if urls:
                            logger.debug(f"Pattern '{pattern}' found {len(urls)} URLs")
                            all_urls.extend(urls)
                            # Found matching URLs, extract listing page and return
                            listing_url = _extract_listing_url(urls)
                            if listing_url:
                                logger.info(f"Sitemap discovery found listing page: {listing_url}")
                                return listing_url
                except Exception as e:
                    logger.debug(f"Pattern '{pattern}' failed: {e}")
                    continue

    except Exception as e:
        logger.warning(f"Sitemap discovery failed for {domain}: {e}")
        return None

    # If we collected URLs but couldn't extract listing, try with all
    if all_urls:
        listing_url = _extract_listing_url(all_urls)
        if listing_url:
            logger.info(f"Sitemap discovery found listing page: {listing_url}")
            return listing_url

    logger.info(f"No news/blog listing found in sitemap for {domain}")
    return None


def _extract_listing_url(article_urls: List[str]) -> Optional[str]:
    """
    Extract the blog/news listing URL from a list of article URLs.

    Finds the common path prefix that represents the listing page.
    E.g., from ["https://x.com/news/article1", "https://x.com/news/article2"]
    extracts "https://x.com/news"

    Args:
        article_urls: List of article URLs

    Returns:
        Listing page URL, or None if cannot determine
    """
    if not article_urls:
        return None

    # Parse first URL to get base
    parsed = urlparse(article_urls[0])
    base = f"{parsed.scheme}://{parsed.netloc}"

    # Find common path prefix across all URLs
    paths = [urlparse(url).path for url in article_urls]

    if not paths:
        return None

    # Split paths into segments
    path_segments = [p.strip("/").split("/") for p in paths if p.strip("/")]

    if not path_segments:
        return None

    # Find common prefix segments
    common_segments = []
    min_len = min(len(s) for s in path_segments)

    for i in range(min_len):
        segment = path_segments[0][i]
        if all(s[i] == segment for s in path_segments):
            common_segments.append(segment)
        else:
            break

    if not common_segments:
        return None

    # The listing page is typically the first common segment (blog, news, etc.)
    # We take just the first segment to get the listing root
    listing_path = "/" + common_segments[0]

    return base + listing_path
