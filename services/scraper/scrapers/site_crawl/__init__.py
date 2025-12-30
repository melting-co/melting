# Site crawl package - news/blog discovery
from scrapers.site_crawl.crawler import crawl_news
from scrapers.site_crawl.models import NewsArticle, NewsCrawlResult

__all__ = [
    "crawl_news",
    "NewsArticle",
    "NewsCrawlResult",
]
