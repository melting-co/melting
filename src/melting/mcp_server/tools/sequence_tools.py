"""
MCP Tools for Sequence Operations

Tools for managing outreach sequences and contact enrollment.
"""

from typing import List, Optional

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
    sequence_id: Optional[str] = None,
    company_id: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Get an outreach sequence by ID or company.

    Sequences are company-scoped (one per company). They define the email steps
    and timing for automated outreach campaigns.

    Args:
        sequence_id: UUID of the sequence (use this OR company_id)
        company_id: UUID of the company (use this OR sequence_id)

    Returns:
        Sequence details with steps, status, and enrolled contact count.
        Returns null if no sequence exists.
    """
    user_id = get_user_id(ctx)

    if sequence_id:
        sequence = await sequence_manager.get_sequence_by_id(sequence_id, user_id)
    elif company_id:
        sequence = await sequence_manager.get_sequence(user_id, company_id)
    else:
        return {"error": "Must provide either sequence_id or company_id"}

    if not sequence:
        return {"sequence": None, "message": "No sequence found"}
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
async def update_enrollment(
    contact_id: str,
    action: str,
    sequence_id: Optional[str] = None,
    ctx: Context = CurrentContext(),  # noqa: B008
) -> dict:
    """
    Enroll, unenroll, pause, or resume a contact in a sequence.

    Actions:
    - enroll: Add contact to sequence (requires sequence_id). Generates first draft.
    - unenroll: Remove from sequence, delete pending drafts
    - pause: Stop processing steps (stays enrolled)
    - resume: Continue processing paused enrollment

    Args:
        contact_id: UUID of the contact
        action: One of: enroll, unenroll, pause, resume
        sequence_id: Required for "enroll" action only

    Returns:
        Updated tracking record with enrollment status
    """
    user_id = get_user_id(ctx)

    if action == "enroll":
        if not sequence_id:
            return {"error": "sequence_id required for enroll action"}
        result = await contact_relationship_manager.enroll_contact(
            user_id=user_id,
            contact_id=contact_id,
            sequence_id=sequence_id,
        )
        message = "Contact enrolled in sequence"
    elif action == "unenroll":
        result = await contact_relationship_manager.unenroll_contact(user_id, contact_id)
        message = "Contact unenrolled from sequence"
    elif action == "pause":
        result = await contact_relationship_manager.pause_enrollment(user_id, contact_id)
        message = "Enrollment paused"
    elif action == "resume":
        result = await contact_relationship_manager.resume_enrollment(user_id, contact_id)
        message = "Enrollment resumed"
    else:
        return {"error": f"Invalid action: {action}. Use enroll, unenroll, pause, or resume"}

    return EnrollmentResult.from_tracking_response(result, message=message).model_dump()
