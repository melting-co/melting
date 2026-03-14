"""
MCP Tools for Contact Operations

Tools for tracking, managing, and discovering contacts.
"""

from typing import Annotated, List, Literal, Optional, Union

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.company_manager import company_manager
from melting.core.contact_tracking_manager import contact_tracking_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.core.models.mcp_responses import (
    ContactDetail,
    ContactDiscoveryStatusResult,
    ContactErrorResult,
    ContactListResult,
    ContactSummary,
    ContactTrackingResult,
    ContactUntrackResult,
)

# Type aliases for common Literal types
ContactTemperature = Literal["cold", "warm", "hot"]
ContactAction = Literal["track", "update", "untrack"]


@mcp.tool
async def get_tracked_contacts(
    company_id: Annotated[Optional[str], Field(description="Filter by company UUID")] = None,
    temperature: Annotated[Optional[ContactTemperature], Field(description="Filter by relationship temperature: cold, warm, hot")] = None,
    is_enrolled: Annotated[Optional[bool], Field(description="Filter by sequence enrollment status")] = None,
    is_starred: Annotated[Optional[bool], Field(description="Filter by starred status")] = None,
    limit: Annotated[int, Field(description="Max contacts to return", ge=1, le=500)] = 50,
    user_id: str = Depends(get_current_user_id),
) -> ContactListResult:
    """List your tracked contacts with optional filters."""
    result = await contact_tracking_manager.get_tracked_contacts(
        user_id=user_id,
        company_id=company_id,
        temperature=temperature,
        is_enrolled=is_enrolled,
        is_starred=is_starred,
        limit=limit,
    )
    summaries = [ContactSummary.from_tracked_list_item(c) for c in result.contacts]
    return ContactListResult(contacts=summaries, count=result.total_count)


@mcp.tool
async def get_contact(
    contact_id: Annotated[str, Field(description="UUID of the contact")],
    user_id: str = Depends(get_current_user_id),
) -> ContactDetail:
    """Get detailed information about a tracked contact including company info, tracking status, and relationship data."""
    contact = await contact_tracking_manager.get_tracked_contact(user_id, contact_id)
    return ContactDetail.from_tracked_with_details(contact)


@mcp.tool
async def update_contact(
    contact_id: Annotated[str, Field(description="UUID of the contact")],
    action: Annotated[ContactAction, Field(description="Operation to perform: track, update, untrack")],
    temperature: Annotated[Optional[ContactTemperature], Field(description="Relationship temperature: cold (no relationship), warm (have communicated), hot (strong relationship)")] = None,
    notes: Annotated[Optional[str], Field(description="Notes about this contact")] = None,
    tags: Annotated[Optional[List[str]], Field(description="Tags list")] = None,
    is_starred: Annotated[Optional[bool], Field(description="Whether to star this contact")] = None,
    how_we_met: Annotated[Optional[str], Field(description="How you met this person")] = None,
    can_refer_me: Annotated[Optional[bool], Field(description="Whether they can refer you")] = None,
    user_id: str = Depends(get_current_user_id),
) -> Union[ContactTrackingResult, ContactUntrackResult, ContactErrorResult]:
    """
    Track, update, or untrack a contact.

    Actions:
    - track: Add contact to tracked list (starts as "cold")
    - update: Update any tracking fields (temperature, notes, tags, etc.)
    - untrack: Remove contact from tracked list
    """
    if action == "track":
        tracking = await contact_tracking_manager.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
        )
        message = "Contact now tracked"
    elif action == "update":
        # Update temperature if provided
        if temperature:
            await contact_tracking_manager.set_temperature(
                user_id=user_id,
                contact_id=contact_id,
                temperature=temperature,
            )
        # Update other fields
        tracking = await contact_tracking_manager.update_tracking(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
            tags=tags,
            is_starred=is_starred,
            how_we_met=how_we_met,
            can_refer_me=can_refer_me,
        )
        message = "Contact tracking updated"
    elif action == "untrack":
        removed = await contact_tracking_manager.untrack_contact(user_id, contact_id)
        return ContactUntrackResult(
            success=removed,
            message="Contact untracked" if removed else "Contact was not tracked",
        )
    else:
        return ContactErrorResult(error=f"Invalid action: {action}. Use track, update, or untrack")

    return ContactTrackingResult.from_tracking(tracking, message=message)


@mcp.tool
async def enrich_contact(
    contact_id: Annotated[str, Field(description="UUID of the contact to enrich")],
    user_id: str = Depends(get_current_user_id),
) -> ContactDetail:
    """
    Enrich a contact with Apollo data.

    Fetches additional info like email, phone, LinkedIn, employment history.
    Uses Apollo credits. Works best when contact has apollo_id, email, or name+company.
    """
    contact = await company_manager.enrich_contact(contact_id, user_id)

    # Get company name for the response
    company = await company_manager.get(contact.company_id)
    company_name = company.name if company else "Unknown Company"

    return ContactDetail.from_contact(contact, company_name)


@mcp.tool
async def get_company_contacts(
    company_id: Annotated[str, Field(description="UUID of the company")],
    title_filter: Annotated[Optional[str], Field(description="Filter by job title keyword")] = None,
    limit: Annotated[int, Field(description="Max contacts to return", ge=1, le=500)] = 100,
) -> ContactListResult:
    """
    Get all discovered contacts at a company.

    Returns contacts from Apollo enrichment or manual entry.
    These are the people you can track for outreach.

    IMPORTANT - Check the count in the response:
    - If count=0, call discover_contacts to find contacts via Apollo
    - If contacts exist, do NOT call discover_contacts
    """
    # Get company name for the response
    company = await company_manager.get(company_id)
    company_name = company.name if company else "Unknown Company"

    contacts = await company_manager.get_contacts(
        company_id=company_id,
        title_filter=title_filter,
        limit=limit,
    )
    summaries = [ContactSummary.from_contact(c, company_name) for c in contacts]
    return ContactListResult(contacts=summaries, count=len(contacts))


@mcp.tool
async def discover_contacts(
    company_id: Annotated[str, Field(description="UUID of the company to discover contacts for")],
    title_keywords: Annotated[Optional[List[str]], Field(description="Title keywords to filter by department/role (e.g., ['engineering', 'cto'])")] = None,
    user_id: str = Depends(get_current_user_id),
) -> ContactDiscoveryStatusResult:
    """
    Trigger contact discovery for a company via Apollo.

    IMPORTANT - Only call this tool when:
    - get_company_contacts returned count=0 (no contacts exist)

    Do NOT call if contacts already exist - Apollo searches consume API credits.

    TITLE FILTERS - Apply based on user's target role to find relevant contacts:
    - Use broad department keywords (Apollo matches partial strings)
    - Example: Engineer seeking role → ["engineering", "software", "cto", "vp engineering"]
    - Example: Product manager → ["product", "pm", "cpo"]
    - No filter = broad mix of contacts
    """
    status = await company_manager.trigger_contact_search(
        company_id=company_id,
        user_id=user_id,
        title_keywords=title_keywords,
    )
    return ContactDiscoveryStatusResult(
        status=status.status,
        company_id=status.company_id,
        job_id=status.job_id,
        message=status.message,
        contacts_found=status.contacts_found,
    )
