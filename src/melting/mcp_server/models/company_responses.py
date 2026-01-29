"""
MCP Response Models for Company Tools

Slim response models that expose only essential fields to the agent.
Hide internal system fields, pipeline statuses, and third-party IDs.

These models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from melting.core.models.companies import (
    Company,
    CompanySearchResult,
    CompanyTrackingResponse,
    PursuitStatus,
    TrackedCompanyWithStats,
)


class CompanySummary(BaseModel):
    """
    Slim company for list views and search results.

    Used by: search_companies, create_company
    """

    company_id: str
    name: str
    domain: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None
    source: Optional[str] = None  # "local" or "apollo" for search results

    @classmethod
    def from_search_result(cls, result: CompanySearchResult) -> "CompanySummary":
        """Create from CompanySearchResult (search_companies result)."""
        return cls(
            company_id=result.id or result.apollo_id or "",
            name=result.name,
            domain=result.domain,
            industry=result.industry,
            size=result.company_size,
            location=result.location,
            logo_url=result.logo_url,
            source=result.source,
        )

    @classmethod
    def from_company(cls, company: Company) -> "CompanySummary":
        """Create from Company model (create_company result)."""
        return cls(
            company_id=company.id,
            name=company.name,
            domain=company.domain,
            industry=company.industry,
            size=company.company_size,
            location=company.location,
            logo_url=company.logo_url,
            source="local",
        )


class CompanyDetail(BaseModel):
    """
    Full company details for single-company views.

    Used by: get_company
    """

    company_id: str
    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    logo_url: Optional[str] = None

    # Basic info
    description: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[str] = None
    location: Optional[str] = None

    # Enrichment data (extracted from enrichment JSONB)
    employee_count: Optional[int] = None
    funding_stage: Optional[str] = None
    tech_stack: List[str] = []

    @classmethod
    def from_company(cls, company: Company) -> "CompanyDetail":
        """Create from Company model (get_company result)."""
        # Extract fields from enrichment JSONB if available
        enrichment = company.enrichment or {}

        employee_count = enrichment.get("estimated_num_employees")
        funding_stage = enrichment.get("latest_funding_stage")

        # Extract tech stack from technologies array
        tech_stack = []
        if enrichment.get("technologies"):
            tech_stack = [t.get("name") for t in enrichment["technologies"] if t.get("name")][:10]

        return cls(
            company_id=company.id,
            name=company.name,
            domain=company.domain,
            website=company.website,
            career_page_url=company.career_page_url,
            logo_url=company.logo_url,
            description=company.description,
            industry=company.industry,
            size=company.company_size,
            location=company.location,
            employee_count=employee_count,
            funding_stage=funding_stage,
            tech_stack=tech_stack,
        )


class TrackedCompanySummary(BaseModel):
    """
    Tracked company summary for list views.

    Used by: get_tracked_companies
    """

    company_id: str
    name: str
    domain: Optional[str] = None
    industry: Optional[str] = None
    size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None

    # Tracking fields
    interest_level: str
    notes: Optional[str] = None

    # Activity stats
    jobs_count: int = 0
    contacts_count: int = 0

    @classmethod
    def from_tracked_with_stats(cls, company: TrackedCompanyWithStats) -> "TrackedCompanySummary":
        """Create from TrackedCompanyWithStats (get_tracked_companies result)."""
        return cls(
            company_id=company.company_id,
            name=company.name,
            domain=company.domain,
            industry=company.industry,
            size=company.company_size,
            location=company.location,
            logo_url=company.logo_url,
            interest_level=company.interest_level,
            notes=company.notes,
            jobs_count=company.jobs_count,
            contacts_count=company.contacts_count,
        )


class CompanyTrackingResult(BaseModel):
    """
    Result of track/update operations.

    Used by: update_company
    """

    company_id: str
    interest_level: str
    notes: Optional[str] = None
    message: str

    @classmethod
    def from_tracking_response(
        cls,
        tracking: CompanyTrackingResponse,
        message: str,
    ) -> "CompanyTrackingResult":
        """Create from CompanyTrackingResponse."""
        return cls(
            company_id=tracking.company_id,
            interest_level=tracking.interest_level,
            notes=tracking.notes,
            message=message,
        )


class JobInPursuit(BaseModel):
    """Slim job info for pursuit status."""

    job_id: str
    title: str
    status: str


class ContactInPursuit(BaseModel):
    """Slim contact info for pursuit status."""

    contact_id: str
    name: str
    temperature: str


class PursuitSummary(BaseModel):
    """
    Pursuit status summary for a company.

    Used by: get_pursuit_status
    """

    company_id: str
    interest_level: str
    jobs_total: int = 0
    jobs_by_status: Dict[str, int] = {}
    contacts_total: int = 0
    contacts_enrolled: int = 0
    contacts_by_temperature: Dict[str, int] = {}

    @classmethod
    def from_pursuit_status(cls, status: PursuitStatus) -> "PursuitSummary":
        """Create from PursuitStatus (get_pursuit_status result)."""
        return cls(
            company_id=status.company_id,
            interest_level=status.interest_level,
            jobs_total=status.jobs.total,
            jobs_by_status=status.jobs.by_status,
            contacts_total=status.contacts.total,
            contacts_enrolled=status.contacts.enrolled,
            contacts_by_temperature=status.contacts.by_temperature,
        )


# =============================================================================
# List/Collection Result Models (for LLM output schema visibility)
# =============================================================================


class CompanyListResult(BaseModel):
    """Result of searching companies."""

    companies: List[CompanySummary]
    count: int


class TrackedCompanyListResult(BaseModel):
    """Result of listing tracked companies."""

    companies: List[TrackedCompanySummary]
    count: int


# =============================================================================
# Action Result Models
# =============================================================================


class UntrackResult(BaseModel):
    """Result of untrack operations."""

    success: bool
    message: str


class CompanyReportResult(BaseModel):
    """Result of getting a company research report."""

    exists: bool
    report: Optional[Dict[str, Any]] = None
    company_name: str
    generated_at: Optional[str] = None
    hint: Optional[str] = None


class ReportPromptResult(BaseModel):
    """Result of getting a report generation prompt."""

    prompt: str
    company_id: str
    company_name: str


class SaveReportResult(BaseModel):
    """Result of saving a company report."""

    success: bool
    company_id: str


class CompanyErrorResult(BaseModel):
    """Error response for company operations."""

    error: str


# =============================================================================
# News/TLDR Result Models
# =============================================================================


class NewsArticleSummary(BaseModel):
    """
    News article summary for list views.

    Used by: get_company_news
    """

    article_id: str
    article_url: str
    headline: Optional[str] = None
    tldr: Optional[str] = None
    published_date: Optional[str] = None

    @classmethod
    def from_news_article(cls, article) -> "NewsArticleSummary":
        """Create from NewsArticle model."""
        return cls(
            article_id=article.id,
            article_url=article.article_url,
            headline=article.headline,
            tldr=article.tldr,
            published_date=article.published_date.isoformat() if article.published_date else None,
        )


class NewsListResult(BaseModel):
    """Result of getting company news."""

    articles: List[NewsArticleSummary]
    count: int
    company_id: str


class SaveNewsTldrResult(BaseModel):
    """Result of saving a news TLDR."""

    success: bool
    article_id: str
    company_id: str
    article_url: str
