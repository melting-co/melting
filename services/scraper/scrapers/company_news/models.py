"""
Site Crawl Models

Pydantic models for news/blog discovery crawl requests and responses.

Note: This module was refactored from general site crawling to focused
news/blog discovery. The old CrawledPage/SiteCrawlResult models have been
replaced with NewsArticle/NewsCrawlResult.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel


class NewsArticle(BaseModel):
    """A discovered news/blog article."""

    url: str
    title: str
    content_preview: str  # First 500 chars of article content
    published_date: Optional[str] = None


class NewsCrawlResult(BaseModel):
    """Result from news/blog discovery crawl."""

    company_id: str
    status: Literal["completed", "failed"]
    blog_url: Optional[str] = None
    articles: List[NewsArticle] = []
    error: Optional[str] = None
