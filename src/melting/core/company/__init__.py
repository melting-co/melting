"""
Company module - hub for all per-company operations.

Provides:
- Company CRUD operations
- Job discovery and management
- Contact discovery and management
- Company enrichment (intel)
- User tracking (pipeline status, priority)
"""

from .company_manager import CompanyManager, company_manager, get_company_manager

__all__ = [
    "CompanyManager",
    "company_manager",
    "get_company_manager",
]
