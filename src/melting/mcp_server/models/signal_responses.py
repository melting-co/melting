"""
MCP Response Models for Signal Tools

Result models for signal/market intelligence queries.

These models serve dual purposes:
1. Structure responses for type safety
2. Generate return schemas visible to the LLM agent via FastMCP
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class SignalListResult(BaseModel):
    """Result of querying signals."""

    signals: List[Dict[str, Any]]
    count: int


class HotCompanyListResult(BaseModel):
    """Result of getting hot companies ranked by signal activity."""

    companies: List[Dict[str, Any]]
    count: int


class PendingSignalCreatedResult(BaseModel):
    """Returned when pending signal is created."""

    created: bool = True
    pending_signal_id: str
    company_name: str
    source: str


class PendingSignalDuplicateResult(BaseModel):
    """Returned when pending signal already exists."""

    created: bool = False
    reason: str = "duplicate"
    existing_source_url: str


class PendingSignalListResult(BaseModel):
    """Result of listing pending signals."""

    pending_signals: List[Dict[str, Any]]
    count: int


class ResolveResult(BaseModel):
    """Result of resolving a pending signal."""

    resolved: bool
    signal_id: Optional[str] = None
    pending_signal_id: str
    company_id: str
    promoted: bool = False


class SignalCreatedResult(BaseModel):
    """Returned when signal is successfully created."""

    created: bool = True
    signal_id: str
    company_id: str
    source: str
    title: str


class SignalDuplicateResult(BaseModel):
    """Returned when signal already exists (duplicate)."""

    created: bool = False
    reason: str = "duplicate"
    existing_source_url: str
