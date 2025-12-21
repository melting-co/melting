"""
Company module - hub for all per-company operations.

Provides:
- Company CRUD operations
- Job discovery and management
- Contact discovery and management
- Company enrichment (intel)
- User tracking (pipeline status, priority)
- Job board URL discovery (helper)
"""

from .company_manager import CompanyManager, company_manager, get_company_manager
from .job_board_discovery import discover_job_boards

__all__ = [
    "CompanyManager",
    "company_manager",
    "get_company_manager",
    "discover_job_boards",
]
