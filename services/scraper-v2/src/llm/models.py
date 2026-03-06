"""Pydantic models for LLM extraction."""

from typing import List, Optional

from pydantic import BaseModel


class JobExtractionJob(BaseModel):
    """Single job for structured output parsing."""

    title: str
    application_url: str
    location: Optional[str] = None
    department: Optional[str] = None
    employment_type: Optional[str] = None
    remote_status: Optional[str] = None


class JobExtractionResult(BaseModel):
    """Wrapper for OpenAI structured output parsing."""

    jobs: List[JobExtractionJob]
