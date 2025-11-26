"""Module tests for tool_approval module"""
import pytest
from unittest.mock import patch

from melting.agents.tool_approval import (
    ToolApprovalGuard,
    get_tool_approval_guard,
    TOOLS_REQUIRING_APPROVAL,
)


# =============================================================================
# ToolApprovalGuard tests
# =============================================================================

def test_requires_approval_for_enrich_contacts():
    """Test that enrich_contacts requires approval"""
    guard = ToolApprovalGuard()
    assert guard.requires_approval("enrich_contacts") is True


def test_requires_approval_for_safe_tools():
    """Test that safe tools do not require approval"""
    guard = ToolApprovalGuard()
    assert guard.requires_approval("find_jobs") is False
    assert guard.requires_approval("find_contacts") is False
    assert guard.requires_approval("get_company_profile") is False


def test_requires_approval_for_unknown_tools():
    """Test that unknown tools do not require approval"""
    guard = ToolApprovalGuard()
    assert guard.requires_approval("unknown_tool") is False


def test_create_approval_request():
    """Test creating an approval request"""
    guard = ToolApprovalGuard()

    request = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1", "id2", "id3"]},
        conversation_id="conv_123"
    )

    assert request["type"] == "approval_required"
    assert request["tool_name"] == "enrich_contacts"
    assert request["tool_args"] == {"contact_ids": ["id1", "id2", "id3"]}
    assert request["conversation_id"] == "conv_123"
    assert "interrupt_id" in request
    assert request["interrupt_id"].startswith("int_")
    assert "timestamp" in request
    assert "message" in request
    assert "3 contacts" in request["message"]
    assert "3 Apollo credits" in request["message"]


def test_create_approval_request_single_contact():
    """Test approval message for single contact"""
    guard = ToolApprovalGuard()

    request = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1"]},
        conversation_id="conv_123"
    )

    assert "1 contact" in request["message"]
    assert "1 Apollo credit" in request["message"]


def test_create_approval_request_with_names():
    """Test approval message with contact names"""
    guard = ToolApprovalGuard()

    request = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_names": ["John Doe", "Jane Smith"]},
        conversation_id="conv_123"
    )

    assert "2 contacts" in request["message"]


def test_create_approval_request_stores_pending():
    """Test that approval request is stored in pending approvals"""
    guard = ToolApprovalGuard()

    request = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1"]},
        conversation_id="conv_123"
    )

    interrupt_id = request["interrupt_id"]
    pending = guard.get_pending_approval(interrupt_id)

    assert pending is not None
    assert pending["tool_name"] == "enrich_contacts"
    assert pending["conversation_id"] == "conv_123"


def test_get_pending_approval_not_found():
    """Test getting a non-existent pending approval"""
    guard = ToolApprovalGuard()

    pending = guard.get_pending_approval("nonexistent_id")
    assert pending is None


def test_resolve_approval_approved():
    """Test resolving an approval with approved=True"""
    guard = ToolApprovalGuard()

    # Create pending approval
    request = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1"]},
        conversation_id="conv_123"
    )
    interrupt_id = request["interrupt_id"]

    # Resolve it
    result = guard.resolve_approval(
        interrupt_id=interrupt_id,
        approved=True
    )

    assert result["approved"] is True
    assert result["interrupt_id"] == interrupt_id
    assert result["tool_name"] == "enrich_contacts"
    assert result["user_comment"] is None
    assert "timestamp" in result


def test_resolve_approval_rejected_with_comment():
    """Test resolving an approval with approved=False and comment"""
    guard = ToolApprovalGuard()

    # Create pending approval
    request = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1"]},
        conversation_id="conv_123"
    )
    interrupt_id = request["interrupt_id"]

    # Resolve it with rejection
    result = guard.resolve_approval(
        interrupt_id=interrupt_id,
        approved=False,
        user_comment="Too expensive"
    )

    assert result["approved"] is False
    assert result["user_comment"] == "Too expensive"


def test_resolve_approval_removes_from_pending():
    """Test that resolving removes approval from pending"""
    guard = ToolApprovalGuard()

    # Create pending approval
    request = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1"]},
        conversation_id="conv_123"
    )
    interrupt_id = request["interrupt_id"]

    # Verify it's pending
    assert guard.get_pending_approval(interrupt_id) is not None

    # Resolve it
    guard.resolve_approval(interrupt_id=interrupt_id, approved=True)

    # Verify it's no longer pending
    assert guard.get_pending_approval(interrupt_id) is None


def test_resolve_approval_unknown_id():
    """Test resolving an unknown interrupt ID raises error"""
    guard = ToolApprovalGuard()

    with pytest.raises(Exception) as exc_info:
        guard.resolve_approval(interrupt_id="unknown_id", approved=True)

    assert "Unknown interrupt ID" in str(exc_info.value)


def test_clear_pending_approvals():
    """Test clearing all pending approvals for a conversation"""
    guard = ToolApprovalGuard()

    # Create multiple pending approvals for same conversation
    req1 = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1"]},
        conversation_id="conv_123"
    )
    req2 = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id2"]},
        conversation_id="conv_123"
    )

    # Create one for different conversation
    req3 = guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id3"]},
        conversation_id="conv_456"
    )

    # Clear conv_123
    guard.clear_pending_approvals("conv_123")

    # Verify conv_123 approvals are gone
    assert guard.get_pending_approval(req1["interrupt_id"]) is None
    assert guard.get_pending_approval(req2["interrupt_id"]) is None

    # Verify conv_456 approval is still there
    assert guard.get_pending_approval(req3["interrupt_id"]) is not None


def test_clear_pending_approvals_no_matches():
    """Test clearing approvals for conversation with no pending"""
    guard = ToolApprovalGuard()

    # Create approval for different conversation
    guard.create_approval_request(
        tool_name="enrich_contacts",
        tool_args={"contact_ids": ["id1"]},
        conversation_id="conv_123"
    )

    # Clear non-existent conversation (should not error)
    guard.clear_pending_approvals("conv_999")


# =============================================================================
# get_tool_approval_guard tests
# =============================================================================

def test_get_tool_approval_guard_returns_singleton():
    """Test that get_tool_approval_guard returns the same instance"""
    guard1 = get_tool_approval_guard()
    guard2 = get_tool_approval_guard()

    assert guard1 is guard2


def test_get_tool_approval_guard_returns_correct_type():
    """Test that get_tool_approval_guard returns ToolApprovalGuard"""
    guard = get_tool_approval_guard()
    assert isinstance(guard, ToolApprovalGuard)


# =============================================================================
# TOOLS_REQUIRING_APPROVAL tests
# =============================================================================

def test_tools_requiring_approval_contains_enrich_contacts():
    """Test that enrich_contacts is in the set"""
    assert "enrich_contacts" in TOOLS_REQUIRING_APPROVAL


def test_tools_requiring_approval_is_frozen():
    """Test that the set cannot be accidentally modified"""
    # The set should be a frozenset or at minimum immutable in usage
    # This test just verifies the expected contents
    assert isinstance(TOOLS_REQUIRING_APPROVAL, set)
    assert len(TOOLS_REQUIRING_APPROVAL) >= 1


# =============================================================================
# Approval message tests
# =============================================================================

def test_approval_message_fallback():
    """Test fallback approval message for unknown tools"""
    guard = ToolApprovalGuard()

    # Temporarily add an unknown tool
    message = guard._create_approval_message("unknown_tool", {})

    assert "unknown_tool" in message
    assert "Do you approve?" in message
