"""
Tool Approval Guard for Human-in-the-Loop Approval System

This module implements the approval guard for sensitive tools that require
human approval before execution. It integrates with LangGraph's interrupt
mechanism to pause execution and wait for user approval.
"""

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

import ulid

from melting.core.infrastructure.logging import app_logger

# Tools that require human approval before execution
# These tools have costs (credits) or irreversible effects
TOOLS_REQUIRING_APPROVAL: Set[str] = {
    "enrich_contacts",  # Costs 1 Apollo credit per contact
    "send_email",  # Sends email via Gmail - irreversible
}


class ToolApprovalGuard:
    """
    Guards tool execution by requiring human approval for sensitive operations.

    This class integrates with LangGraph's interrupt mechanism to pause agent
    execution when a tool requiring approval is called, allowing the UI to
    display an approval dialog and resume execution after user response.
    """

    def __init__(self):
        """Initialize the approval guard."""
        self._pending_approvals: Dict[str, Dict[str, Any]] = {}

    def requires_approval(self, tool_name: str) -> bool:
        """
        Check if a tool requires human approval before execution.

        Args:
            tool_name: Name of the tool to check

        Returns:
            True if the tool requires approval, False otherwise
        """
        requires = tool_name in TOOLS_REQUIRING_APPROVAL
        if requires:
            app_logger.info(f"Tool '{tool_name}' requires human approval")
        return requires

    def create_approval_request(
        self,
        tool_name: str,
        tool_args: Dict[str, Any],
        conversation_id: str
    ) -> Dict[str, Any]:
        """
        Create an approval request payload for a tool execution.

        This payload will be sent to the UI via SSE interrupt event,
        and the user's response will be used to resume execution.

        Args:
            tool_name: Name of the tool requiring approval
            tool_args: Arguments that will be passed to the tool
            conversation_id: ID of the conversation for tracking

        Returns:
            Approval request dictionary with interrupt_id, tool info, and message
        """
        # Generate unique interrupt ID for tracking
        interrupt_id = f"int_{ulid.new()}"

        # Create human-readable message based on tool type
        message = self._create_approval_message(tool_name, tool_args)

        # Create approval request payload
        approval_request = {
            "type": "approval_required",
            "interrupt_id": interrupt_id,
            "tool_name": tool_name,
            "tool_args": tool_args,
            "conversation_id": conversation_id,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Store pending approval for tracking
        self._pending_approvals[interrupt_id] = approval_request

        app_logger.info(
            f"Created approval request {interrupt_id} for tool '{tool_name}' "
            f"in conversation {conversation_id}"
        )

        return approval_request

    def _create_approval_message(self, tool_name: str, tool_args: Dict[str, Any]) -> str:
        """
        Create a human-readable approval message based on tool and arguments.

        Args:
            tool_name: Name of the tool
            tool_args: Tool arguments

        Returns:
            Human-readable message describing what the tool will do
        """
        if tool_name == "enrich_contacts":
            contact_ids = tool_args.get("contact_ids") or []  # noqa: ignore principle linter - schema allows None
            contact_names = tool_args.get("contact_names") or []  # noqa: ignore principle linter - schema allows None

            count = len(contact_ids) if contact_ids else len(contact_names) if contact_names else 0

            if count == 0:
                return "The agent wants to enrich contacts. This will use Apollo credits. Do you approve?"
            elif count == 1:
                return "The agent wants to enrich 1 contact. This will use 1 Apollo credit. Do you approve?"
            else:
                return f"The agent wants to enrich {count} contacts. This will use {count} Apollo credits. Do you approve?"

        if tool_name == "send_email":
            draft_id = tool_args["draft_id"]  # Required by SendEmailInput schema
            return (
                f"The agent wants to send an email (draft ID: {draft_id[:8]}...). "
                "This action cannot be undone. Do you approve?"
            )

        # Fallback for unknown tools
        return f"The agent wants to execute tool '{tool_name}'. Do you approve?"

    def get_pending_approval(self, interrupt_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a pending approval request by interrupt ID.

        Args:
            interrupt_id: The interrupt ID to look up

        Returns:
            The approval request if found, None otherwise
        """
        return self._pending_approvals.get(interrupt_id)

    def resolve_approval(
        self,
        interrupt_id: str,
        approved: bool,
        user_comment: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Resolve a pending approval request.

        Args:
            interrupt_id: The interrupt ID to resolve
            approved: Whether the user approved the action
            user_comment: Optional comment from the user

        Returns:
            Resolution result with approved status and metadata
        """
        from melting.core.exceptions import ValidationException

        approval_request = self._pending_approvals.pop(interrupt_id, None)

        if not approval_request:
            raise ValidationException(f"Unknown interrupt ID: {interrupt_id}")

        result = {
            "approved": approved,
            "interrupt_id": interrupt_id,
            "tool_name": approval_request["tool_name"],
            "user_comment": user_comment,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        status = "APPROVED" if approved else "REJECTED"
        app_logger.info(
            f"{status} Tool '{approval_request['tool_name']}' "
            f"(interrupt: {interrupt_id})"
        )

        return result

    def clear_pending_approvals(self, conversation_id: str) -> None:
        """
        Clear all pending approvals for a conversation.

        This should be called when a conversation is cancelled or reset.

        Args:
            conversation_id: The conversation ID to clear approvals for
        """
        to_remove = [
            interrupt_id
            for interrupt_id, req in self._pending_approvals.items()
            if req.get("conversation_id") == conversation_id
        ]

        for interrupt_id in to_remove:
            del self._pending_approvals[interrupt_id]
            app_logger.info(f"Cleared pending approval: {interrupt_id}")


# Global singleton instance
_tool_approval_guard = ToolApprovalGuard()


def get_tool_approval_guard() -> ToolApprovalGuard:
    """Get the global tool approval guard instance."""
    return _tool_approval_guard
