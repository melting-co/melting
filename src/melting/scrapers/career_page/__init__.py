"""Career page scraper for extracting job listings from company websites."""

from melting.scrapers.career_page.models import CareerScrapeResult, ExtractedJob
from melting.scrapers.career_page.scraper import CareerPageScraper, career_page_scraper

__all__ = [
    "CareerPageScraper",
    "career_page_scraper",
    "CareerScrapeResult",
    "ExtractedJob",
]
