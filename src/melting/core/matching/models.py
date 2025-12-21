"""
Match score models for user<>entity scoring.

Dataclasses representing the breakdown of match scores between users
and various entities (contacts, jobs, companies).
"""

from dataclasses import dataclass


@dataclass
class ContactMatch:
    """Score breakdown for user<>contact match."""

    total: float
    role_score: float  # Recruiter, hiring manager, team member relevance
    background_score: float  # Shared college, location, previous companies
    relationship_score: float  # Message history, responses


@dataclass
class JobMatch:
    """Score breakdown for user<>job match."""

    total: float
    role_score: float  # Title/role alignment with user preferences
    location_score: float  # Location preference match (remote, city)
    skills_score: float  # Skills overlap between user and requirements
    salary_score: float  # Salary range alignment


@dataclass
class CompanyMatch:
    """Score breakdown for user<>company match."""

    total: float
    industry_score: float  # Industry preference alignment
    size_score: float  # Company size preference match
    location_score: float  # Headquarters location match
    tech_score: float  # Tech stack overlap with user skills
