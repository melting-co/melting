"""
Source Scrapers - Individual scraper implementations for each signal source.

Each scraper extracts funding and/or hiring signals from a specific source.
"""

from .a16z_scraper import A16ZSignalScraper
from .builtin_scraper import BuiltInSignalScraper
from .models import ArticleInfo, CompanySnapshot, FundingArticleDetails, Signal
from .startups_gallery_scraper import StartupsGallerySignalScraper
from .techcrunch_scraper import TechCrunchSignalScraper
from .venturefizz_scraper import VentureFizzSignalScraper
from .welcome_to_the_jungle_scraper import WelcomeToTheJungleSignalScraper
from .wellfound_scraper import WellfoundSignalScraper
from .yc_scraper import YCombinatorSignalScraper

__all__ = [
    # Scrapers
    "A16ZSignalScraper",
    "BuiltInSignalScraper",
    "StartupsGallerySignalScraper",
    "TechCrunchSignalScraper",
    "VentureFizzSignalScraper",
    "WelcomeToTheJungleSignalScraper",
    "WellfoundSignalScraper",
    "YCombinatorSignalScraper",
    # Models
    "Signal",
    "ArticleInfo",
    "FundingArticleDetails",
    "CompanySnapshot",
]
