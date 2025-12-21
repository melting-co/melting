"""
Job Board Discovery Utility

Discovers job board URLs using pattern-based URL matching with HTTP validation.
Supports Greenhouse, Lever, and Ashby job boards.

This is a UTILITY (not a manager) because it's a helper function
used by company_manager, not a business logic orchestrator itself.
"""
import asyncio
import re
from typing import Dict, List, Optional, Tuple

import httpx

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger


def _generate_company_slugs(company_name: str, domain: Optional[str] = None) -> List[str]:
    """
    Generate possible company slugs from company name and optionally domain.

    Examples:
        "Circle So" -> ["circleso", "circle-so", "circle"]
        "LilaSciences" -> ["lilasciences", "lila-sciences", "lila"]
        "OpenAI" -> ["openai", "open-ai"]
        "Bluefish", domain="bluefishai.com" -> ["bluefish", "bluefishai", ...]

    Args:
        company_name: Company name
        domain: Optional company domain (e.g., "bluefishai.com")

    Returns:
        List of possible slugs, ordered by likelihood
    """
    # Normalize: lowercase, strip whitespace
    normalized = company_name.lower().strip()

    slugs = []

    # Slug 1: Remove all spaces and special chars (most common)
    # "Circle So" -> "circleso"
    clean = re.sub(r'[^a-z0-9]', '', normalized)
    if clean:
        slugs.append(clean)

    # Slug 2: Domain without TLD (if provided)
    # "bluefishai.com" -> "bluefishai"
    # This is often more accurate than company name for job boards
    if domain:
        domain_slug = domain.lower().strip()
        # Remove common TLDs
        domain_slug = re.sub(r'\.(com|io|ai|co|net|org)$', '', domain_slug)
        # Remove www prefix
        domain_slug = re.sub(r'^www\.', '', domain_slug)
        # Clean any remaining special chars
        domain_slug = re.sub(r'[^a-z0-9-]', '', domain_slug)
        if domain_slug and domain_slug not in slugs:
            slugs.append(domain_slug)

    # Slug 3: Replace spaces with hyphens
    # "Circle So" -> "circle-so"
    hyphenated = re.sub(r'\s+', '-', normalized)
    hyphenated = re.sub(r'[^a-z0-9-]', '', hyphenated)
    if hyphenated and hyphenated not in slugs:
        slugs.append(hyphenated)

    # Slug 4: First word only (for multi-word companies)
    # "Circle So" -> "circle"
    # "Lila Sciences" -> "lila"
    first_word = normalized.split()[0] if ' ' in normalized else None
    if first_word and len(first_word) > 2:  # Avoid single letters
        first_word_clean = re.sub(r'[^a-z0-9]', '', first_word)
        if first_word_clean and first_word_clean not in slugs:
            slugs.append(first_word_clean)

    # Slug 5: camelCase split with hyphen (for tech companies)
    # "LilaSciences" -> "lila-sciences"
    # Insert hyphen before capital letters, then lowercase
    camel_split = re.sub(r'([a-z])([A-Z])', r'\1-\2', company_name).lower()
    camel_split = re.sub(r'[^a-z0-9-]', '', camel_split)
    if camel_split and camel_split not in slugs:
        slugs.append(camel_split)

    return slugs


