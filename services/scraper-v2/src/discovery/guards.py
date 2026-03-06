"""URL guards to prevent following individual job links instead of listings."""

import re
from urllib.parse import urlparse

# Patterns that indicate an individual job page, not a listings page
INDIVIDUAL_JOB_URL_PATTERNS = [
    # UUIDs (e.g., /jobs/48785e9b-b284-4db3-9686-258bc227a936)
    r"/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    # Long numeric IDs (e.g., /jobs/12345678)
    r"/\d{6,}",
    # Greenhouse job IDs (e.g., /jobs/1234567)
    r"/jobs?/\d+$",
    # Common individual job URL patterns
    r"/job-detail/",
    r"/job/[^/]+$",
    r"/position/[^/]+$",
    r"/opening/[^/]+$",
]

# URL patterns that indicate login/auth pages
LOGIN_URL_PATTERNS = [
    "/users/sign_in", "/users/login", "/signin", "/sign-in", "/login",
    "/auth/", "/oauth/", "/sso/", "my.greenhouse.io/users",
]


def is_individual_job_url(url: str) -> bool:
    """Check if URL points to individual job, not listings."""
    for pattern in INDIVIDUAL_JOB_URL_PATTERNS:
        if re.search(pattern, url, re.IGNORECASE):
            return True
    return False


def is_login_url(url: str) -> bool:
    """Check if URL is a login/auth page."""
    url_lower = url.lower()
    return any(pattern in url_lower for pattern in LOGIN_URL_PATTERNS)


def is_listings_page(url: str) -> bool:
    """Check if URL is already a job listings page."""
    path = urlparse(url).path.rstrip("/").lower()
    listings_patterns = [
        r"^/jobs$",
        r"^/careers$",
        r"^/careers/jobs$",
        r"^/openings$",
        r"^/[^/]+/jobs$",
    ]
    return any(re.match(p, path) for p in listings_patterns)


def should_skip_url(url: str) -> bool:
    """Check if URL should be skipped (individual job or login page)."""
    return is_individual_job_url(url) or is_login_url(url)
