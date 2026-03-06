"""
Base types for ATS modules.

AtsMatch is returned by detect() functions when a URL matches an ATS pattern.
AtsClient is the protocol that all ATS client classes implement.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Protocol


INVALID_SLUGS = frozenset([
    "users", "login", "sign-in", "signin", "signup", "sign-up",
    "embed", "auth", "oauth", "sso", "account", "settings",
    "api", "admin", "help", "support", "contact", "about",
    "privacy", "privacy-policy", "terms", "legal", "cookies",
])


def is_valid_slug(slug: str) -> bool:
    """Check if slug is a valid company identifier (not a system page)."""
    return bool(slug) and slug.lower() not in INVALID_SLUGS


@dataclass
class AtsMatch:
    """Result of matching a URL to an ATS platform."""

    ats_type: str  # "ashby", "lever", "greenhouse", "yc", "dover", "wttj", "workday"
    slug: str  # company slug extracted from URL
    url: str  # canonical ATS URL


class AtsClient(Protocol):
    """Protocol for ATS HTTP clients."""

    async def fetch_jobs(self, url: str) -> Dict:
        """Fetch all jobs from this ATS. Returns {"jobs": [...], "total_jobs": N}."""
        ...

    async def fetch_job_content(self, url: str) -> Dict:
        """Fetch content of a single job posting."""
        ...

    def detect(self, url: str) -> Optional[AtsMatch]:
        """Check if URL matches this ATS pattern. Returns AtsMatch or None."""
        ...

    def normalize(self, jobs: List[dict], slug: str) -> List[dict]:
        """Convert ATS-specific job format to standard format."""
        ...

    async def close(self) -> None:
        """Close the HTTP client connection."""
        ...