async def _validate_url_and_content(
    url: str,
    board_type: str,
    request_timeout: float = 5.0
) -> bool:
    """
    Validate URL exists AND has job listings (single request).

    Uses GET request to check both HTTP status and page content.
    For Ashby, also validates that the page has actual job data (not empty page).

    Args:
        url: URL to validate
        board_type: Type of job board ('greenhouse', 'lever', 'ashby')
        request_timeout: Request timeout in seconds

    Returns:
        True if URL is valid and has content, False otherwise

    Note: Returns False for expected HTTP errors (404, 410, etc.) and network issues.
          This is a best-effort check for pattern matching - failures are expected.
    """
    try:
        async with httpx.AsyncClient(timeout=request_timeout, follow_redirects=True) as client:
            # Use GET to fetch content (needed for validation)
            response = await client.get(url)

            # Check status code first
            # Only accept 200 OK for Greenhouse (403 means blocked/private board)
            # Accept 200, 301, 302 for Lever
            if board_type == "greenhouse":
                if response.status_code != 200:
                    app_logger.debug(f"Greenhouse URL validation failed for {url}: HTTP {response.status_code}")
                    return False
            else:
                # Lever and Ashby: Accept 200, 301, 302
                if response.status_code not in (200, 301, 302):
                    app_logger.debug(f"URL validation failed for {url}: HTTP {response.status_code}")
                    return False

            html = response.text

            # For Greenhouse: Verify page has job data structure
            if board_type == "greenhouse":
                # Greenhouse pages must have the __remixContext with job data
                if 'window.__remixContext' not in html:
                    app_logger.debug(f"Greenhouse page exists but has no job data structure: {url}")
                    return False
                return True

            # For Lever: HTTP status is sufficient (they return 404 for invalid pages)
            if board_type == "lever":
                return True

            # For Ashby: Check if page has actual job data
            # Invalid Ashby pages return 200 but have null jobBoard

            # Invalid page pattern: both jobBoard and posting are null
            if '"jobBoard":null' in html:
                app_logger.debug(f"Ashby page exists but has no job data: {url}")
                return False

            # Valid page should have jobPostings array
            # Additional check: look for jobPostings array
            if '"jobPostings":[]' in html or '"jobPostings":null' in html:
                app_logger.debug(f"Ashby page exists but jobPostings is empty: {url}")
                return False

            # Valid Ashby page with job data
            return True

    except httpx.HTTPStatusError as e:
        # Expected: 404, 410, etc. - URL doesn't exist
        if e.response.status_code in (404, 410, 451):
            app_logger.debug(f"URL validation failed for {url}: HTTP {e.response.status_code}")
            return False
        else:
            # Unexpected HTTP error (500, 503, etc.) - might be temporary
            # For job board discovery, treat as "URL might exist, can't confirm"
            app_logger.warning(f"Unexpected HTTP status for {url}: {e.response.status_code}")
            return False

    except (httpx.ConnectError, httpx.TimeoutException) as e:
        # Network issues - these are expected for pattern matching
        # Log at debug level since we're trying multiple patterns
        app_logger.debug(f"Network error validating {url}: {type(e).__name__}")
        return False

    except Exception as e:
        # Truly unexpected error - shouldn't happen but log it
        # For URL validation in pattern matching, we'll return False but log error
        app_logger.error(f"Unexpected error validating URL {url}: {e}")
        return False


async def _validate_url_with_metadata(
    url: str,
    board_type: str,
    slug_index: int
) -> Tuple[str, str, int, bool]:
    """
    Validate URL and return metadata for result processing.

    Args:
        url: URL to validate
        board_type: Type of job board
        slug_index: Index of slug (for prioritization)

    Returns:
        Tuple of (board_type, url, slug_index, is_valid)
    """
    is_valid = await _validate_url_and_content(url, board_type)
    return (board_type, url, slug_index, is_valid)


