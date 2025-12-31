"""
Site Crawl Configuration

Default parameters for crawl4ai BFSDeepCrawlStrategy.
Optimized for company intelligence gathering (~30-50 high-signal pages).
"""

import asyncio


# Concurrency control for site crawls
# e2-standard-4 has 16GB RAM - reserve headroom for career scrapes
MAX_CONCURRENT_SITE_CRAWLS = 2
site_crawl_semaphore = asyncio.Semaphore(MAX_CONCURRENT_SITE_CRAWLS)


# Crawl parameters
class CrawlConfig:
    """Configuration for site crawling."""

    # Timing
    PAGE_TIMEOUT_MS = 30000  # 30s per page
    REQUEST_DELAY_SECONDS = 1.5  # Delay between requests
    RSS_FETCH_TIMEOUT_SECONDS = 15.0  # Timeout for RSS feed HTTP requests

    # Recency filtering
    MAX_ARTICLE_AGE_DAYS = 90  # Articles older than this are filtered out
    MAX_PAGES_TO_CRAWL = 3  # Maximum pagination depth
    PREFER_RSS_FEED = True  # Use RSS feed if available (more reliable dates)

    # Article extraction
    MAX_ARTICLES_PER_CRAWL = 10  # Maximum articles to extract per crawl
    MAX_CONSECUTIVE_FAILURES = 3  # Abort after this many consecutive failures
    MIN_ARTICLE_SLUG_LENGTH = 10  # Minimum slug length to distinguish articles
    CONTENT_PREVIEW_LENGTH = 500  # Characters to include in article content preview

    # Blog discovery paths and subdomains
    BLOG_PATHS = [
        "/blog",
        "/blogs",
        "/news",
        "/newsroom",
        "/press",
        "/announcements",
        "/updates",
        "/insights",
        "/articles",
        "/research",
        "/company/news",
        "/resources/blog",
    ]

    BLOG_SUBDOMAINS = ["blog", "news", "press", "newsroom"]

    # URL patterns that indicate a blog listing page
    BLOG_LISTING_PATTERNS = [
        r"^/blog/?$",
        r"^/blogs/?$",
        r"^/news/?$",
        r"^/newsroom/?$",
        r"^/press/?$",
        r"^/press-releases?/?$",
        r"^/announcements?/?$",
        r"^/updates?/?$",
        r"^/insights?/?$",
        r"^/articles?/?$",
        r"^/posts?/?$",
        r"^/research/?$",
    ]
