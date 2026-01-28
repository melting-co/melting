"""
MCP Response Models for User Tools

Slim response models that expose only essential fields to the agent.
Hide internal system fields like user_id and metadata.
"""

from typing import Any, Dict, Optional

from pydantic import BaseModel


class UserProfile(BaseModel):
    """
    User profile summary (without resume text for efficiency).

    Used by: get_user_profile
    """

    name: str
    gmail_email: Optional[str] = None
    profile: Optional[Dict[str, Any]] = None

    @classmethod
    def from_context(
        cls,
        first_name: Optional[str],
        last_name: Optional[str],
        gmail_email: Optional[str],
        profile: Optional[Dict[str, Any]],
    ) -> "UserProfile":
        """Create from user context data."""
        first = first_name or ""
        last = last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            name=name,
            gmail_email=gmail_email,
            profile=profile,
        )
