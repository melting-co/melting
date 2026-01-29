"""
MCP Tools for Sequence Operations

Tools for managing outreach sequences and contact enrollment.
"""

from typing import Annotated, List, Literal, Optional, Union

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.contact_relationship_manager import contact_relationship_manager
from melting.core.sequence_manager import sequence_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.sequence_responses import (
    EnrolledContactListResult,
    EnrollmentResult,
    EnrollmentSummary,
    SequenceDetail,
    SequenceErrorResult,
    SequenceNotFoundResult,
)

# Type aliases for common Literal types
SequenceStatus = Literal["draft", "active", "paused"]
EnrollmentAction = Literal["enroll", "unenroll", "pause", "resume"]


@mcp.tool
async def get_sequence(
    sequence_id: Annotated[Optional[str], Field(description="UUID of the sequence (use this OR company_id)")] = None,
    company_id: Annotated[Optional[str], Field(description="UUID of the company (use this OR sequence_id)")] = None,
    user_id: str = Depends(get_current_user_id),
) -> Union[SequenceDetail, SequenceNotFoundResult, SequenceErrorResult]:
    """
    Get an outreach sequence by ID or company.

    Sequences are company-scoped (one per company). They define the email steps
    and timing for automated outreach campaigns.
    """
    if sequence_id:
        sequence = await sequence_manager.get_sequence_by_id(sequence_id, user_id)
    elif company_id:
        sequence = await sequence_manager.get_sequence(user_id, company_id)
    else:
        return SequenceErrorResult(error="Must provide either sequence_id or company_id")

    if not sequence:
        return SequenceNotFoundResult(message="No sequence found")
    return SequenceDetail.from_sequence_response(sequence)


@mcp.tool
async def create_sequence(
    company_id: Annotated[str, Field(description="UUID of the company")],
    name: Annotated[str, Field(description="Sequence name (e.g., 'Engineering Outreach')")],
    steps: Annotated[List[dict], Field(description="List of step configs with step_number, delay_days, and optional description")],
    status: Annotated[SequenceStatus, Field(description="Sequence status: draft, active, paused")] = "draft",
    user_id: str = Depends(get_current_user_id),
) -> SequenceDetail:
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
    sequence = await sequence_manager.create_sequence(
        user_id=user_id,
        company_id=company_id,
        name=name,
        steps=steps,
        status=status,
    )
    return SequenceDetail.from_sequence_response(sequence)


@mcp.tool
async def get_enrolled_contacts(
    sequence_id: Annotated[str, Field(description="UUID of the sequence")],
    user_id: str = Depends(get_current_user_id),
) -> EnrolledContactListResult:
    """Get all contacts enrolled in a sequence with their current step and enrollment status."""
    contacts = await sequence_manager.get_enrolled_contacts(sequence_id, user_id)
    summaries = [EnrollmentSummary.from_enrolled_dict(c) for c in contacts]
    return EnrolledContactListResult(contacts=summaries, count=len(contacts))


@mcp.tool
async def update_enrollment(
    contact_id: Annotated[str, Field(description="UUID of the contact")],
    action: Annotated[EnrollmentAction, Field(description="Operation: enroll, unenroll, pause, resume")],
    sequence_id: Annotated[Optional[str], Field(description="UUID of sequence (required for enroll action)")] = None,
    user_id: str = Depends(get_current_user_id),
) -> Union[EnrollmentResult, SequenceErrorResult]:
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
            return SequenceErrorResult(error="sequence_id required for enroll action")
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
        return SequenceErrorResult(error=f"Invalid action: {action}. Use enroll, unenroll, pause, or resume")

    return EnrollmentResult.from_tracking_response(result, message=message)
