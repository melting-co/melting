"""Task Domain Models."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, field_validator


def convert_uuid(v: Any) -> str:
    if isinstance(v, UUID):
        return str(v)
    return v


class TaskType(str, Enum):
    INTERVIEW = "interview"
    APPLICATION = "application"
    EMAIL = "email"
    RESPOND = "respond"
    MISC = "misc"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class TaskPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Task(BaseModel):
    """Task entity (database model)."""
    id: str
    user_id: str
    title: str
    description: Optional[str] = None
    type: TaskType
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[datetime] = None
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    contact_id: Optional[str] = None
    source_id: Optional[str] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @field_validator('id', 'user_id', 'company_id', 'job_id', 'contact_id', 'source_id', mode='before')
    @classmethod
    def convert_uuids(cls, v):
        if v is None:
            return v
        return convert_uuid(v)

    class Config:
        from_attributes = True
        use_enum_values = True
