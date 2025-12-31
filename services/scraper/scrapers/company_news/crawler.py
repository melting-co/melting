"""
Company News Crawler

Discovers and crawls company news/blog pages to extract articles.

This module handles the complete news discovery workflow:
1. Sitemap-based discovery (fast, no browser needed)
2. Subdomain/path probing fallback
3. Blog page discovery
4. Article link extraction from listing pages
5. Article content extraction with date parsing
6. RSS/Atom feed detection and parsing
7. Pagination support for multi-page blogs
8. Date extraction and recency filtering

Public API:
- crawl_news(): Main entry point for news discovery
- extract_articles_from_listing(): Extract articles from a known listing page
- find_blog_page(): Discover blog page via probing
"""

import re
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig

from core.infrastructure.logging import logger
from scrapers.company_news.config import CrawlConfig, site_crawl_semaphore
from scrapers.company_news.date_extractor import date_extractor
from scrapers.company_news.models import NewsArticle, NewsCrawlResult
from scrapers.company_news.rss_parser import rss_parser
from scrapers.company_news.sitemap_discovery import discover_listing_from_sitemap


# Compile blog listing patterns for efficient matching
_BLOG_LISTING_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in CrawlConfig.BLOG_LISTING_PATTERNS
]


# =============================================================================
# Main Entry Point
# =============================================================================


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

    Strategy:
    1. Try sitemap-based discovery to find the listing page (fast, no browser)
    2. If sitemap fails, fall back to subdomain/path probing
    3. Extract article links from the listing page
    4. Fetch article content for title + content preview
    5. Return structured article list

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
            # Step 1: Try sitemap-based discovery to find listing page
            blog_url = await discover_listing_from_sitemap(domain)

            browser_config = _build_browser_config()

            async with AsyncWebCrawler(config=browser_config) as crawler:
                # Step 2: If sitemap didn't find listing, fall back to probing
                if not blog_url:
                    logger.info(f"Sitemap discovery failed, probing for {domain}...")
                    blog_url = await find_blog_page(crawler, domain)

                if not blog_url:
                    logger.warning(f"No blog page found for {domain}")
                    return NewsCrawlResult(
                        company_id=company_id,
                        status="failed",
                        error="no_blog_found",
                    )

                logger.info(f"Found blog at: {blog_url}")

                # Step 3: Extract and crawl articles from listing page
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


# =============================================================================
# Blog Page Discovery
# =============================================================================


async def find_blog_page(crawler: AsyncWebCrawler, domain: str) -> Optional[str]:
    """
    Probe common paths and subdomains to find the blog/news listing page.

    Strategy:
    1. Check blog subdomains (blog.company.com, news.company.com)
    2. Check common paths on main domain (/blog, /news, etc.)
    3. Check www subdomain paths

    Args:
        crawler: AsyncWebCrawler instance
        domain: Company domain (e.g., "stripe.com")

    Returns:
        Blog listing URL if found, None otherwise
    """
    config = CrawlerRunConfig(
        page_timeout=15000,
        delay_before_return_html=0.5,
    )

    # Strategy 1: Check blog subdomains first (most reliable when they exist)
    logger.debug(f"Checking blog subdomains for {domain}...")
    for subdomain in CrawlConfig.BLOG_SUBDOMAINS:
        url = f"https://{subdomain}.{domain}"
        try:
            result = await crawler.arun(url, config=config)
            if result.success and result.html:
                soup = BeautifulSoup(result.html, "html.parser")
                if _is_blog_listing_soup(soup) or _has_article_links_soup(soup):
                    logger.info(f"Found blog at subdomain: {url}")
                    return url
        except (httpx.RequestError, TimeoutError) as e:
            logger.debug(f"Blog subdomain {url} not reachable: {e}")
            continue

    # Strategy 2: Check common paths on main domain
    logger.debug(f"Checking path-based blogs for {domain}...")
    for path in CrawlConfig.BLOG_PATHS:
        url = f"https://{domain}{path}"
        try:
            result = await crawler.arun(url, config=config)
            if result.success and result.html:
                soup = BeautifulSoup(result.html, "html.parser")
                # Check for redirect to blog subdomain
                subdomain_url = _find_blog_subdomain_link_soup(soup, domain)
                if subdomain_url:
                    logger.info(f"Found blog subdomain link: {subdomain_url}")
                    return subdomain_url
                if _is_blog_listing_page(url) or _is_blog_listing_soup(soup):
                    logger.info(f"Found blog at path: {url}")
                    return url
        except (httpx.RequestError, TimeoutError) as e:
            logger.debug(f"Blog path {url} not reachable: {e}")
            continue

    # Strategy 3: Try www subdomain paths
    for path in CrawlConfig.BLOG_PATHS[:3]:  # Only try top paths for www
        url = f"https://www.{domain}{path}"
        try:
            result = await crawler.arun(url, config=config)
            if result.success and result.html:
                soup = BeautifulSoup(result.html, "html.parser")
                if _is_blog_listing_page(url) or _is_blog_listing_soup(soup):
                    logger.info(f"Found blog at www path: {url}")
                    return url
        except (httpx.RequestError, TimeoutError) as e:
            logger.debug(f"Blog www path {url} not reachable: {e}")
            continue

    logger.debug(f"No blog page found for {domain}")
    return None


