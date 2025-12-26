"""
Job Board Router

Detects job board type from URL and routes to appropriate API client.
Used by background_worker to determine if a URL is a known job board
(Ashby, Lever, Greenhouse) that can be fetched via API without browser.
"""

from typing import Optional, Tuple
from urllib.parse import parse_qs, urlparse


def detect_job_board(url: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Detect if URL is a known job board and extract company slug.

    Args:
        url: Career page URL to check

    Returns:
        (job_board_type, company_slug) or (None, None) if not a job board

    Examples:
        "https://jobs.ashbyhq.com/stripe" -> ("ashby", "stripe")
        "https://jobs.lever.co/notion" -> ("lever", "notion")
        "https://boards.greenhouse.io/figma" -> ("greenhouse", "figma")
        "https://job-boards.greenhouse.io/figma" -> ("greenhouse", "figma")
        "https://job-boards.greenhouse.io/embed/job_board?for=chronograph" -> ("greenhouse", "chronograph")
        "https://stripe.com/jobs" -> (None, None)
    """
    if not url:
        return (None, None)

    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.strip("/")

    # Extract first path segment as slug
    slug = path.split("/")[0] if path else None

    # Ashby: jobs.ashbyhq.com/{slug}
    if "ashbyhq.com" in host:
        if not slug:
            return (None, None)
        return ("ashby", slug)

    # Lever: jobs.lever.co/{slug}
    if "lever.co" in host:
        if not slug:
            return (None, None)
        return ("lever", slug)

    # Greenhouse: multiple URL formats
    # - Standard: boards.greenhouse.io/{slug} or job-boards.greenhouse.io/{slug}
    # - Embed: job-boards.greenhouse.io/embed/job_board?for={slug}
    if "greenhouse.io" in host:
        # Check for embed URL format: /embed/job_board?for={slug}
        if slug == "embed":
            params = parse_qs(parsed.query)
            if "for" in params and params["for"]:
                return ("greenhouse", params["for"][0])
            return (None, None)
        # Standard URL format: /{slug}
        if slug:
            return ("greenhouse", slug)
        return (None, None)

    # Y Combinator: ycombinator.com/companies/{slug}/jobs
    # Also: workatastartup.com/companies/{slug}/jobs (same data)
    if "ycombinator.com" in host or "workatastartup.com" in host:
        path_parts = path.split("/")
        # Path format: companies/{slug}/jobs
        if len(path_parts) >= 2 and path_parts[0] == "companies":
            return ("yc", path_parts[1])
        return (None, None)

    # Dover: app.dover.com/jobs/{slug} or app.dover.com/apply/{slug}
    if "dover.com" in host:
        path_parts = path.split("/")
        # Path format: jobs/{slug} or apply/{slug}
        if len(path_parts) >= 2 and path_parts[0] in ("jobs", "apply"):
            return ("dover", path_parts[1])
        return (None, None)

    return (None, None)


def build_job_board_url(job_board: str, slug: str) -> str:
    """
    Build the canonical job board URL for a given board type and slug.

    Args:
        job_board: Job board type ("ashby", "lever", "greenhouse")
        slug: Company slug

    Returns:
        Full job board URL

    Raises:
        ValueError: If job_board type is unknown
    """
    if job_board == "ashby":
        return f"https://jobs.ashbyhq.com/{slug}"
    elif job_board == "lever":
        return f"https://jobs.lever.co/{slug}"
    elif job_board == "greenhouse":
        return f"https://job-boards.greenhouse.io/{slug}"
    elif job_board == "yc":
        return f"https://www.ycombinator.com/companies/{slug}/jobs"
    elif job_board == "dover":
        return f"https://app.dover.com/jobs/{slug}"
    else:
        raise ValueError(f"Unknown job board type: {job_board}")
