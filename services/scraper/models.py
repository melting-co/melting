"""
Request/Response Models

Pydantic models for API request validation.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CareerScrapeRequest(BaseModel):
    """Request for single career page scrape."""
    domain: str
    company_name: str
    career_page_url: Optional[str] = None


class CareerBatchRequest(BaseModel):
    """Request for batch career page scrape."""
    companies: list[dict]


class GalleryScrapeRequest(BaseModel):
    """Request for startups.gallery scrape."""
    cutoff_time: datetime


class WebsiteScrapeRequest(BaseModel):
    """Request for generic website scrape."""
    url: str
    extract_links: bool = True
    extract_text: bool = True