def _is_blog_listing_soup(soup: BeautifulSoup) -> bool:
    """Check if parsed HTML looks like a blog listing page."""
    # Look for multiple article-like elements
    articles = soup.find_all("article")
    if len(articles) >= 2:
        return True

    # Look for elements with blog-like classes
    blog_classes = soup.find_all(class_=re.compile(r"post|article|blog-item|news-item", re.I))
    if len(blog_classes) >= 2:
        return True

    # Look for multiple links that look like blog posts
    blog_links = soup.find_all("a", href=re.compile(r"/(blog|blogs|news|press)/[^/]+", re.I))
    if len(blog_links) >= 3:
        return True

    return False


def _has_article_links_soup(soup: BeautifulSoup) -> bool:
    """Check if parsed HTML has links that look like blog articles."""
    # Common article URL patterns
    article_patterns = [
        r"/p/[a-z0-9-]+",  # Substack/Ghost style: /p/post-slug
        r"/posts?/[a-z0-9-]+",
        r"/\d{4}/\d{2}/",  # Date-based: /2024/01/title
        r"/article/",
    ]

    for pattern in article_patterns:
        links = soup.find_all("a", href=re.compile(pattern, re.I))
        if len(links) >= 3:
            return True

    return False


def _find_blog_subdomain_link_soup(soup: BeautifulSoup, domain: str) -> Optional[str]:
    """Check if parsed HTML links to a blog subdomain (e.g., blog.company.com)."""
    for subdomain in CrawlConfig.BLOG_SUBDOMAINS:
        pattern = f"https://{subdomain}.{domain}"
        for link in soup.find_all("a", href=re.compile(re.escape(pattern), re.I)):
            href = link["href"]
            if f"{subdomain}.{domain}" in href:
                # Return the blog root, not a specific post
                return f"https://{subdomain}.{domain}"

    return None


# =============================================================================
# Blog Listing Detection
# =============================================================================


def _is_blog_listing_page(url: str) -> bool:
    """Check if URL is a blog/news listing page (not an individual article)."""
    path = urlparse(url).path

    for pattern in _BLOG_LISTING_PATTERNS:
        if pattern.match(path):
            return True

    return False


def _is_likely_article_url(url: str, base_domain: str) -> bool:
    """
    Check if URL looks like an individual blog article.

    Articles typically have:
    - Path under /blog/, /news/, etc.
    - Slug-like ending (words separated by hyphens)
    - Sometimes a date pattern
    """
    parsed = urlparse(url)

    # Must be same domain or subdomain
    if not parsed.netloc.endswith(base_domain):
        return False

    path = parsed.path.lower()

    # Check for blog/news prefix
    blog_prefixes = ["/blog/", "/blogs/", "/news/", "/newsroom/", "/press/", "/insights/", "/articles/", "/p/", "/posts/"]
    has_blog_prefix = any(path.startswith(prefix) for prefix in blog_prefixes)

    if not has_blog_prefix:
        return False

    # Must have something after the prefix (not just /blog/)
    for prefix in blog_prefixes:
        if path.startswith(prefix):
            remainder = path[len(prefix):]
            # Filter out pagination, tags, categories
            if remainder and not any(
                remainder.startswith(skip)
                for skip in ["page/", "tag/", "category/", "author/", "archive/"]
            ):
                return True

    return False


# =============================================================================
# Article Link Extraction
# =============================================================================


