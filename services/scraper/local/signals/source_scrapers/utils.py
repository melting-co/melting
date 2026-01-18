"""
Utility functions for BuiltIn signal scraper.
"""

import re
from datetime import datetime, date
from typing import Optional
from urllib.parse import urlparse


def extract_domain(url: str) -> Optional[str]:
    """
    Extract clean domain from a URL.

    Strips protocol, www prefix, and UTM/tracking parameters.

    Examples:
        https://www.rain.xyz?utm_source=BuiltIn -> rain.xyz
        http://example.com/path -> example.com
        https://sub.domain.com -> sub.domain.com
    """
    if not url:
        return None

    try:
        # Strip any query parameters first
        if "?" in url:
            url = url.split("?")[0]

        # Parse the URL
        parsed = urlparse(url)

        # Get the hostname
        domain = parsed.netloc or parsed.path.split("/")[0]

        # Strip www. prefix
        if domain.startswith("www."):
            domain = domain[4:]

        # Validate it looks like a domain
        if "." in domain and len(domain) > 3:
            return domain.lower()

        return None
    except Exception:
        return None


def parse_builtin_date(date_text: str) -> Optional[str]:
    """
    Parse BuiltIn date formats to ISO date string.

    Handles formats like:
        - "Published on January 12, 2026"
        - "Updated on January 12, 2026"
        - "January 12, 2026"
        - "Jan 12, 2026"

    Returns:
        ISO format date string (YYYY-MM-DD) or None if parsing fails.
    """
    if not date_text:
        return None

    # Remove "Published on" or "Updated on" prefixes
    text = date_text.strip()
    for prefix in ["Published on", "Updated on", "Posted on", "Published", "Updated", "Posted"]:
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):].strip()

    # Try various date formats
    formats = [
        "%B %d, %Y",  # January 12, 2026
        "%b %d, %Y",  # Jan 12, 2026
        "%B %d %Y",   # January 12 2026
        "%b %d %Y",   # Jan 12 2026
        "%Y-%m-%d",   # 2026-01-12
        "%m/%d/%Y",   # 01/12/2026
    ]

    for fmt in formats:
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue

    # Try to extract date pattern with regex
    date_patterns = [
        (r"(\w+)\s+(\d{1,2}),?\s+(\d{4})", "%B %d %Y"),  # Month DD, YYYY
        (r"(\d{1,2})/(\d{1,2})/(\d{4})", None),  # MM/DD/YYYY
    ]

    for pattern, fmt in date_patterns:
        match = re.search(pattern, text)
        if match:
            try:
                if fmt:
                    date_str = f"{match.group(1)} {match.group(2)} {match.group(3)}"
                    parsed = datetime.strptime(date_str, fmt)
                    return parsed.strftime("%Y-%m-%d")
            except ValueError:
                continue

    return None


def parse_funding_amount(text: str) -> Optional[str]:
    """
    Extract funding amount from text.

    Examples:
        "$250M Series C" -> "250M"
        "raised $37.5 million" -> "37.5M"
        "$1.5 billion" -> "1.5B"
        "$500,000" -> "500K"
    """
    if not text:
        return None

    text = text.lower()

    # Pattern: $X.XM or $XM
    match = re.search(r'\$(\d+(?:\.\d+)?)\s*([mbk])', text)
    if match:
        return f"{match.group(1)}{match.group(2).upper()}"

    # Pattern: $X million/billion
    match = re.search(r'\$(\d+(?:\.\d+)?)\s*(million|billion|thousand)', text)
    if match:
        amount = match.group(1)
        unit = match.group(2)
        suffix = {"million": "M", "billion": "B", "thousand": "K"}[unit]
        return f"{amount}{suffix}"

    # Pattern: just numbers with M/B/K (e.g., "250M")
    match = re.search(r'(\d+(?:\.\d+)?)\s*([mbk])\b', text)
    if match:
        return f"{match.group(1)}{match.group(2).upper()}"

    return None


def parse_funding_round(text: str) -> Optional[str]:
    """
    Extract funding round from text.

    Examples:
        "$250M Series C" -> "Series C"
        "Seed round" -> "Seed"
        "Series A funding" -> "Series A"
        "Pre-seed" -> "Pre-seed"
    """
    if not text:
        return None

    # Look for Series X
    match = re.search(r'(Series\s*[A-Z])', text, re.IGNORECASE)
    if match:
        return match.group(1).title().replace("Series ", "Series ")

    # Look for Seed/Pre-seed
    if re.search(r'pre-?seed', text, re.IGNORECASE):
        return "Pre-seed"
    if re.search(r'\bseed\b', text, re.IGNORECASE):
        return "Seed"

    return None


def parse_valuation(text: str) -> Optional[str]:
    """
    Extract valuation from text.

    Examples:
        "valued at $1.95 billion" -> "1.95B"
        "$500M valuation" -> "500M"
    """
    if not text:
        return None

    text = text.lower()

    # Look for "valued at" or "valuation of"
    match = re.search(r'(?:valued at|valuation of?)\s*\$?(\d+(?:\.\d+)?)\s*(billion|million|[bm])', text)
    if match:
        amount = match.group(1)
        unit = match.group(2)
        if unit in ("billion", "b"):
            return f"{amount}B"
        elif unit in ("million", "m"):
            return f"{amount}M"

    # Also look for "unicorn" to indicate $1B+ valuation
    if "unicorn" in text:
        # Try to find the actual amount nearby
        match = re.search(r'\$(\d+(?:\.\d+)?)\s*(billion|b)', text)
        if match:
            return f"{match.group(1)}B"

    return None


def is_within_days(date_str: str, days: int) -> bool:
    """
    Check if a date string is within N days of today.

    Args:
        date_str: ISO format date string (YYYY-MM-DD)
        days: Number of days to look back

    Returns:
        True if the date is within the specified number of days.
    """
    if not date_str:
        return True  # If no date, include it to be safe

    try:
        article_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        cutoff = date.today()
        days_diff = (cutoff - article_date).days
        return 0 <= days_diff <= days
    except ValueError:
        return True  # If can't parse, include it to be safe


def normalize_company_name(name: str) -> str:
    """
    Normalize company name for consistent matching.

    Strips extra whitespace, removes special characters used for formatting.
    """
    if not name:
        return ""

    # Strip whitespace
    name = name.strip()

    # Remove newlines and extra spaces
    name = " ".join(name.split())

    return name
