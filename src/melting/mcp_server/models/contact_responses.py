"""
MCP Response Models for Contact Tools

Slim response models that expose only essential fields to the agent.
Hide internal system fields, pipeline statuses, and third-party IDs.

These models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from melting.core.models.contacts import (
    Contact,
    ContactTracking,
    ContactTrackingResponse,
    TrackedContactListItem,
    TrackedContactWithDetails,
)


def format_date(dt: Optional[datetime]) -> Optional[str]:
    """Format datetime as YYYY-MM-DD date string."""
    if dt is None:
        return None
    return dt.strftime("%Y-%m-%d")


class ContactSummary(BaseModel):
    """
    Slim contact for list views.

    Used by: get_tracked_contacts, get_company_contacts
    """

    contact_id: str
    name: str
    title: Optional[str] = None
    company: str
    company_id: str
    email: Optional[str] = None
    discovered_at: Optional[str] = None  # YYYY-MM-DD, when contact was discovered
    temperature: str
    starred: bool
    tags: List[str]
    times_contacted: int
    last_contact: Optional[str] = None  # YYYY-MM-DD or None

    @classmethod
    def from_tracked_list_item(cls, contact: TrackedContactListItem) -> "ContactSummary":
        """Create from TrackedContactListItem (get_tracked_contacts result)."""
        # Combine first + last name
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            contact_id=contact.contact_id,
            name=name,
            title=contact.title,
            company=contact.company_name,
            company_id=contact.company_id,
            email=contact.email,
            discovered_at=None,  # Not available in TrackedContactListItem
            temperature=contact.temperature or "cold",
            starred=contact.is_starred or False,
            tags=contact.tags or [],
            times_contacted=0,  # Not available in TrackedContactListItem
            last_contact=None,  # Not available in TrackedContactListItem
        )

    @classmethod
    def from_contact(cls, contact: Contact, company_name: str) -> "ContactSummary":
        """Create from Contact model (get_company_contacts result)."""
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            contact_id=contact.id,
            name=name,
            title=contact.title,
            company=company_name,
            company_id=contact.company_id,
            email=contact.email,
            discovered_at=format_date(contact.discovered_at),
            temperature="cold",  # Not tracked yet
            starred=False,  # Not tracked yet
            tags=[],  # Not tracked yet
            times_contacted=0,
            last_contact=None,
        )


class ContactDetail(BaseModel):
    """
    Full contact details for single-contact views.

    Used by: get_contact, enrich_contact
    """

    contact_id: str
    name: str
    title: Optional[str] = None
    company: str
    company_id: str
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None

    # Relationship
    temperature: str
    starred: bool
    notes: Optional[str] = None
    tags: List[str]
    how_we_met: Optional[str] = None
    can_refer_me: bool

    # Activity
    times_contacted: int
    last_contact: Optional[str] = None  # YYYY-MM-DD
    last_response: Optional[str] = None  # YYYY-MM-DD

    # Sequence (if enrolled)
    enrolled: bool
    enrollment_status: Optional[str] = None

    @classmethod
    def from_tracked_with_details(cls, contact: TrackedContactWithDetails) -> "ContactDetail":
        """Create from TrackedContactWithDetails (get_tracked_contact result)."""
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        return cls(
            contact_id=contact.id,
            name=name,
            title=contact.title,
            company=contact.company.name,
            company_id=contact.company.id,
            email=contact.email,
            phone=None,  # Not in TrackedContactWithDetails
            linkedin_url=contact.linkedin_url,
            temperature=contact.tracking.warmth or "cold",
            starred=False,  # Not in TrackedContactWithDetails tracking info
            notes=contact.tracking.notes,
            tags=[],  # Not in TrackedContactWithDetails tracking info
            how_we_met=None,  # Not in TrackedContactWithDetails tracking info
            can_refer_me=False,  # Not in TrackedContactWithDetails tracking info
            times_contacted=0,  # Not in TrackedContactWithDetails
            last_contact=contact.tracking.last_contact_at,  # Already formatted
            last_response=contact.tracking.last_response_at,  # Already formatted
            enrolled=contact.tracking.is_enrolled,
            enrollment_status=contact.tracking.status if contact.tracking.is_enrolled else None,
        )

    @classmethod
    def from_contact(cls, contact: Contact, company_name: str) -> "ContactDetail":
        """Create from Contact model (enrich_contact result)."""
        first = contact.first_name or ""
        last = contact.last_name or ""
        name = f"{first} {last}".strip() or "Unknown"

        # Extract phone from enrichment if available
        # Note: enrichment is JSONB from Apollo - external API, fields may not exist
        phone = None
        if contact.enrichment and isinstance(contact.enrichment, dict):
            if "phone_numbers" in contact.enrichment and contact.enrichment["phone_numbers"]:
                first_phone = contact.enrichment["phone_numbers"][0]
                if "number" in first_phone:
                    phone = first_phone["number"]
            if not phone and "phone" in contact.enrichment:
                phone = contact.enrichment["phone"]

        return cls(
            contact_id=contact.id,
            name=name,
            title=contact.title,
            company=company_name,
            company_id=contact.company_id,
            email=contact.email,
            phone=phone,
            linkedin_url=contact.linkedin_url,
            temperature="cold",  # Not tracked context
            starred=False,
            notes=None,
            tags=[],
            how_we_met=None,
            can_refer_me=False,
            times_contacted=0,
            last_contact=None,
            last_response=None,
            enrolled=False,
            enrollment_status=None,
        )


class ContactTrackingResult(BaseModel):
    """
    Result of track/update operations.

    Used by: update_contact
    """

    contact_id: str
    temperature: str
    starred: bool
    notes: Optional[str] = None
    tags: List[str]
    how_we_met: Optional[str] = None
    can_refer_me: bool
    enrolled: bool
    message: str

    @classmethod
    def from_tracking_response(
        cls,
        tracking: ContactTrackingResponse,
        message: str,
    ) -> "ContactTrackingResult":
        """Create from ContactTrackingResponse."""
        return cls(
            contact_id=tracking.contact_id,
            temperature=tracking.temperature,
            starred=tracking.is_starred,
            notes=tracking.notes,
            tags=tracking.tags or [],
            how_we_met=tracking.how_we_met,
            can_refer_me=tracking.can_refer_me,
            enrolled=tracking.is_enrolled,
            message=message,
        )

    @classmethod
    def from_tracking(
        cls,
        tracking: ContactTracking,
        message: str,
    ) -> "ContactTrackingResult":
        """Create from ContactTracking entity."""
        return cls(
            contact_id=tracking.contact_id,
            temperature=tracking.temperature,
            starred=tracking.is_starred,
            notes=tracking.notes,
            tags=tracking.tags or [],
            how_we_met=tracking.how_we_met,
            can_refer_me=tracking.can_refer_me,
            enrolled=tracking.is_enrolled,
            message=message,
        )


# =============================================================================
# List/Collection Result Models (for LLM output schema visibility)
# =============================================================================


class ContactListResult(BaseModel):
    """Result of listing contacts (tracked or discovered)."""

    contacts: List[ContactSummary]
    count: int


# =============================================================================
# Action Result Models
# =============================================================================


class UntrackResult(BaseModel):
    """Result of untrack operations."""

    success: bool
    message: str


class DiscoveryStatusResult(BaseModel):
    """Status of an async contact discovery operation."""

    status: str
    company_id: Optional[str] = None
    job_id: Optional[str] = None
    message: Optional[str] = None
    contacts_found: Optional[int] = None


class ContactErrorResult(BaseModel):
    """Error response for contact operations."""

    error: str