async def _discover_job_boards_by_pattern(company_name: str, domain: Optional[str] = None) -> Dict[str, Optional[str]]:
    """
    Discover job board URLs using pattern matching with parallel validation.

    Strategy:
    1. Generate possible company slugs from name and domain
    2. Build all possible URLs for all board types
    3. Validate all URLs in parallel
    4. Return first valid URL for each board type (prioritized by slug order)

    Args:
        company_name: Company name
        domain: Optional company domain (e.g., "bluefishai.com")

    Returns:
        Dict with discovered URLs (or None if not found):
        {
            'greenhouse_url': str or None,
            'lever_url': str or None,
            'ashby_url': str or None
        }
    """
    slugs = _generate_company_slugs(company_name, domain)
    app_logger.info(f"Trying pattern matching for {company_name} with slugs: {slugs}")

    result = {
        'greenhouse_url': None,
        'lever_url': None,
        'ashby_url': None
    }

    # Job board URL patterns
    patterns = {
        'greenhouse': [
            'https://job-boards.greenhouse.io/{}',
            'https://boards.greenhouse.io/{}'
        ],
        'lever': [
            'https://jobs.lever.co/{}'
        ],
        'ashby': [
            'https://jobs.ashbyhq.com/{}'
        ]
    }

    # Build all validation tasks
    tasks = []
    for board_type, url_patterns in patterns.items():
        for slug_index, slug in enumerate(slugs):
            for pattern in url_patterns:
                url = pattern.format(slug)
                tasks.append(_validate_url_with_metadata(url, board_type, slug_index))

    # Run all validations in parallel
    validation_results = await asyncio.gather(*tasks, return_exceptions=True)

    # Process results - pick first valid URL for each board type (by slug priority)
    # Group valid results by board type
    valid_by_board: Dict[str, List[Tuple[str, int]]] = {
        'greenhouse': [],
        'lever': [],
        'ashby': []
    }

    for res in validation_results:
        if isinstance(res, Exception):
            continue
        board_type, url, slug_index, is_valid = res
        if is_valid:
            valid_by_board[board_type].append((url, slug_index))

    # Select best URL for each board (lowest slug_index = highest priority)
    for board_type, valid_urls in valid_by_board.items():
        if valid_urls:
            # Sort by slug_index to prefer earlier slugs
            valid_urls.sort(key=lambda x: x[1])
            best_url = valid_urls[0][0]
            result[f'{board_type}_url'] = best_url
            app_logger.info(f"Pattern match found for {company_name}: {best_url}")
        else:
            app_logger.debug(f"No {board_type} URL found via pattern matching for {company_name}")

    return result


async def _persist_job_board_urls(company_id: str, urls: Dict[str, Optional[str]]) -> None:
    """
    Persist discovered job board URLs to the company record.

    Args:
        company_id: Company ID
        urls: Dict with URL keys (greenhouse_url, lever_url, ashby_url)
    """
    from melting.core.dao.companies_dao import companies_dao

    job_board_urls = {}
    if urls.get("greenhouse_url"):
        job_board_urls["greenhouse"] = urls["greenhouse_url"]
    if urls.get("lever_url"):
        job_board_urls["lever"] = urls["lever_url"]
    if urls.get("ashby_url"):
        job_board_urls["ashby"] = urls["ashby_url"]

    if job_board_urls:
        await companies_dao.update_job_board_urls(company_id, job_board_urls)
        app_logger.info(f"Persisted job board URLs for company {company_id}: {list(job_board_urls.keys())}")


async def discover_job_boards(
    company_name: str,
    company_id: str,
    domain: Optional[str] = None,
) -> Dict[str, any]:
    """
    Discover job board URLs using pattern matching and persist to database.

    Uses pattern-based matching with HTTP validation to find Greenhouse,
    Lever, and Ashby job board URLs.

    Args:
        company_name: Company name
        company_id: Company ID - discovered URLs will be persisted to this company
        domain: Optional company domain (e.g., "bluefishai.com") - helps generate better slugs

    Returns:
        {
            "urls": {
                "greenhouse_url": str or None,
                "lever_url": str or None,
                "ashby_url": str or None,
            },
            "source": "pattern_matching|none",
        }

    Raises:
        ValidationException: If company_name or company_id is invalid
    """
    if not company_name or not company_name.strip():
        raise ValidationException("Company name cannot be empty")

    if len(company_name) > 500:
        raise ValidationException("Company name too long (max 500 characters)")

    if not company_id or not company_id.strip():
        raise ValidationException("Company ID is required")

    company_name = company_name.strip()

    result = {
        "urls": {
            "greenhouse_url": None,
            "lever_url": None,
            "ashby_url": None,
        },
        "source": None,
    }

    # Try pattern matching (fast, free)
    pattern_results = await _discover_job_boards_by_pattern(company_name, domain)

    found_any = any(pattern_results.values())

    if found_any:
        app_logger.info(f"Pattern matching succeeded for {company_name}")
        result["urls"].update(pattern_results)
        result["source"] = "pattern_matching"
        await _persist_job_board_urls(company_id, result["urls"])
        return result

    # No results found
    app_logger.debug(f"No job boards found for {company_name} via pattern matching")
    result["source"] = "none"
    return result
