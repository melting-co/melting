"""
Signal Scrapers - Extract funding and hiring signals from various sources.

Usage:
    from local.signals import BuiltInSignalScraper, StartupsGallerySignalScraper

    # BuiltIn scraper
    scraper = BuiltInSignalScraper(region="nyc")
    signals = await scraper.scrape(days=7)

    # Startups Gallery scraper
    scraper = StartupsGallerySignalScraper()
    signals = await scraper.scrape(days=7)

    # Returns list of signal dicts ready for webhook upload
    for signal in signals:
        print(f"{signal['company_name']}: {signal['data']['amount'] if 'amount' in signal['data'] else 'N/A'}")
"""

from .builtin_scraper import BuiltInSignalScraper
from .startups_gallery_scraper import StartupsGallerySignalScraper
from .models import Signal, ArticleInfo, FundingArticleDetails, CompanySnapshot

__all__ = [
    "BuiltInSignalScraper",
    "StartupsGallerySignalScraper",
    "Signal",
    "ArticleInfo",
    "FundingArticleDetails",
    "CompanySnapshot",
]