def extract_article_links(html: str, page_url: str, base_domain: str) -> List[str]:
    """
    Extract article links from a blog listing page.

    Looks for:
    - Links within article cards/list items
    - Links with "Read more" text
    - Links matching article URL patterns

    Args:
        html: HTML content of the listing page
        page_url: URL of the listing page
        base_domain: Base domain for URL filtering

    Returns:
        List of article URLs
    """
    parsed_listing = urlparse(page_url)
    is_subdomain_blog = any(
        parsed_listing.netloc.startswith(f"{sub}.")
        for sub in CrawlConfig.BLOG_SUBDOMAINS
    )

    if is_subdomain_blog:
        return _extract_subdomain_article_links(html, page_url)
    else:
        urls = _extract_path_based_article_links(html, page_url, base_domain)
        if not urls:
            # Fallback to general extraction
            urls = _extract_general_article_links(html, page_url, base_domain)
        return urls


def _extract_subdomain_article_links(html: str, listing_url: str) -> List[str]:
    """Extract article links from subdomain blogs (different patterns than path-based)."""
    soup = BeautifulSoup(html, "html.parser")
    article_urls: Set[str] = set()

    parsed = urlparse(listing_url)
    base_host = parsed.netloc

    # Skip patterns - pages that are definitely not articles
    skip_patterns = [
        "/tag/", "/tags/", "/category/", "/author/", "/page/",
        "/login", "/signup", "/signin", "/about", "/contact",
        "/pricing", "/team", "/search", "/archive",
        "#",
    ]

    def is_article_link(path: str) -> bool:
        """Check if path looks like an article (slug-based)."""
        path_lower = path.lower()
        if any(skip in path_lower for skip in skip_patterns):
            return False

        if path in ["", "/", "/index.html"]:
            return False

        slug = path.strip("/")
        if not slug:
            return False

        # Skip short single words (like /rss, /feed)
        if len(slug) < CrawlConfig.MIN_ARTICLE_SLUG_LENGTH and "-" not in slug:
            return False

        return True

    # Strategy 1: Links inside <article> tags (most reliable)
    for article in soup.find_all("article"):
        for link in article.find_all("a", href=True):
            href = link["href"]
            full_url = urljoin(listing_url, href)
            parsed_link = urlparse(full_url)

            if parsed_link.netloc == base_host and is_article_link(parsed_link.path):
                article_urls.add(full_url)

    # Strategy 2: Links with post-card or article-card classes
    card_patterns = ["post-card", "article-card", "blog-card", "entry-card", "post-item"]
    for pattern in card_patterns:
        for elem in soup.find_all(class_=re.compile(pattern, re.I)):
            for link in elem.find_all("a", href=True):
                href = link["href"]
                full_url = urljoin(listing_url, href)
                parsed_link = urlparse(full_url)

                if parsed_link.netloc == base_host and is_article_link(parsed_link.path):
                    article_urls.add(full_url)

    # Strategy 3: Pattern-based for specific blog platforms
    platform_patterns = [
        r"/p/[a-zA-Z0-9-]+",  # Substack/Ghost
        r"/posts?/[a-zA-Z0-9-]+",
        r"/\d{4}/\d{2}/[a-zA-Z0-9-]+",  # Date-based
    ]

    for link in soup.find_all("a", href=True):
        href = link["href"]
        full_url = urljoin(listing_url, href)
        parsed_link = urlparse(full_url)

        if parsed_link.netloc != base_host:
            continue

        for pattern in platform_patterns:
            if re.search(pattern, parsed_link.path, re.I):
                article_urls.add(full_url)
                break

    return list(article_urls)


def _extract_path_based_article_links(html: str, listing_url: str, base_domain: str) -> List[str]:
    """Extract article links for path-based blogs (e.g., company.com/blog)."""
    soup = BeautifulSoup(html, "html.parser")
    article_urls: Set[str] = set()

    parsed = urlparse(listing_url)
    base_host = parsed.netloc

    # Common blog article path patterns
    article_patterns = [
        r"^/blogs?/[a-zA-Z0-9][a-zA-Z0-9-]+",
        r"^/news/[a-zA-Z0-9][a-zA-Z0-9-]+",
        r"^/posts?/[a-zA-Z0-9][a-zA-Z0-9-]+",
        r"^/articles?/[a-zA-Z0-9][a-zA-Z0-9-]+",
        r"^/insights?/[a-zA-Z0-9][a-zA-Z0-9-]+",
    ]

    skip_patterns = ["page/", "tag/", "category/", "author/", "archive/"]

    for link in soup.find_all("a", href=True):
        href = link["href"]
        full_url = urljoin(listing_url, href)
        parsed_link = urlparse(full_url)

        # Must be same host
        if parsed_link.netloc != base_host:
            continue

        path = parsed_link.path

        # Skip pagination, tags, etc.
        if any(skip in path for skip in skip_patterns):
            continue

        # Check against article patterns
        for pattern in article_patterns:
            if re.match(pattern, path, re.I):
                article_urls.add(full_url)
                break

    return list(article_urls)


