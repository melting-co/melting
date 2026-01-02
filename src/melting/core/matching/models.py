"""
Match score models and UserProfile schema for user<>entity scoring.

Contains:
- UserProfile: Structured profile for matching (stored in users.profile JSONB)
- Enums: Function, Seniority for profile fields
- Profile components: Skill, Passion, Goal, Value
- Match results: ContactMatch, JobMatch, CompanyMatch, MatchReason
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field

# =============================================================================
# ENUMS
# =============================================================================


class Seniority(str, Enum):
    """Seniority levels for user profiles."""

    ENTRY = "entry"
    MID = "mid"
    SENIOR = "senior"
    STAFF = "staff"
    PRINCIPAL = "principal"
    MANAGER = "manager"
    DIRECTOR = "director"
    VP = "vp"
    C_LEVEL = "c_level"


class Function(str, Enum):
    """Job functions for user profiles."""

    ENGINEERING = "engineering"
    PRODUCT = "product"
    DESIGN = "design"
    DATA = "data"
    MARKETING = "marketing"
    SALES = "sales"
    OPERATIONS = "operations"
    FINANCE = "finance"
    LEGAL = "legal"
    HR = "hr"
    OTHER = "other"


# =============================================================================
# PROFILE COMPONENTS
# =============================================================================


class Skill(BaseModel):
    """A skill with context and proficiency."""

    name: str  # "Python", "System Design", "Team Leadership"
    proficiency: str  # "expert", "advanced", "intermediate", "learning"
    years: Optional[int] = None  # Years using this skill
    description: str  # User-editable description of their experience
    # e.g., "Built distributed systems handling 10M+ requests/day at Stripe"


class Passion(BaseModel):
    """Something the user is obsessed with / deeply invested in."""

    topic: str  # "AI Agents", "Developer Tooling", "Distributed Systems"
    description: str  # Why they care, what they're building/exploring
    # e.g., "Obsessed with building agentic systems - currently using Claude Code
    #        with custom hooks, skills, and MCPs to automate my entire dev workflow"


class Goal(BaseModel):
    """A career or professional goal."""

    goal: str  # Short goal statement
    timeframe: Optional[str] = None  # "short_term", "mid_term", "long_term"
    description: Optional[str] = None  # More context on why/how


class Value(BaseModel):
    """A core value that matters to the user in their work."""

    value: str  # "Autonomy", "Impact", "Learning"
    description: str  # What this means to them
    # e.g., "I need to work somewhere that gives me ownership over technical
    #        decisions and trusts me to figure things out"


# =============================================================================
# USER PROFILE
# =============================================================================


class UserProfile(BaseModel):
    """
    Structured profile generated from resume + preferences.
    Used for matching to companies, contacts, and jobs.

    Some fields are LLM-generated, others are user-defined.
    User can edit any field after generation.
    """

    # === Professional Summary (LLM-generated, user-editable) ===
    summary: str = Field(
        description="Comprehensive professional narrative. 2-3 paragraphs covering "
        "background, expertise, what makes them unique, and what they're looking for. "
        "Written in first person. Used as context for LLM-powered features."
    )

    # === Role Identity (LLM-extracted from resume) ===
    function: Function  # Primary function
    secondary_functions: List[Function] = []  # Cross-functional experience
    seniority: Seniority  # Current/target seniority
    current_title: Optional[str] = None  # Most recent title
    target_titles: List[str] = []  # Specific titles they want

    # === Experience (LLM-extracted) ===
    years_experience: int  # Total years
    years_in_function: int  # Years in primary function
    industries: List[str] = []  # Industries worked in

    # === Skills (LLM-extracted, user-editable) ===
    skills: List[Skill] = []  # Skills with descriptions

    # === User-Defined: Goals ===
    goals: List[Goal] = []
    # e.g., "Transition from IC to engineering manager"
    #       "Join an early-stage startup as a founding engineer"
    #       "Work on AI/ML infrastructure at scale"

    # === User-Defined: Values ===
    values: List[Value] = []
    # e.g., "Autonomy" - "I thrive when given ownership and trust"
    #       "Impact" - "I want my work to directly affect users"
    #       "Learning" - "Continuous growth is non-negotiable"

    # === User-Defined: Passions/Obsessions ===
    passions: List[Passion] = []
    # e.g., topic: "AI Agents & Developer Tooling"
    #       description: "Obsessed with Claude Code - building custom hooks,
    #                     skills, and MCP integrations. Spending nights
    #                     creating agentic systems that automate complex workflows."

    # === Company Preferences (user-defined) ===
    preferred_stages: List[str] = []  # "seed", "series_a", "series_b", "growth", "public"
    preferred_sizes: List[str] = []  # "1-10", "11-50", "51-200", "201-1000", "1000+"
    preferred_industries: List[str] = []  # Industries they want to work in

    # === Job Preferences (user-defined) ===
    min_salary: Optional[int] = None
    remote_preference: Optional[str] = None  # "remote", "hybrid", "onsite", "flexible"
    locations: List[str] = []  # Preferred locations if not fully remote

    # === Metadata ===
    generated_at: Optional[str] = None  # ISO timestamp of last generation
    last_edited_at: Optional[str] = None  # ISO timestamp of last user edit

    def has_profile(self) -> bool:
        """Check if profile has been generated."""
        return self.generated_at is not None


# =============================================================================
# MATCH RESULTS
# =============================================================================


@dataclass
class MatchReason:
    """A single reason explaining part of the match score."""

    icon: str  # "🎯", "🔗", "🤖"
    category: str  # "role", "passion", "llm_insight"
    text: str  # Human-readable explanation


@dataclass
class ContactMatch:
    """Score breakdown for user<>contact match."""

    total: float  # 0.0 - 1.0
    reasons: List[MatchReason] = field(default_factory=list)

    # Per-dimension scores (for analytics/debugging)
    role_score: Optional[float] = None
    background_score: Optional[float] = None
    relationship_score: Optional[float] = None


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
