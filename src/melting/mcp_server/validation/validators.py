"""Validation functions for LLM-generated content."""

import json
from typing import Any, Dict, List, Tuple

from melting.mcp_server.validation.limits import (
    MAX_NOTES_SIZE_BYTES,
    MAX_REPORT_SIZE_BYTES,
)
from melting.mcp_server.validation.schemas import RESEARCH_REPORT_SCHEMA


def _validate_byte_size(content_bytes: bytes, max_bytes: int) -> Tuple[bool, str]:
    """Check byte size against limit."""
    if len(content_bytes) > max_bytes:
        return False, f"Content exceeds maximum size of {max_bytes // 1024}KB"
    return True, ""


def validate_research_report(report: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate a research report against schema."""
    errors = []
    schema = RESEARCH_REPORT_SCHEMA

    # Check size
    content_bytes = json.dumps(report).encode("utf-8")
    valid, error = _validate_byte_size(content_bytes, MAX_REPORT_SIZE_BYTES)
    if not valid:
        errors.append(error)

    # Check required fields
    for field in schema["required"]:
        if field not in report:
            errors.append(f"Missing required field: {field}")
        elif not report[field]:
            errors.append(f"Required field is empty: {field}")

    # Check field types
    for field, expected_type in schema["field_types"].items():
        if field in report and report[field] is not None:
            if not isinstance(report[field], expected_type):
                errors.append(f"{field} must be a {expected_type.__name__}")

    return (len(errors) == 0, errors)


def validate_notes(notes: str) -> Tuple[bool, List[str]]:
    """Validate freeform notes (Phase 2). Just size check."""
    errors = []
    content_bytes = notes.encode("utf-8")
    valid, error = _validate_byte_size(content_bytes, MAX_NOTES_SIZE_BYTES)
    if not valid:
        errors.append(error)
    return (len(errors) == 0, errors)
