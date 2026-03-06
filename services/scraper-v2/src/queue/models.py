"""Queue and job models."""

from typing import Any, Dict, Optional

from pydantic import BaseModel


class QueuedJob(BaseModel):
    """Job queued for processing."""

    id: str
    job_type: str  # "career"
    company_id: str
    payload: Dict[str, Any]
    webhook_url: str


class EnqueueResult(BaseModel):
    """Result of enqueueing a job."""

    job_id: str
    is_duplicate: bool