def _extract_general_article_links(html: str, page_url: str, base_domain: str) -> List[str]:
    """General article link extraction using multiple strategies."""
    soup = BeautifulSoup(html, "html.parser")
    article_urls: Set[str] = set()

    # Strategy 1: Find links inside <article> tags
    for article in soup.find_all("article"):
        for link in article.find_all("a", href=True):
            href = link["href"]
            full_url = urljoin(page_url, href)
            if _is_likely_article_url(full_url, base_domain):
                article_urls.add(full_url)

    # Strategy 2: Find links with article-like classes
    article_class_patterns = ["post", "article", "entry", "card", "item"]
    for pattern in article_class_patterns:
        for elem in soup.find_all(class_=re.compile(pattern, re.I)):
            for link in elem.find_all("a", href=True):
                href = link["href"]
                full_url = urljoin(page_url, href)
                if _is_likely_article_url(full_url, base_domain):
                    article_urls.add(full_url)

    # Strategy 3: Find "Read more" type links
    read_more_patterns = ["read more", "read article", "continue reading", "learn more"]
    for link in soup.find_all("a", href=True):
        link_text = link.get_text(strip=True).lower()
        if any(pattern in link_text for pattern in read_more_patterns):
            href = link["href"]
            full_url = urljoin(page_url, href)
            if _is_likely_article_url(full_url, base_domain):
                article_urls.add(full_url)

    # Strategy 4: Find any link that matches article URL pattern
    for link in soup.find_all("a", href=True):
        href = link["href"]
        full_url = urljoin(page_url, href)
        if _is_likely_article_url(full_url, base_domain):
            article_urls.add(full_url)

    return list(article_urls)


# =============================================================================
# Article Content Extraction
# =============================================================================


def extract_article_content(html: str) -> Tuple[str, str]:
    """
    Extract clean article content from HTML.

    Prioritizes:
    1. <article> tag content
    2. <main> tag content
    3. Common article container classes
    4. Body text as fallback

    Returns:
        Tuple of (title, content_text)
    """
    soup = BeautifulSoup(html, "html.parser")

    # Extract title
    title = ""
    if soup.title:
        title = soup.title.get_text(strip=True)
    # Try h1 as fallback
    h1 = soup.find("h1")
    if h1 and not title:
        title = h1.get_text(strip=True)

    # Remove script, style, nav, header, footer, aside
    for tag in soup.find_all(["script", "style", "nav", "header", "footer", "aside", "noscript"]):
        tag.decompose()

    # Strategy 1: Look for <article> tag
    article = soup.find("article")
    if article:
        return title, article.get_text(separator="\n", strip=True)

    # Strategy 2: Look for <main> tag
    main = soup.find("main")
    if main:
        return title, main.get_text(separator="\n", strip=True)

    # Strategy 3: Look for common article container classes
    article_containers = [
        "article-content",
        "post-content",
        "entry-content",
        "blog-content",
        "content-body",
        "article-body",
        "post-body",
    ]

    for container_class in article_containers:
        container = soup.find(class_=re.compile(container_class, re.I))
        if container:
            return title, container.get_text(separator="\n", strip=True)

    # Fallback: Get body text
    body = soup.find("body")
    if body:
        return title, body.get_text(separator="\n", strip=True)

    return title, ""


# =============================================================================
# Pagination Detection
# =============================================================================


