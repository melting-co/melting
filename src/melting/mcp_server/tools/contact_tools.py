"""
MCP Tools for Contact Operations

Tools for tracking, managing, and discovering contacts.
"""

from typing import List, Optional

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.company_manager import company_manager
from melting.core.contact_relationship_manager import contact_relationship_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.contact_responses import (
    ContactDetail,
    ContactSummary,
    ContactTrackingResult,
)


@mcp.tool
async def get_tracked_contacts(
    company_id: Optional[str] = None,
    temperature: Optional[str] = None,
    is_enrolled: Optional[bool] = None,
    is_starred: Optional[bool] = None,
    limit: int = 50,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    List your tracked contacts.

    Args:
        company_id: Filter by company UUID (optional)
        temperature: Filter by relationship temperature: cold, warm, hot
        is_enrolled: Filter by sequence enrollment status (optional)
        is_starred: Filter by starred status (optional)
        limit: Max number to return (default 50)

    Returns:
        List of tracked contacts with contact details and tracking info
    """
    user_id = get_user_id(ctx)
    contacts = await contact_relationship_manager.get_tracked_contacts(
        user_id=user_id,
        company_id=company_id,
        temperature=temperature,
        is_enrolled=is_enrolled,
        is_starred=is_starred,
        limit=limit,
    )
    summaries = [ContactSummary.from_tracked_list_item(c).model_dump() for c in contacts]
    return {"contacts": summaries, "count": len(contacts)}


@mcp.tool
async def get_contact(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get detailed information about a tracked contact.

    Includes contact details, company info, tracking status, and relationship data.

    Args:
        contact_id: UUID of the contact

    Returns:
        Full contact details with tracking info.
        Returns error if contact not found or not tracked.
    """
    user_id = get_user_id(ctx)
    contact = await contact_relationship_manager.get_tracked_contact(user_id, contact_id)
    return ContactDetail.from_tracked_with_details(contact).model_dump()


@mcp.tool
async def update_contact(
    contact_id: str,
    action: str,
    temperature: Optional[str] = None,
    notes: Optional[str] = None,
    tags: Optional[List[str]] = None,
    is_starred: Optional[bool] = None,
    how_we_met: Optional[str] = None,
    can_refer_me: Optional[bool] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Track, update, or untrack a contact. Use the action parameter to specify the operation.

    Actions:
    - track: Add contact to tracked list (starts as "cold")
    - update: Update any tracking fields (temperature, notes, tags, etc.)
    - untrack: Remove contact from tracked list

    Args:
        contact_id: UUID of the contact
        action: One of: track, update, untrack
        temperature: Relationship temperature (cold/warm/hot)
        notes: Notes about this contact
        tags: Tags list
        is_starred: Whether to star this contact
        how_we_met: How you met this person
        can_refer_me: Whether they can refer you

    Temperature values:
    - cold: No relationship yet (default)
    - warm: Have communicated, they know who you are
    - hot: Strong relationship, actively engaged

    Returns:
        Updated tracking record (or success status for untrack)
    """
    user_id = get_user_id(ctx)

    if action == "track":
        tracking = await contact_relationship_manager.track_contact(
            user_id=user_id,
            contact_id=contact_id,
            notes=notes,
        )
        message = "Contact now tracked"
    elif action == "update":
        # Update temperature if provided
        if temperature:
            await contact_relationship_manager.set_temperature(
                user_id=user_id,
                contact_id=contact_id,
                temperature=temperature,
            )
        # Update other fields
        tracking = await contact_relationship_manager.update_tracking(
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
        removed = await contact_relationship_manager.untrack_contact(user_id, contact_id)
        return {
            "success": removed,
            "message": "Contact untracked" if removed else "Contact was not tracked",
        }
    else:
        return {"error": f"Invalid action: {action}. Use track, update, or untrack"}

    return ContactTrackingResult.from_tracking_response(tracking, message=message).model_dump()


@mcp.tool
async def enrich_contact(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Enrich a contact with Apollo data.

    Fetches additional info like email, phone, LinkedIn, employment history.
    Uses Apollo credits. Works best when contact has apollo_id, email, or name+company.

    Args:
        contact_id: UUID of the contact to enrich

    Returns:
        Enriched contact with email, phone, LinkedIn, etc.
    """
    user_id = get_user_id(ctx)
    contact = await company_manager.enrich_contact(contact_id, user_id)

    # Get company name for the response
    company = await company_manager.get(contact.company_id)
    company_name = company.name if company else "Unknown Company"

    return ContactDetail.from_contact(contact, company_name).model_dump()


@mcp.tool
async def get_company_contacts(
    company_id: str,
    title_filter: Optional[str] = None,
    limit: int = 100,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get all discovered contacts at a company.

    Returns contacts from Apollo enrichment or manual entry.
    These are the people you can track for outreach.

    IMPORTANT - Check the count in the response:
    - If count=0, call discover_contacts to find contacts via Apollo
    - If contacts exist, do NOT call discover_contacts

    Args:
        company_id: UUID of the company
        title_filter: Filter by job title keyword (optional)
        limit: Max number to return (default 100)

    Returns:
        contacts: List of contacts with name, title, email, LinkedIn, etc.
        count: Number of contacts found
    """
    # Get company name for the response
    company = await company_manager.get(company_id)
    company_name = company.name if company else "Unknown Company"

    contacts = await company_manager.get_contacts(
        company_id=company_id,
        title_filter=title_filter,
        limit=limit,
    )
    summaries = [ContactSummary.from_contact(c, company_name).model_dump() for c in contacts]
    return {"contacts": summaries, "count": len(contacts)}


@mcp.tool
async def discover_contacts(
    company_id: str,
    title_keywords: Optional[List[str]] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Trigger contact discovery for a company via Apollo.

    IMPORTANT - Only call this tool when:
    - get_company_contacts returned count=0 (no contacts exist)

    Do NOT call if contacts already exist - Apollo searches consume API credits.

    Searches Apollo for people at the company. Optionally filter by title keywords.

    TITLE FILTERS - Apply based on user's target role to find relevant contacts:
    - Use broad department keywords (Apollo matches partial strings)
    - Example: Engineer seeking role → ["engineering", "software", "cto", "vp engineering"]
    - Example: Product manager → ["product", "pm", "cpo"]
    - No filter = broad mix of contacts

    Args:
        company_id: UUID of the company to discover contacts for
        title_keywords: Optional list of title keywords to filter by department/role

    Returns:
        Operation status (queued/pending/processing/complete/failed)
    """
    status = await company_manager.trigger_contact_search(
        company_id=company_id,
        title_keywords=title_keywords,
    )
    return status.model_dump()
