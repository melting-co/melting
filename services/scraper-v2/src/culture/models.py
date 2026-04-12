from typing import List

from pydantic import BaseModel


class ScrapedPage(BaseModel):
    source: str       # "careers_page", "about_page", "culture_page"
    url: str
    content: str


class CultureScrapeResult(BaseModel):
    pages: List[ScrapedPage]
    pages_scraped: int
