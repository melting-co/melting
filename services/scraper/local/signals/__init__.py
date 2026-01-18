"""
Signal Scrapers - Extract funding and hiring signals from various sources.

Usage:
    # Run the full pipeline via CLI
    python -m local.signals.pipeline --process

    # Or use individual scrapers
    from local.signals import BuiltInSignalScraper, TechCrunchSignalScraper

    scraper = TechCrunchSignalScraper()
    signals = await scraper.scrape(days=7)

    # Upload signals
    from local.signals import SignalUploader

    uploader = SignalUploader()
    result = await uploader.upload(source="techcrunch", signals=signals)
"""

from .source_scrapers import (
    ArticleInfo,
    BuiltInSignalScraper,
    CompanySnapshot,
    FundingArticleDetails,
    Signal,
    StartupsGallerySignalScraper,
    TechCrunchSignalScraper,
    VentureFizzSignalScraper,
    YCombinatorSignalScraper,
)
from .upload import ProcessResult, SignalUploader, UploadError, UploadResult

__all__ = [
    # Scrapers
    "BuiltInSignalScraper",
    "StartupsGallerySignalScraper",
    "TechCrunchSignalScraper",
    "VentureFizzSignalScraper",
    "YCombinatorSignalScraper",
    # Models
    "Signal",
    "ArticleInfo",
    "FundingArticleDetails",
    "CompanySnapshot",
    # Upload
    "SignalUploader",
    "UploadResult",
    "ProcessResult",
    "UploadError",
]
