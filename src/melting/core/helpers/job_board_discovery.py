"""
Job Board Discovery Utility

Discovers job board URLs using multi-tier strategy:
1. Try pattern-based URL matching with HTTP validation (fast, free)
2. Fallback to OpenAI web search (slow, expensive)

This is a UTILITY (not a manager) because it's a helper function
used by company_manager, not a business logic orchestrator itself.
"""
import re
from typing import Dict, List, Optional

import httpx

from melting.core.exceptions import ValidationException
from melting.core.infrastructure.logging import app_logger


def _generate_company_slugs(company_name: str) -> List[str]:
    """
    Generate possible company slugs from company name.

    Examples:
        "Circle So" -> ["circleso", "circle-so", "circle"]
        "LilaSciences" -> ["lilasciences", "lila-sciences", "lila"]
        "OpenAI" -> ["openai", "open-ai"]

    Args:
        company_name: Company name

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

    # Slug 2: Replace spaces with hyphens
    # "Circle So" -> "circle-so"
    hyphenated = re.sub(r'\s+', '-', normalized)
    hyphenated = re.sub(r'[^a-z0-9-]', '', hyphenated)
    if hyphenated and hyphenated != clean:
        slugs.append(hyphenated)

    # Slug 3: First word only (for multi-word companies)
    # "Circle So" -> "circle"
    # "Lila Sciences" -> "lila"
    first_word = normalized.split()[0] if ' ' in normalized else None
    if first_word and len(first_word) > 2:  # Avoid single letters
        first_word_clean = re.sub(r'[^a-z0-9]', '', first_word)
        if first_word_clean and first_word_clean not in slugs:
            slugs.append(first_word_clean)

    # Slug 4: camelCase split with hyphen (for tech companies)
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
            # Use GET to fetch content (needed for Ashby validation)
            response = await client.get(url)

            # Check status code first
            # Accept 200 OK, 301/302 redirects, 403 Forbidden (some sites block HEAD)
            if response.status_code not in (200, 301, 302, 403):
                app_logger.debug(f"URL validation failed for {url}: HTTP {response.status_code}")
                return False

            # For Greenhouse/Lever, HTTP status is sufficient
            # (they return 404 for invalid pages)
            if board_type != "ashby":
                return True

            # For Ashby: Check if page has actual job data
            # Invalid Ashby pages return 200 but have null jobBoard
            html = response.text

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


async def _discover_job_boards_by_pattern(company_name: str) -> Dict[str, Optional[str]]:
    """
    Discover job board URLs using pattern matching.

    Strategy:
    1. Generate possible company slugs
    2. Try each slug with common job board patterns
    3. Validate URLs exist and have job listings (single GET request)
    4. Return first valid URL for each board type

    Args:
        company_name: Company name

    Returns:
        Dict with discovered URLs (or None if not found):
        {
            'greenhouse_url': str or None,
            'lever_url': str or None,
            'ashby_url': str or None
        }
    """
    slugs = _generate_company_slugs(company_name)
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

    # Try each board type
    for board_type, url_patterns in patterns.items():
        found = False

        # Try each slug until we find a valid URL
        for slug in slugs:
            if found:
                break

            # Try each pattern for this board
            for pattern in url_patterns:
                url = pattern.format(slug)

                # Validate URL and content
                is_valid = await _validate_url_and_content(url, board_type)

                if is_valid:
                    app_logger.info(f"Pattern match found for {company_name}: {url}")
                    result[f'{board_type}_url'] = url
                    found = True
                    break

        if not found:
            app_logger.debug(f"No {board_type} URL found via pattern matching for {company_name}")

    return result


async def _persist_job_board_urls(company_id: str, urls: Dict[str, Optional[str]]) -> None:
    """
    Persist discovered job board URLs to the company record.

    Args:
        company_id: Company ID
        urls: Dict with URL keys (greenhouse_url, lever_url, etc.)
    """
    from melting.core.dao.companies_dao import companies_dao

    # Map from discovery result keys to database keys
    job_board_urls = {}
    if urls.get("greenhouse_url"):
        job_board_urls["greenhouse"] = urls["greenhouse_url"]
    if urls.get("lever_url"):
        job_board_urls["lever"] = urls["lever_url"]
    if urls.get("ashby_url"):
        job_board_urls["ashby"] = urls["ashby_url"]
    if urls.get("careers_page_url"):
        job_board_urls["careers_page"] = urls["careers_page_url"]

    if job_board_urls:
        await companies_dao.update_job_board_urls(company_id, job_board_urls)
        app_logger.info(f"Persisted job board URLs for company {company_id}: {list(job_board_urls.keys())}")


async def discover_job_boards(
    company_name: str,
    company_id: str,
    company_website: Optional[str] = None,
    use_openai_fallback: bool = True
) -> Dict[str, any]:
    """
    Discover job board URLs and persist to database.

    Strategy:
    1. Try pattern-based matching with HTTP validation (fast, free)
    2. If no results, fallback to OpenAI web search (slow, expensive)
    3. Persist discovered URLs to company record

    Args:
        company_name: Company name
        company_id: Company ID - discovered URLs will be persisted to this company
        company_website: Optional company website (helps OpenAI search)
        use_openai_fallback: If True, use OpenAI if pattern matching fails

    Returns:
        {
            "urls": {
                "greenhouse_url": str or None,
                "lever_url": str or None,
                "ashby_url": str or None,
                "careers_page_url": str or None
            },
            "source": "pattern_matching|openai|none",
            "api_calls_made": {
                "openai": True/False
            }
        }

    Raises:
        ValidationException: If company_name or company_id is invalid
    """
    # Validate input
    if not company_name or not company_name.strip():
        raise ValidationException("Company name cannot be empty")

    if len(company_name) > 500:
        raise ValidationException("Company name too long (max 500 characters)")

    if not company_id or not company_id.strip():
        raise ValidationException("Company ID is required")

    # Normalize company name
    company_name = company_name.strip()

    # Validate company_website if provided
    if company_website:
        company_website = company_website.strip()
        # Basic URL validation - should start with http:// or https://
        if not company_website.startswith(('http://', 'https://')):
            raise ValidationException(
                f"Invalid company website URL format: {company_website}. "
                "URL must start with http:// or https://"
            )

    result = {
        "urls": {
            "greenhouse_url": None,
            "lever_url": None,
            "ashby_url": None,
            "careers_page_url": None
        },
        "source": None,
        "api_calls_made": {
            "openai": False
        }
    }

    # Step 1: Try pattern matching (fast, free)
    pattern_results = await _discover_job_boards_by_pattern(company_name)

    # Check if we found at least one job board
    found_any = any(pattern_results.values())

    if found_any:
        app_logger.info(f"Pattern matching succeeded for {company_name}")
        result["urls"].update(pattern_results)
        result["source"] = "pattern_matching"

        # Persist discovered URLs
        await _persist_job_board_urls(company_id, result["urls"])

        return result

    # Step 2: Fallback to OpenAI (slow, expensive)
    if use_openai_fallback:
        app_logger.info(f"Pattern matching failed for {company_name}, falling back to OpenAI")

        try:
            from melting.connectors.openai_client import openai_client

            openai_results = await openai_client.discover_job_boards(
                company_name=company_name,
                company_website=company_website
            )
            result["api_calls_made"]["openai"] = True

            # OpenAI returns different key names, so map them
            result["urls"]["greenhouse_url"] = openai_results.get("greenhouse_url")
            result["urls"]["lever_url"] = openai_results.get("lever_url")
            result["urls"]["ashby_url"] = openai_results.get("ashby_url")
            result["urls"]["careers_page_url"] = openai_results.get("careers_page_url")
            result["source"] = "openai"

            # Persist discovered URLs
            await _persist_job_board_urls(company_id, result["urls"])

            app_logger.info(f"OpenAI discovery succeeded for {company_name}")
            return result

        except Exception as e:
            app_logger.error(f"OpenAI discovery failed for {company_name}: {e}")

    # Step 3: No results found
    app_logger.warning(f"Could not discover job boards for {company_name} using any method")
    result["source"] = "none"
    return result
