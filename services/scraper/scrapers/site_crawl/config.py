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
