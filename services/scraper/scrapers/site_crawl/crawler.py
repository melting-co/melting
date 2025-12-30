"""
News/Blog Crawler

Discovers and crawls company news/blog pages to extract articles.

This is the main entry point for news discovery crawls. It:
1. Finds the blog/news page for a company domain
2. Extracts article links from the listing
3. Crawls each article for title and content preview
4. Returns structured NewsArticle results

Note: This module was refactored from general BFS site crawling to focused
news/blog discovery. The old crawl_site() function has been replaced with
crawl_news().
"""

from crawl4ai import AsyncWebCrawler, BrowserConfig

from core.logging import logger
from scrapers.site_crawl.blog_crawler import (
    extract_articles_from_listing,
    find_blog_page,
)
from scrapers.site_crawl.config import site_crawl_semaphore
from scrapers.site_crawl.models import NewsCrawlResult


def _build_browser_config() -> BrowserConfig:
    """Build browser configuration for crawl4ai."""
    return BrowserConfig(
        browser_type="chromium",
        headless=True,
        viewport_width=1280,
        viewport_height=720,
    )


async def crawl_news(
    domain: str,
    company_id: str,
    max_articles: int = 10,
) -> NewsCrawlResult:
    """
    Discover and crawl company news/blog articles.

    1. Find blog page via subdomain/path probing
    2. Extract article links from listing
    3. Crawl each article for title + content preview
    4. Return structured article list

    Args:
        domain: Company domain (e.g., "stripe.com")
        company_id: Company ID for tracking
        max_articles: Maximum articles to return (default 10)

    Returns:
        NewsCrawlResult with blog_url and articles
    """
    logger.info(f"Starting news crawl for company {company_id}: {domain}")

    # Acquire semaphore to limit concurrent crawls
    async with site_crawl_semaphore:
        try:
            browser_config = _build_browser_config()

            async with AsyncWebCrawler(config=browser_config) as crawler:
                # Step 1: Find blog page
                logger.info(f"Finding blog page for {domain}...")
                blog_url = await find_blog_page(crawler, domain)

                if not blog_url:
                    logger.warning(f"No blog page found for {domain}")
                    return NewsCrawlResult(
                        company_id=company_id,
                        status="failed",
                        error="no_blog_found",
                    )

                logger.info(f"Found blog at: {blog_url}")

                # Step 2: Extract and crawl articles
                logger.info(f"Extracting articles from {blog_url}...")
                articles = await extract_articles_from_listing(
                    crawler, blog_url, domain, max_articles
                )

                if not articles:
                    logger.warning(f"No articles found on blog: {blog_url}")
                    return NewsCrawlResult(
                        company_id=company_id,
                        status="failed",
                        blog_url=blog_url,
                        error="no_articles_found",
                    )

                logger.info(
                    f"Completed news crawl for company {company_id}: "
                    f"{len(articles)} articles from {blog_url}"
                )

                return NewsCrawlResult(
                    company_id=company_id,
                    status="completed",
                    blog_url=blog_url,
                    articles=articles,
                )

        except Exception as e:
            logger.error(f"News crawl failed for {domain}: {e}", exc_info=True)
            return NewsCrawlResult(
                company_id=company_id,
                status="failed",
                error=str(e),
            )
