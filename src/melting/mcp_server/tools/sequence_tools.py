"""
MCP Tools for Sequence Operations

Tools for managing outreach sequences and contact enrollment.
"""

from typing import List

from fastmcp import Context
from fastmcp.server.dependencies import CurrentContext

from melting.core.contact_relationship_manager import contact_relationship_manager
from melting.core.sequence_manager import sequence_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_user_id
from melting.mcp_server.models.sequence_responses import (
    EnrollmentResult,
    EnrollmentSummary,
    SequenceDetail,
)


@mcp.tool
async def get_sequence(
    company_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get the outreach sequence for a company.

    Sequences are company-scoped (one per company). They define the email steps
    and timing for automated outreach campaigns.

    Args:
        company_id: UUID of the company

    Returns:
        Sequence details with steps, status, and enrolled contact count.
        Returns null if no sequence exists for this company.
    """
    user_id = get_user_id(ctx)
    sequence = await sequence_manager.get_sequence(user_id, company_id)
    if not sequence:
        return {"sequence": None, "message": "No sequence exists for this company"}
    return SequenceDetail.from_sequence_response(sequence).model_dump()


@mcp.tool
async def create_sequence(
    company_id: str,
    name: str,
    steps: List[dict],
    status: str = "draft",
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Create an outreach sequence for a company.

    Sequences define the email steps and timing for automated outreach.
    Each step links to a template that gets auto-generated from defaults.

    Args:
        company_id: UUID of the company
        name: Sequence name (e.g., "Engineering Outreach")
        steps: List of step configs, each with:
            - step_number: 1, 2, 3, etc.
            - delay_days: Days to wait before this step (0 for step 1)
            - description: Optional step description
        status: draft (default), active, or paused

    Example steps:
        [
            {"step_number": 1, "delay_days": 0, "description": "Initial outreach"},
            {"step_number": 2, "delay_days": 3, "description": "First follow-up"},
            {"step_number": 3, "delay_days": 5, "description": "Final follow-up"}
        ]

    Returns:
        Created sequence with ID, steps, and linked templates
    """
    user_id = get_user_id(ctx)
    sequence = await sequence_manager.create_sequence(
        user_id=user_id,
        company_id=company_id,
        name=name,
        steps=steps,
        status=status,
    )
    return SequenceDetail.from_sequence_response(sequence).model_dump()


@mcp.tool
async def get_sequence_by_id(
    sequence_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get a sequence by its ID.

    Args:
        sequence_id: UUID of the sequence

    Returns:
        Sequence details with steps, status, and enrolled contact count.
    """
    user_id = get_user_id(ctx)
    sequence = await sequence_manager.get_sequence_by_id(sequence_id, user_id)
    if not sequence:
        return {"error": "Sequence not found"}
    return SequenceDetail.from_sequence_response(sequence).model_dump()


@mcp.tool
async def get_enrolled_contacts(
    sequence_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get all contacts enrolled in a sequence.

    Args:
        sequence_id: UUID of the sequence

    Returns:
        List of enrolled contacts with their enrollment status and step
    """
    user_id = get_user_id(ctx)
    contacts = await sequence_manager.get_enrolled_contacts(sequence_id, user_id)
    summaries = [EnrollmentSummary.from_enrolled_dict(c).model_dump() for c in contacts]
    return {"contacts": summaries, "count": len(contacts)}


@mcp.tool
async def enroll_contact(
    contact_id: str,
    sequence_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Enroll a contact in an outreach sequence.

    Auto-generates the first draft email from the sequence's step 1 template.
    The contact must be tracked and have an email address.

    Args:
        contact_id: UUID of the contact to enroll
        sequence_id: UUID of the sequence

    Returns:
        Updated tracking record showing enrollment status (draft_pending)
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.enroll_contact(
        user_id=user_id,
        contact_id=contact_id,
        sequence_id=sequence_id,
    )
    return EnrollmentResult.from_tracking_response(
        result, message="Contact enrolled in sequence"
    ).model_dump()


@mcp.tool
async def unenroll_contact(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Remove a contact from their sequence.

    Deletes any pending draft and clears enrollment. Does not change temperature.

    Args:
        contact_id: UUID of the contact to unenroll

    Returns:
        Updated tracking record
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.unenroll_contact(user_id, contact_id)
    return EnrollmentResult.from_tracking_response(
        result, message="Contact unenrolled from sequence"
    ).model_dump()


@mcp.tool
async def pause_enrollment(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Pause a contact's sequence enrollment.

    The contact stays enrolled but no further steps will be processed until resumed.

    Args:
        contact_id: UUID of the contact to pause

    Returns:
        Updated tracking record showing paused status
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.pause_enrollment(user_id, contact_id)
    return EnrollmentResult.from_tracking_response(
        result, message="Enrollment paused"
    ).model_dump()


@mcp.tool
async def resume_enrollment(
    contact_id: str,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Resume a paused contact's sequence enrollment.

    Args:
        contact_id: UUID of the contact to resume

    Returns:
        Updated tracking record showing resumed status
    """
    user_id = get_user_id(ctx)
    result = await contact_relationship_manager.resume_enrollment(user_id, contact_id)
    return EnrollmentResult.from_tracking_response(
        result, message="Enrollment resumed"
    ).model_dump()
