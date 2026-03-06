"""
Company Domain Models

Models for company-related operations including:
- Company entity (database model)
- Company tracking entity
- Company search results
- Company tracking responses
- Pursuit status aggregations
- News and research reports
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, field_validator

from melting.core.utils.jsonb_utils import jsonb_to_dict

# =============================================================================
# Shared Utilities
# =============================================================================


def convert_uuid(v: Any) -> str:
    """Convert UUID to string if needed."""
    if isinstance(v, UUID):
        return str(v)
    return v


# =============================================================================
# Enums
# =============================================================================


class CompanyInterestLevel(str, Enum):
    """User's interest level in a company."""
    INTERESTED = "interested"
    PRIORITY = "priority"
    PAUSED = "paused"
    NOT_INTERESTED = "not_interested"


# Type alias for literal interest levels (used in responses)
InterestLevel = Literal["interested", "priority", "paused", "not_interested"]


# =============================================================================
# Entity Models (Database)
# =============================================================================


class Company(BaseModel):
    """
    Company model - V2 schema.

    V2 changes:
    - enrichment: JSONB for Apollo data (revenue, funding_stage, etc.)
    - signals: JSONB for real-time intelligence (funding, hiring, news)
    - Simplified status fields
    """
    id: str

    @field_validator('id', mode='before')
    @classmethod
    def convert_id_uuid(cls, v):
        return convert_uuid(v)

    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    alternative_sources: Optional[List[str]] = None  # Fallback URLs if primary career_page_url fails
    logo_url: Optional[str] = None

    # Basic info
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None

    # Jobs discovery status
    jobs_scrape_status: Optional[str] = None
    jobs_scrape_error: Optional[str] = None
    last_jobs_scrape_at: Optional[datetime] = None
    jobs_discovery_count: int = 0  # Attempts in current 24h window
    jobs_discovery_reset_at: Optional[datetime] = None  # When the 24h window started

    # Contact discovery status
    contact_search_status: Optional[str] = None
    contact_search_error: Optional[str] = None
    last_contact_search_at: Optional[datetime] = None

    # Apollo enrichment (V2: JSONB)
    apollo_id: Optional[str] = None
    enrichment: Optional[Dict[str, Any]] = None
    enriched_at: Optional[datetime] = None

    @field_validator('enrichment', 'research_report', 'signals', mode='before')
    @classmethod
    def parse_jsonb(cls, v):
        if v is None:
            return None
        return jsonb_to_dict(v) if v else None

    # Research report
    research_status: Optional[str] = None
    research_report: Optional[Dict[str, Any]] = None
    research_generated_at: Optional[datetime] = None

    # News discovery
    news_status: Optional[str] = None
    news_error: Optional[str] = None
    blog_url: Optional[str] = None
    news_updated_at: Optional[datetime] = None

    # Signals (V2: JSONB for funding, hiring, news events)
    signals: Optional[Dict[str, Any]] = None
    signals_updated_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CompanyTracking(BaseModel):
    """User's tracking relationship with a company."""
    user_id: str
    company_id: str

    @field_validator('user_id', 'company_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    interest_level: str = "interested"
    notes: Optional[str] = None

    tracked_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# =============================================================================
# Search Results
# =============================================================================


class CompanySearchResult(BaseModel):
    """
    Company search result - either from local DB or Apollo.

    For local results, all Company fields are populated.
    For Apollo results, only basic fields are populated (id may be apollo_id).
    """

    # Core fields (always present)
    id: Optional[str] = None
    name: str
    domain: Optional[str] = None
    source: Literal["local", "apollo"]

    # Optional fields (may be present from either source)
    website: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None

    # Apollo-specific fields (only from Apollo results)
    apollo_id: Optional[str] = None

    # Local-specific fields (only from local results)
    career_page_url: Optional[str] = None
    enrichment: Optional[Dict[str, Any]] = None
    enriched_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_company(
        cls, company: Company, source: Literal["local", "apollo"] = "local"
    ) -> "CompanySearchResult":
        """Create from a Company model."""
        return cls(
            id=company.id,
            name=company.name,
            domain=company.domain,
            source=source,
            website=company.website,
            logo_url=company.logo_url,
            description=company.description,
            industry=company.industry,
            company_size=company.company_size,
            location=company.location,
            apollo_id=company.apollo_id,
            career_page_url=company.career_page_url,
            enrichment=company.enrichment,
            enriched_at=company.enriched_at,
            created_at=company.created_at,
            updated_at=company.updated_at,
        )

    @classmethod
    def from_apollo_dict(cls, data: Dict[str, Any]) -> "CompanySearchResult":
        """Create from Apollo API response dict."""
        estimated_employees = data.get("estimated_num_employees")
        return cls(
            id=data.get("id"),
            name=data["name"],  # Required field - fail if missing
            domain=data.get("domain"),
            source="apollo",
            website=data.get("website_url"),
            logo_url=data.get("logo_url"),
            description=data.get("short_description"),
            industry=data.get("industry"),
            company_size=str(estimated_employees) if estimated_employees else None,
            location=data.get("city"),
            apollo_id=data.get("id"),
        )


# =============================================================================
# Company Tracking Responses
# =============================================================================


class CompanyTrackingResponse(BaseModel):
    """
    Response for company tracking operations.

    Returned by: track_company, update_interest_level, update_notes, get_tracked_company
    """

    user_id: str
    company_id: str
    interest_level: InterestLevel
    notes: Optional[str] = None
    tracked_at: datetime
    updated_at: datetime

    @field_validator("user_id", "company_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @classmethod
    def from_tracking(cls, tracking: CompanyTracking) -> "CompanyTrackingResponse":
        """Create from a CompanyTracking DAO model."""
        return cls(
            user_id=tracking.user_id,
            company_id=tracking.company_id,
            interest_level=tracking.interest_level,
            notes=tracking.notes,
            tracked_at=tracking.tracked_at,
            updated_at=tracking.updated_at,
        )

    class Config:
        from_attributes = True


class TrackedCompanyWithDetails(BaseModel):
    """
    Tracked company with full company details joined.

    Returned by: get_tracked_companies
    """

    # Tracking fields
    user_id: str
    company_id: str
    interest_level: InterestLevel
    notes: Optional[str] = None
    tracked_at: datetime
    updated_at: datetime

    # Company fields
    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None

    @field_validator("user_id", "company_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TrackedCompanyWithDetails":
        """Create from a joined query row dict."""
        return cls(**row)

    class Config:
        from_attributes = True


class TrackedCompanyWithStats(BaseModel):
    """
    Tracked company with full details and activity stats.

    Returned by: get_tracked_companies_with_stats
    """

    # Tracking fields
    user_id: str
    company_id: str
    interest_level: InterestLevel
    notes: Optional[str] = None
    tracked_at: datetime
    updated_at: datetime

    # Company fields
    name: str
    domain: Optional[str] = None
    website: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None

    # Activity stats
    jobs_count: int = 0
    jobs_active: int = 0
    contacts_count: int = 0
    contacts_enrolled: int = 0
    drafts_pending: int = 0
    activity_score: int = 1  # 1-5

    @field_validator("user_id", "company_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TrackedCompanyWithStats":
        """Create from a joined query row dict."""
        return cls(**row)

    class Config:
        from_attributes = True


class TrackingCounts(BaseModel):
    """
    Counts of tracked companies by interest level.

    Returned by: get_tracking_counts
    """

    interested: int = 0
    priority: int = 0
    paused: int = 0
    not_interested: int = 0

    @classmethod
    def from_dict(cls, counts: Dict[str, int]) -> "TrackingCounts":
        """
        Create from a {interest_level: count} dict.

        Missing keys indicate 0 count (no companies in that interest level).
        """
        return cls(
            interested=counts["interested"] if "interested" in counts else 0,
            priority=counts["priority"] if "priority" in counts else 0,
            paused=counts["paused"] if "paused" in counts else 0,
            not_interested=counts["not_interested"] if "not_interested" in counts else 0,
        )


# =============================================================================
# Pursuit Status (Aggregation)
# =============================================================================


class JobStats(BaseModel):
    """Job statistics for a company pursuit."""

    total: int = 0
    by_status: Dict[str, int] = {}


class ContactStats(BaseModel):
    """Contact statistics for a company pursuit."""

    total: int = 0
    enrolled: int = 0
    by_temperature: Dict[str, int] = {}


class PursuitStatus(BaseModel):
    """
    Full pursuit status at a company.

    Aggregates data from company_tracking, job_tracking, and contact_tracking.

    Returned by: get_pursuit_status
    """

    company_id: str
    interest_level: InterestLevel
    notes: Optional[str] = None
    jobs: JobStats
    contacts: ContactStats
    tracked_at: datetime

    @field_validator("company_id", mode="before")
    @classmethod
    def convert_uuid_field(cls, v):
        return convert_uuid(v)


# =============================================================================
# Timeline
# =============================================================================


class TimelineActivity(BaseModel):
    """
    Activity item in a company timeline.

    Merges job_activities and contact_activities with source attribution.

    Returned by: get_company_timeline
    """

    id: str
    user_id: str
    source: Literal["job", "contact"]

    # Either job_id or contact_id depending on source
    job_id: Optional[str] = None
    contact_id: Optional[str] = None

    activity_type: str
    title: str
    notes: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    occurred_at: datetime
    created_at: datetime

    @field_validator("id", "user_id", "job_id", "contact_id", mode="before")
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    @classmethod
    def from_row(cls, row: Dict[str, Any], source: Literal["job", "contact"]) -> "TimelineActivity":
        """Create from an activity row dict with source."""
        return cls(source=source, **row)

    class Config:
        from_attributes = True


# =============================================================================
# News & Research
# =============================================================================


class NewsArticle(BaseModel):
    """News article associated with a company."""

    id: str
    company_id: str
    article_url: str
    headline: Optional[str] = None
    tldr: Optional[str] = None
    published_date: Optional[datetime] = None
    discovered_at: Optional[datetime] = None
    generated_at: Optional[datetime] = None


class ResearchReport(BaseModel):
    """Company research report."""

    company_id: str
    report: Dict[str, Any]
    generated_at: datetime
