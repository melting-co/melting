"""
MCP Response Models for User Tools

Slim response models that expose only essential fields to the agent.
Hide internal system fields like user_id and metadata.

These models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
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
    phone_number: Optional[str] = None
    profile: Optional[Dict[str, Any]] = None

    @classmethod
    def from_context(
        cls,
        first_name: Optional[str],
        last_name: Optional[str],
        gmail_email: Optional[str],
        phone_number: Optional[str] = None,
        profile: Optional[Dict[str, Any]] = None,
    ) -> "UserProfile":
        """Create from user context data."""
        first = first_name or ""
        last = last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            name=name,
            gmail_email=gmail_email,
            phone_number=phone_number,
            profile=profile,
        )


# =============================================================================
# Action Result Models
# =============================================================================


class ResumeTextResult(BaseModel):
    """Result of getting user's resume text."""

    resume_text: Optional[str] = None


class ProfileUpdateResult(BaseModel):
    """Result of updating user profile."""

    profile: Dict[str, Any]