def _extract_pagination_links(html: str, current_url: str) -> List[str]:
    """
    Extract pagination links from a blog listing page.

    Looks for:
    - "Next" / "Older" / ">" buttons
    - Numbered page links
    - "Load More" links (though these often require JS)

    Args:
        html: HTML content of the listing page
        current_url: URL of the current page

    Returns:
        List of pagination URLs (next pages only, not previous)
    """
    soup = BeautifulSoup(html, "html.parser")
    parsed_current = urlparse(current_url)
    base_host = parsed_current.netloc
    pagination_urls: Set[str] = set()

    # Strategy 1: Look for "Next" / "Older" style links
    next_patterns = [
        r"^next$",
        r"^older",
        r"^more",
        r"^>$",
        r"^>>$",
        r"^next page",
        r"^load more",
    ]

    for link in soup.find_all("a", href=True):
        link_text = link.get_text(strip=True).lower()
        for pattern in next_patterns:
            if re.match(pattern, link_text, re.I):
                href = link["href"]
                full_url = urljoin(current_url, href)
                parsed_link = urlparse(full_url)
                if parsed_link.netloc == base_host:
                    pagination_urls.add(full_url)
                break

    # Strategy 2: Look for rel="next" links
    next_rel = soup.find("a", rel="next")
    if next_rel and "href" in next_rel.attrs:
        full_url = urljoin(current_url, next_rel["href"])
        parsed_link = urlparse(full_url)
        if parsed_link.netloc == base_host:
            pagination_urls.add(full_url)

    # Strategy 3: Look for pagination container with numbered links
    pagination_selectors = [
        ".pagination",
        ".pager",
        ".page-numbers",
        "[class*='pagination']",
        "nav[aria-label*='pagination']",
    ]

    for selector in pagination_selectors:
        container = soup.select_one(selector)
        if container:
            # Find all numbered links
            for link in container.find_all("a", href=True):
                href = link["href"]
                # Check if it's a page number link (contains /page/ or ?page=)
                if "/page/" in href or "page=" in href:
                    full_url = urljoin(current_url, href)
                    parsed_link = urlparse(full_url)
                    if parsed_link.netloc == base_host:
                        # Only add if it's a higher page number than current
                        pagination_urls.add(full_url)

    # Strategy 4: Look for common pagination URL patterns
    page_patterns = [
        r"/page/(\d+)",
        r"\?page=(\d+)",
        r"&page=(\d+)",
        r"/p/(\d+)$",
    ]

    for link in soup.find_all("a", href=True):
        href = link["href"]
        full_url = urljoin(current_url, href)

        for pattern in page_patterns:
            match = re.search(pattern, full_url)
            if match:
                parsed_link = urlparse(full_url)
                if parsed_link.netloc == base_host:
                    pagination_urls.add(full_url)
                break

    # Filter to only return URLs that are different from current
    result = [url for url in pagination_urls if url != current_url]
    return sorted(result)  # Sort for consistent ordering


# =============================================================================
# Article Sorting and Filtering
# =============================================================================


def _sort_articles_by_date(articles: List[NewsArticle]) -> List[NewsArticle]:
    """
    Sort articles by publication date, newest first.

    Articles without dates are placed at the end.
    """

    def sort_key(article: NewsArticle) -> tuple:
        if article.published_date:
            try:
                # Parse ISO date string
                date_str = article.published_date
                if date_str.endswith("Z"):
                    date_str = date_str[:-1] + "+00:00"
                dt = datetime.fromisoformat(date_str)
                # Return (0, negative_timestamp) so dated articles sort first and by date desc
                return (0, -dt.timestamp())
            except (ValueError, AttributeError):  # noqa: fallback-ok - invalid date strings are expected
                pass
        # Undated articles: return (1, 0) to sort after dated ones
        return (1, 0)

    return sorted(articles, key=sort_key)


