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

from melting.core.common.logging import app_logger
from melting.core.exceptions import ValidationException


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


async def _validate_url(url: str, timeout: float = 5.0) -> bool:
    """
    Validate if a URL exists by sending HEAD request.

    Args:
        url: URL to validate
        timeout: Request timeout in seconds

    Returns:
        True if URL returns 200/301/302/403, False if 404 or doesn't exist

    Note: Returns False for expected HTTP errors (404, 410, etc.) and network issues.
          This is a best-effort check for pattern matching - failures are expected.
    """
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            response = await client.head(url)
            # Accept 200 OK, 301/302 redirects, 403 Forbidden (some sites block HEAD)
            # Greenhouse sometimes returns 403 for HEAD but works for GET
            return response.status_code in (200, 301, 302, 403)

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


async def _try_pattern_matching(company_name: str) -> Dict[str, Optional[str]]:
    """
    Try to discover job board URLs using pattern matching.

    Strategy:
    1. Generate possible company slugs
    2. Try each slug with common job board patterns
    3. Validate URLs with HEAD requests (parallel)
    4. Return first valid URL for each board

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

                # Validate URL
                is_valid = await _validate_url(url)

                if is_valid:
                    app_logger.info(f"Pattern match found for {company_name}: {url}")
                    result[f'{board_type}_url'] = url
                    found = True
                    break

        if not found:
            app_logger.debug(f"No {board_type} URL found via pattern matching for {company_name}")

    return result


async def discover_job_boards(
    company_name: str,
    company_website: Optional[str] = None,
    use_openai_fallback: bool = True
) -> Dict[str, any]:
    """
    Discover job board URLs using pattern matching + OpenAI fallback.

    Strategy:
    1. Try pattern-based matching with HTTP validation (fast, free)
    2. If no results, fallback to OpenAI web search (slow, expensive)

    Args:
        company_name: Company name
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
            "source": "pattern_matching|openai",
            "api_calls_made": {
                "openai": True/False
            }
        }

    Raises:
        ValidationException: If company_name is invalid
    """
    # Validate input
    if not company_name or not company_name.strip():
        raise ValidationException("Company name cannot be empty")

    if len(company_name) > 500:
        raise ValidationException("Company name too long (max 500 characters)")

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
    pattern_results = await _try_pattern_matching(company_name)

    # Check if we found at least one job board
    found_any = any(pattern_results.values())

    if found_any:
        app_logger.info(f"Pattern matching succeeded for {company_name}")
        result["urls"].update(pattern_results)
        result["source"] = "pattern_matching"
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

            app_logger.info(f"OpenAI discovery succeeded for {company_name}")
            return result

        except Exception as e:
            app_logger.error(f"OpenAI discovery failed for {company_name}: {e}")

    # Step 3: No results found
    app_logger.warning(f"Could not discover job boards for {company_name} using any method")
    result["source"] = "none"
    return result
