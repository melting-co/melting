"""
Signal data models for BuiltIn scraper.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class FundingData:
    """Funding-specific signal data extracted from BuiltIn articles."""
    amount: Optional[str] = None  # e.g., "250M"
    round: Optional[str] = None  # e.g., "Series C"
    valuation: Optional[str] = None  # e.g., "1.95B"
    lead_investor: Optional[str] = None
    total_funding: Optional[str] = None  # e.g., "338M"


@dataclass
class CompanySnapshot:
    """Company data from BuiltIn profile page."""
    employee_count: Optional[int] = None
    year_founded: Optional[int] = None
    location: Optional[str] = None
    industries: list[str] = field(default_factory=list)
    tech_stack: list[str] = field(default_factory=list)
    open_positions: int = 0
    jobs_by_department: dict[str, int] = field(default_factory=dict)


@dataclass
class Signal:
    """
    A company signal ready for webhook upload.

    Represents either a funding event or hiring activity signal
    from BuiltIn scraping.
    """
    company_name: str
    company_domain: str
    category: str  # "company_funding" or "company_hiring"
    signal_type: str  # "funding", "hiring_surge", etc.
    source: str  # "builtin_nyc", "builtin_sf", etc.
    source_url: str
    title: str
    signal_date: str  # ISO format: "2026-01-12"
    data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "company_name": self.company_name,
            "company_domain": self.company_domain,
            "category": self.category,
            "signal_type": self.signal_type,
            "source": self.source,
            "source_url": self.source_url,
            "title": self.title,
            "signal_date": self.signal_date,
            "data": self.data,
        }


@dataclass
class ArticleInfo:
    """Intermediate data structure for article parsing."""
    title: str
    url: str
    published_date: Optional[str] = None
    summary: Optional[str] = None


@dataclass
class FundingArticleDetails:
    """Detailed funding information extracted from an article page."""
    article_url: str
    company_name: Optional[str] = None
    company_website_url: Optional[str] = None
    company_builtin_url: Optional[str] = None
    amount: Optional[str] = None
    round: Optional[str] = None
    valuation: Optional[str] = None
    lead_investor: Optional[str] = None
    total_funding: Optional[str] = None
    published_date: Optional[str] = None
    title: Optional[str] = None


@dataclass
class JobListing:
    """A job listing from BuiltIn jobs page."""
    title: str
    job_url: str
    company_name: str
    company_builtin_url: str
    posted_time: str  # e.g., "An Hour Ago", "3 Hours Ago"
    work_type: Optional[str] = None  # Remote, Hybrid, In-Office
    location: Optional[str] = None


@dataclass
class CompanyJobs:
    """Aggregated jobs for a single company."""
    company_name: str
    company_builtin_url: str
    jobs: list[JobListing] = field(default_factory=list)

    @property
    def job_count(self) -> int:
        return len(self.jobs)

    @property
    def job_titles(self) -> list[str]:
        return [job.title for job in self.jobs]
