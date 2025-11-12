"""
Pydantic models for Melting.io
These models provide type safety and automatic type conversion (e.g., UUID → str)
"""
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
from datetime import datetime
from uuid import UUID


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
    must_change_password: bool = False
    failed_login_attempts: int = 0
    locked_until: Optional[datetime] = None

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
