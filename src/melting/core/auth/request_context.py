"""
Request Context Model

This module defines the RequestContext model used throughout the application
to carry authenticated user information. Separated from auth_manager to avoid
circular dependencies.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class RequestContext(BaseModel):
    """
    Request-scoped context containing authenticated user information.
    This is NOT a persistent session - it's created for each request from JWT data.
    Its purpose is to avoid passing user/auth parameters deep into the call stack.

    V2: No username field - email is the primary identifier.
    """

    user_id: str
    email: str  # V2: email is the primary identifier (no username)
    is_admin: bool = False
    must_change_password: bool = False  # True when user needs to set a new password
    created_at: datetime
    expires_at: datetime
    session_id: Optional[str] = None  # JWT token

    # Cached user object from database validation
    # Populated during JWT verification to avoid repeated database lookups
    user: Optional[Any] = None  # Actually User model when populated

    class Config:
        arbitrary_types_allowed = True
