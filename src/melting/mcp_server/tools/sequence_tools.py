"""MCP Tools for Sequence Operations"""

from typing import Annotated, List, Literal, Optional

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.outreach.outreach_manager import outreach_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id

SequenceStatus = Literal["draft", "active", "paused"]
EnrollmentAction = Literal["enroll", "unenroll", "pause", "resume"]


@mcp.tool
async def get_sequence(
    sequence_id: Annotated[Optional[str], Field(description="UUID of the sequence (use this OR company_id)")] = None,
    company_id: Annotated[Optional[str], Field(description="UUID of the company (use this OR sequence_id)")] = None,
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """
    Get an outreach sequence by ID or company.

    Sequences are company-scoped (one per company). They define the email steps
    and timing for automated outreach campaigns.
    """
    if sequence_id:
        sequence = await outreach_manager.get_sequence_by_id(sequence_id, user_id)
    elif company_id:
        sequence = await outreach_manager.get_sequence(user_id, company_id)
    else:
        return {"error": "Must provide either sequence_id or company_id"}

    if not sequence:
        return {"sequence": None, "message": "No sequence found"}
    return sequence.model_dump()


@mcp.tool
async def create_sequence(
    company_id: Annotated[str, Field(description="UUID of the company")],
    name: Annotated[str, Field(description="Sequence name (e.g., 'Engineering Outreach')")],
    steps: Annotated[List[dict], Field(description="List of step configs with step_number, delay_days, and optional description")],
    status: Annotated[SequenceStatus, Field(description="Sequence status: draft, active, paused")] = "draft",
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """
    Create an outreach sequence for a company.

    WORKFLOW:
    1. Create sequence with steps (this tool)
    2. Enroll contacts using update_enrollment with action="enroll"
    3. Drafts are auto-generated for each enrolled contact
    4. Review/send drafts via get_outreach_inbox and send_email

    Each step auto-generates a template. Start with status="draft" to review
    before activating. Only one sequence per company.

    Example steps:
        [
            {"step_number": 1, "delay_days": 0, "description": "Initial outreach"},
            {"step_number": 2, "delay_days": 3, "description": "First follow-up"},
            {"step_number": 3, "delay_days": 5, "description": "Final follow-up"}
        ]
    """
    sequence = await outreach_manager.create_sequence(
        user_id=user_id,
        company_id=company_id,
        name=name,
        steps=steps,
        status=status,
    )
    return sequence.model_dump()


@mcp.tool
async def get_enrolled_contacts(
    sequence_id: Annotated[str, Field(description="UUID of the sequence")],
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """Get all contacts enrolled in a sequence with their current step and enrollment status."""
    contacts = await outreach_manager.get_enrolled_contacts(sequence_id, user_id)
    return {"contacts": contacts, "count": len(contacts)}


@mcp.tool
async def update_enrollment(
    contact_id: Annotated[str, Field(description="UUID of the contact")],
    action: Annotated[EnrollmentAction, Field(description="Operation: enroll, unenroll, pause, resume")],
    sequence_id: Annotated[Optional[str], Field(description="UUID of sequence (required for enroll action)")] = None,
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """
    Manage a contact's enrollment in a sequence.

    Use enroll to start outreach - this generates a draft for step 1 immediately.
    After enrolling, use get_outreach_inbox to review the draft, then send_email.

    Use pause when contact replies or you need to wait before next step.
    Use resume to continue a paused sequence.
    Use unenroll to remove contact entirely (deletes pending drafts).
    """
    if action == "enroll":
        if not sequence_id:
            return {"error": "sequence_id required for enroll action"}
        result = await outreach_manager.enroll_contact(
            user_id=user_id,
            contact_id=contact_id,
            sequence_id=sequence_id,
        )
        message = "Contact enrolled in sequence"
    elif action == "unenroll":
        result = await outreach_manager.unenroll_contact(user_id, contact_id)
        message = "Contact unenrolled from sequence"
    elif action == "pause":
        result = await outreach_manager.pause_enrollment(user_id, contact_id)
        message = "Enrollment paused"
    elif action == "resume":
        result = await outreach_manager.resume_enrollment(user_id, contact_id)
        message = "Enrollment resumed"
    else:
        return {"error": f"Invalid action: {action}. Use enroll, unenroll, pause, or resume"}

    return {**result.model_dump(), "message": message}
