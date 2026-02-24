"""
Source Scrapers - Individual scraper implementations for each signal source.

Each scraper extracts funding and/or hiring signals from a specific source.
"""

from .a16z_scraper import A16ZSignalScraper
from .builtin_scraper import BuiltInSignalScraper
from .authenticjobs_scraper import AuthenticJobsSignalScraper
from .gorails_scraper import GoRailsSignalScraper
from .hiring_cafe_scraper import HiringCafeSignalScraper
from .itjobpro_scraper import ITJobProSignalScraper
from .jobright_scraper import JobrightSignalScraper
from .joinrise_scraper import JoinRiseSignalScraper
from .cryptocurrencyjobs_scraper import CryptocurrencyJobsSignalScraper
from .models import ArticleInfo, CompanySnapshot, FundingArticleDetails, Signal
from .nodesk_scraper import NoDeskSignalScraper
from .startups_gallery_scraper import StartupsGallerySignalScraper
from .techcareers_scraper import TechCareersSignalScraper
from .techcrunch_scraper import TechCrunchSignalScraper
from .themuse_scraper import TheMuseSignalScraper
from .venturefizz_scraper import VentureFizzSignalScraper
from .welcome_to_the_jungle_scraper import WelcomeToTheJungleSignalScraper
from .wellfound_scraper import WellfoundSignalScraper
from .yc_scraper import YCombinatorSignalScraper

__all__ = [
    # Scrapers
    "A16ZSignalScraper",
    "BuiltInSignalScraper",
    "AuthenticJobsSignalScraper",
    "GoRailsSignalScraper",
    "HiringCafeSignalScraper",
    "ITJobProSignalScraper",
    "JobrightSignalScraper",
    "CryptocurrencyJobsSignalScraper",
    "JoinRiseSignalScraper",
    "NoDeskSignalScraper",
    "StartupsGallerySignalScraper",
    "TechCareersSignalScraper",
    "TechCrunchSignalScraper",
    "TheMuseSignalScraper",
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
