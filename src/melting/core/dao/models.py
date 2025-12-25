"""
Pydantic models for Melting
These models provide type safety and automatic type conversion (e.g., UUID → str)
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from melting.core.utils.jsonb_utils import jsonb_to_dict


class User(BaseModel):
    """
    User model - matches users table schema

    Note: id field is str (not UUID) - Pydantic auto-converts UUID → string
    """
    id: str  # Auto-converts UUID from database to string

    @field_validator('id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        """Convert UUID to string if needed"""
        if isinstance(v, UUID):
            return str(v)
        return v
    username: str
    email: str
    password_hash: str = Field(exclude=True)  # Hidden from API responses
    is_active: bool
    is_admin: bool = False
    must_change_password: bool = False
    failed_login_attempts: int = 0
    locked_until: Optional[datetime] = None

    # Password reset fields
    password_reset_token_expires_at: Optional[datetime] = None

    # Resume fields (for future)
    resume_text: Optional[str] = None
    resume_file_url: Optional[str] = None
    resume_file_name: Optional[str] = None
    resume_uploaded_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True  # Allows User(**dict(row))


class Company(BaseModel):
    """
    Company model - matches companies table schema
    """
    id: str  # Auto-converts UUID from database to string

    @field_validator('id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        """Convert UUID to string if needed"""
        if isinstance(v, UUID):
            return str(v)
        return v

    name: str
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    logo_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    domain: Optional[str] = None
    job_board_urls: Dict[str, Any] = {}
    scraper_config: Dict[str, Any] = {}
    scraper_last_error: Optional[str] = None

    @field_validator('job_board_urls', 'scraper_config', 'technologies', mode='before')
    @classmethod
    def parse_jsonb_fields(cls, v):
        """Convert JSON string from DB to dict/list if needed"""
        return jsonb_to_dict(v)
    last_scraped_at: Optional[datetime] = None

    # Career page scraping fields
    job_scrape_status: Optional[str] = None  # 'queued', 'processing', 'complete', 'complete_no_jobs', 'failed'
    job_scrape_attempts: int = 0
    last_job_scrape_at: Optional[datetime] = None
    scrape_job_id: Optional[str] = None  # ID of queued scrape job (if any)
    scrape_started_at: Optional[datetime] = None  # When current scrape started (for lock timeout)
    job_scrape_error: Optional[str] = None  # Error message from last failed scrape

    # Apollo.io enrichment fields
    apollo_organization_id: Optional[str] = None
    revenue: Optional[int] = None  # Annual revenue in USD
    funding_stage: Optional[str] = None  # Series A, B, C, etc.
    funding_total: Optional[int] = None  # Total funding raised in USD
    phone: Optional[str] = None
    technologies: List[str] = []  # Tech stack (JSONB array)
    enriched_at: Optional[datetime] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class Job(BaseModel):
    """
    Job model - matches jobs table schema
    """
    id: str  # Auto-converts UUID from database to string
    company_id: str  # Auto-converts UUID from database to string

    @field_validator('id', 'company_id', mode='before')
    @classmethod
    def convert_uuid_to_str(cls, v):
        """Convert UUID to string if needed"""
        if isinstance(v, UUID):
            return str(v)
        return v

    title: str
    location: Optional[str] = None
    role_type: Optional[str] = None
    seniority_level: Optional[str] = None
    employment_type: Optional[str] = None
    remote_policy: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    description: Optional[str] = None
    requirements: Optional[str] = None
    benefits: Optional[str] = None
    raw_html_temp: Optional[str] = None
    markdown_temp: Optional[str] = None
    raw_html_s3_key: Optional[str] = None
    markdown_s3_key: Optional[str] = None
    application_url: str
    posted_date: Optional[datetime] = None
    scraper_source: Optional[str] = None
    external_id: Optional[str] = None
    scraper_metadata: Dict[str, Any] = {}
    raw_data: Optional[Dict[str, Any]] = None

    @field_validator('scraper_metadata', 'raw_data', mode='before')
    @classmethod
    def parse_jsonb_fields(cls, v):
        """Convert JSON string from DB to dict if needed"""
        return jsonb_to_dict(v)

    scraped_at: Optional[datetime] = None
    is_active: bool = True
    deactivated_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
