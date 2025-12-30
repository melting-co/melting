"""
Blog/News Discovery Crawler

Discovers blog and news pages on company websites, extracts article links,
and crawls individual articles for content extraction.

This module handles:
1. Blog page discovery (subdomain and path probing)
2. Article link extraction from listing pages
3. Article content extraction

Note: Refactored from deep crawl support to focused news discovery.
"""

import re
from typing import List, Optional, Set, Tuple
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig

from core.logging import logger
from scrapers.site_crawl.config import CrawlConfig
from scrapers.site_crawl.models import NewsArticle


# =============================================================================
# Blog Discovery Configuration
# =============================================================================

# Paths to probe for blog/news pages on main domain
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

# Subdomains to check for blogs (many companies use blog.company.com)
BLOG_SUBDOMAINS = ["blog", "news", "press", "newsroom"]

# Minimum slug length to distinguish articles from short utility pages (e.g., /rss, /feed)
MIN_ARTICLE_SLUG_LENGTH = 10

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

_BLOG_LISTING_PATTERNS = [re.compile(p, re.IGNORECASE) for p in BLOG_LISTING_PATTERNS]

# Maximum articles to extract per crawl
MAX_ARTICLES_PER_CRAWL = 10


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
    for subdomain in BLOG_SUBDOMAINS:
        url = f"https://{subdomain}.{domain}"
        try:
            result = await crawler.arun(url, config=config)
            if result.success and result.html:
                if _is_blog_listing_html(result.html) or _has_article_links(result.html):
                    logger.info(f"Found blog at subdomain: {url}")
                    return url
        except Exception as e:
            logger.info(f"Blog subdomain {url} failed: {e}")
            continue

    # Strategy 2: Check common paths on main domain
    logger.debug(f"Checking path-based blogs for {domain}...")
    for path in BLOG_PATHS:
        url = f"https://{domain}{path}"
        try:
            result = await crawler.arun(url, config=config)
            if result.success and result.html:
                # Check for redirect to blog subdomain
                subdomain_url = _find_blog_subdomain_link(result.html, domain)
                if subdomain_url:
                    logger.info(f"Found blog subdomain link: {subdomain_url}")
                    return subdomain_url
                if is_blog_listing_page(url) or _is_blog_listing_html(result.html):
                    logger.info(f"Found blog at path: {url}")
                    return url
        except Exception as e:
            logger.info(f"Blog path {url} failed: {e}")
            continue

    # Strategy 3: Try www subdomain paths
    for path in BLOG_PATHS[:3]:  # Only try top paths for www
        url = f"https://www.{domain}{path}"
        try:
            result = await crawler.arun(url, config=config)
            if result.success and result.html:
                if is_blog_listing_page(url) or _is_blog_listing_html(result.html):
                    logger.info(f"Found blog at www path: {url}")
                    return url
        except Exception as e:
            logger.info(f"Blog www path {url} failed: {e}")
            continue

    logger.info(f"No blog page found for {domain}")
    return None


def _is_blog_listing_html(html: str) -> bool:
    """Check if HTML looks like a blog listing page."""
    soup = BeautifulSoup(html, "html.parser")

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


def _has_article_links(html: str) -> bool:
    """Check if page has links that look like blog articles."""
    soup = BeautifulSoup(html, "html.parser")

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


def _find_blog_subdomain_link(html: str, domain: str) -> Optional[str]:
    """Check if page links to a blog subdomain (e.g., blog.company.com)."""
    soup = BeautifulSoup(html, "html.parser")

    for subdomain in BLOG_SUBDOMAINS:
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


def is_blog_listing_page(url: str) -> bool:
    """Check if URL is a blog/news listing page (not an individual article)."""
    path = urlparse(url).path

    for pattern in _BLOG_LISTING_PATTERNS:
        if pattern.match(path):
            return True

    return False


def is_likely_article_url(url: str, base_domain: str) -> bool:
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
        for sub in BLOG_SUBDOMAINS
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
        if len(slug) < MIN_ARTICLE_SLUG_LENGTH and "-" not in slug:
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
            if is_likely_article_url(full_url, base_domain):
                article_urls.add(full_url)

    # Strategy 2: Find links with article-like classes
    article_class_patterns = ["post", "article", "entry", "card", "item"]
    for pattern in article_class_patterns:
        for elem in soup.find_all(class_=re.compile(pattern, re.I)):
            for link in elem.find_all("a", href=True):
                href = link["href"]
                full_url = urljoin(page_url, href)
                if is_likely_article_url(full_url, base_domain):
                    article_urls.add(full_url)

    # Strategy 3: Find "Read more" type links
    read_more_patterns = ["read more", "read article", "continue reading", "learn more"]
    for link in soup.find_all("a", href=True):
        link_text = link.get_text(strip=True).lower()
        if any(pattern in link_text for pattern in read_more_patterns):
            href = link["href"]
            full_url = urljoin(page_url, href)
            if is_likely_article_url(full_url, base_domain):
                article_urls.add(full_url)

    # Strategy 4: Find any link that matches article URL pattern
    for link in soup.find_all("a", href=True):
        href = link["href"]
        full_url = urljoin(page_url, href)
        if is_likely_article_url(full_url, base_domain):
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
# Article Crawling
# =============================================================================


async def extract_articles_from_listing(
    crawler: AsyncWebCrawler,
    listing_url: str,
    domain: str,
    max_articles: int = MAX_ARTICLES_PER_CRAWL,
) -> List[NewsArticle]:
    """
    Extract articles from a blog listing page.

    Fetches the listing page, extracts article links, then crawls each article
    to get title and content preview.

    Args:
        crawler: AsyncWebCrawler instance
        listing_url: URL of the blog listing page
        domain: Company domain for URL filtering
        max_articles: Maximum number of articles to extract

    Returns:
        List of NewsArticle objects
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

    # Extract article links
    article_urls = extract_article_links(result.html, listing_url, domain)

    if not article_urls:
        logger.info(f"No article links found on listing page: {listing_url}")
        return []

    logger.info(f"Found {len(article_urls)} article links, fetching top {max_articles}...")

    articles: List[NewsArticle] = []

    # Crawl each article
    for url in article_urls[:max_articles]:
        try:
            article_config = CrawlerRunConfig(
                page_timeout=CrawlConfig.PAGE_TIMEOUT_MS,
                delay_before_return_html=CrawlConfig.REQUEST_DELAY_SECONDS,
            )

            article_result = await crawler.arun(url, config=article_config)

            if article_result.success and article_result.html:
                title, content = extract_article_content(article_result.html)

                # Use crawl4ai markdown if extraction failed
                if len(content) < 100 and article_result.markdown:
                    content = str(article_result.markdown)

                if title or content:
                    articles.append(NewsArticle(
                        url=url,
                        title=title or "Untitled",
                        content_preview=content[:500] if content else "",
                        published_date=None,  # TODO: Extract date from HTML
                    ))
                    logger.debug(f"Extracted article: {title[:50] if title else url[:50]}...")
            else:
                logger.warning(f"Failed to fetch article: {url}")

        except Exception as e:
            logger.error(f"Error extracting article {url}: {e}")

    logger.info(f"Successfully extracted {len(articles)} articles from {listing_url}")
    return articles