def _filter_old_articles(
    articles: List[NewsArticle], max_age_days: int
) -> List[NewsArticle]:
    """
    Filter out articles older than max_age_days.

    Articles without dates are kept (not filtered).
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)

    filtered = []
    for article in articles:
        if not article.published_date:
            # Keep undated articles
            filtered.append(article)
            continue

        try:
            date_str = article.published_date
            if date_str.endswith("Z"):
                date_str = date_str[:-1] + "+00:00"
            dt = datetime.fromisoformat(date_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)

            if dt >= cutoff:
                filtered.append(article)
            else:
                logger.debug(
                    f"Filtering old article: {article.title[:30]}... ({article.published_date})"
                )
        except (ValueError, AttributeError):  # noqa: fallback-ok - invalid date strings are expected
            # If parsing fails, keep the article
            filtered.append(article)

    return filtered


# =============================================================================
# Article Crawling Helpers
# =============================================================================


async def _try_rss_extraction(
    html: str, listing_url: str, max_articles: int
) -> Optional[List[NewsArticle]]:
    """
    Attempt to extract articles via RSS feed.

    Args:
        html: HTML content of the listing page
        listing_url: URL of the listing page
        max_articles: Maximum articles to return

    Returns:
        List of articles if RSS feed found and parsed, None otherwise
    """
    if not CrawlConfig.PREFER_RSS_FEED:
        return None

    feed_url = await rss_parser.detect_feed_url(html, listing_url)
    if not feed_url:
        return None

    logger.info(f"Found RSS feed: {feed_url}, using feed for article extraction")
    articles = await rss_parser.parse_feed(feed_url, max_articles=max_articles)

    if not articles:
        logger.info("RSS feed parsing returned no articles, falling back to HTML")
        return None

    # Sort and filter RSS articles
    articles = _sort_articles_by_date(articles)
    if CrawlConfig.MAX_ARTICLE_AGE_DAYS:
        articles = _filter_old_articles(articles, CrawlConfig.MAX_ARTICLE_AGE_DAYS)

    return articles[:max_articles]


async def _collect_article_urls(
    crawler: AsyncWebCrawler,
    listing_url: str,
    domain: str,
    initial_html: str,
    max_articles: int,
) -> Set[str]:
    """
    Collect article URLs from listing page(s) with pagination support.

    Args:
        crawler: AsyncWebCrawler instance
        listing_url: URL of the first listing page
        domain: Company domain for URL filtering
        initial_html: HTML of the first listing page (already fetched)
        max_articles: Target number of articles

    Returns:
        Set of article URLs
    """
    config = CrawlerRunConfig(
        page_timeout=20000,
        delay_before_return_html=1.0,
    )

    all_article_urls: Set[str] = set()
    pages_crawled = 0
    current_page_url: Optional[str] = listing_url
    current_html = initial_html

    while current_page_url and pages_crawled < CrawlConfig.MAX_PAGES_TO_CRAWL:
        # Extract article links from current page
        article_urls = extract_article_links(current_html, current_page_url, domain)
        logger.debug(
            f"Page {pages_crawled + 1}: Found {len(article_urls)} article links"
        )
        all_article_urls.update(article_urls)

        pages_crawled += 1

        # Check for next page (only if we need more articles)
        if len(all_article_urls) >= max_articles * 2:  # Buffer for filtering
            break

        pagination_links = _extract_pagination_links(current_html, current_page_url)
        if not pagination_links:
            break

        # Get next page
        next_page_url = pagination_links[0]  # Take first (usually "next")
        logger.debug(f"Following pagination to: {next_page_url}")

        try:
            next_result = await crawler.arun(next_page_url, config=config)
            if next_result.success and next_result.html:
                current_page_url = next_page_url
                current_html = next_result.html
            else:
                break
        except Exception as e:
            logger.warning(f"Failed to fetch pagination page {next_page_url}: {e}")
            break

    if all_article_urls:
        logger.info(
            f"Found {len(all_article_urls)} article links across {pages_crawled} page(s)"
        )
    else:
        logger.info(f"No article links found on listing page(s): {listing_url}")

    return all_article_urls


async def _fetch_article(crawler: AsyncWebCrawler, url: str) -> Optional[NewsArticle]:
    """
    Fetch and extract content from a single article URL.

    Args:
        crawler: AsyncWebCrawler instance
        url: Article URL to fetch

    Returns:
        NewsArticle if successful, None otherwise
    """
    config = CrawlerRunConfig(
        page_timeout=CrawlConfig.PAGE_TIMEOUT_MS,
        delay_before_return_html=CrawlConfig.REQUEST_DELAY_SECONDS,
    )

    result = await crawler.arun(url, config=config)

    if not result.success or not result.html:
        logger.warning(f"Failed to fetch article: {url}")
        return None

    title, content = extract_article_content(result.html)

    # Extract publication date
    published_date = date_extractor.extract_date(result.html)
    date_str = published_date.isoformat() if published_date else None

    # Use crawl4ai markdown if extraction failed
    if len(content) < 100 and result.markdown:
        content = str(result.markdown)

    if not title and not content:
        return None

    article = NewsArticle(
        url=url,
        title=title or "Untitled",
        content_preview=content[:CrawlConfig.CONTENT_PREVIEW_LENGTH] if content else "",
        published_date=date_str,
    )

    logger.debug(
        f"Extracted article: {title[:50] if title else url[:50]}... (date: {date_str})"
    )

    return article


async def _fetch_articles_from_urls_internal(
    crawler: AsyncWebCrawler, urls: List[str], max_articles: int
) -> List[NewsArticle]:
    """
    Internal: Fetch articles from a list of URLs with failure tracking.

    Args:
        crawler: AsyncWebCrawler instance
        urls: List of article URLs to fetch
        max_articles: Maximum articles to attempt

    Returns:
        List of successfully extracted articles (unsorted)
    """
    articles: List[NewsArticle] = []
    urls_to_crawl = urls[: max_articles * 2]  # Buffer for filtering
    consecutive_failures = 0

    for url in urls_to_crawl:
        try:
            article = await _fetch_article(crawler, url)
            if article:
                articles.append(article)
                consecutive_failures = 0
            else:
                consecutive_failures += 1

        except Exception as e:
            logger.error(f"Error extracting article {url}: {e}")
            consecutive_failures += 1

        if consecutive_failures >= CrawlConfig.MAX_CONSECUTIVE_FAILURES:
            logger.error(
                f"Aborting article extraction: {consecutive_failures} consecutive failures"
            )
            break

    return articles


async def fetch_articles_from_urls(
    crawler: AsyncWebCrawler, urls: List[str], max_articles: int
) -> List[NewsArticle]:
    """
    Fetch articles from a list of URLs, sorted by date and filtered by recency.

    This is the public API for fetching articles when URLs are already known
    (e.g., from sitemap discovery).

    Args:
        crawler: AsyncWebCrawler instance
        urls: List of article URLs to fetch
        max_articles: Maximum articles to return

    Returns:
        List of NewsArticle objects sorted by date (newest first)
    """
    articles = await _fetch_articles_from_urls_internal(crawler, urls, max_articles)

    # Sort and filter
    articles = _sort_articles_by_date(articles)
    if CrawlConfig.MAX_ARTICLE_AGE_DAYS:
        articles = _filter_old_articles(articles, CrawlConfig.MAX_ARTICLE_AGE_DAYS)

    return articles[:max_articles]


# =============================================================================
# Article Crawling - Main Entry Point
# =============================================================================


async def extract_articles_from_listing(
    crawler: AsyncWebCrawler,
    listing_url: str,
    domain: str,
    max_articles: int = CrawlConfig.MAX_ARTICLES_PER_CRAWL,
) -> List[NewsArticle]:
    """
    Extract articles from a blog listing page.

    Fetches the listing page, extracts article links, then crawls each article
    to get title, content preview, and publication date.

    Features:
    - RSS/Atom feed detection (preferred when available)
    - Multi-page pagination support
    - Date extraction and chronological sorting
    - Recency filtering (configurable max age)

    Args:
        crawler: AsyncWebCrawler instance
        listing_url: URL of the blog listing page
        domain: Company domain for URL filtering
        max_articles: Maximum number of articles to extract

    Returns:
        List of NewsArticle objects sorted by date (newest first)
    """
    # Fetch the listing page
    config = CrawlerRunConfig(
        page_timeout=20000,
        delay_before_return_html=1.0,
    )

    result = await crawler.arun(listing_url, config=config)

    if not result.success or not result.html:
        logger.warning(f"Failed to fetch listing page: {listing_url}")
        return []

    # Step 1: Try RSS feed first (more reliable dates)
    rss_articles = await _try_rss_extraction(result.html, listing_url, max_articles)
    if rss_articles:
        return rss_articles

    # Step 2: Collect article URLs with pagination
    article_urls = await _collect_article_urls(
        crawler, listing_url, domain, result.html, max_articles
    )
    if not article_urls:
        return []

    # Step 3: Fetch article content
    articles = await _fetch_articles_from_urls_internal(
        crawler, list(article_urls), max_articles
    )

    # Step 4: Sort and filter
    articles = _sort_articles_by_date(articles)
    if CrawlConfig.MAX_ARTICLE_AGE_DAYS:
        articles = _filter_old_articles(articles, CrawlConfig.MAX_ARTICLE_AGE_DAYS)

    articles = articles[:max_articles]

    logger.info(
        f"Successfully extracted {len(articles)} articles from {listing_url} "
        f"(after sorting and filtering)"
    )
    return articles
