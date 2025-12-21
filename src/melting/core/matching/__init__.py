"""
Matching module for user<>entity scoring.

Provides scoring algorithms to match users with contacts, jobs, and companies
based on background, preferences, and relationship history.
"""

from .matching_manager import MatchingManager, get_matching_manager, matching_manager
from .models import CompanyMatch, ContactMatch, JobMatch

__all__ = [
    "MatchingManager",
    "matching_manager",
    "get_matching_manager",
    "ContactMatch",
    "JobMatch",
    "CompanyMatch",
]
