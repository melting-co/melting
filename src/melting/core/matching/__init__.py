"""
Matching module for user<>entity scoring.

Provides scoring algorithms to match users with contacts, jobs, and companies
based on background, preferences, and relationship history.

Exports:
    - matching_manager: Singleton instance for contact scoring
    - get_matching_manager: Factory function for the manager
    - UserProfile, ContactMatch, MatchReason: Core data models
    - Function, Seniority: Enums for profile fields
"""

from .matching_manager import MatchingManager, get_matching_manager, matching_manager
from .models import (
    CompanyMatch,
    ContactMatch,
    Function,
    Goal,
    JobMatch,
    MatchReason,
    Passion,
    Seniority,
    Skill,
    UserProfile,
    Value,
)

__all__ = [
    # Manager
    "MatchingManager",
    "matching_manager",
    "get_matching_manager",
    # Models
    "UserProfile",
    "ContactMatch",
    "JobMatch",
    "CompanyMatch",
    "MatchReason",
    # Enums
    "Function",
    "Seniority",
    # Profile components
    "Skill",
    "Passion",
    "Goal",
    "Value",
]
