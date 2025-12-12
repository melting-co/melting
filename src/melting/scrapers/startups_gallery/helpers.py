"""
Startups Gallery Helpers

Utilities specific to scraping startups.gallery:
- Slug matching for company profiles
- Domain extraction from profile pages
- Company name parsing from job listings
"""

import re
from typing import List, Optional
from urllib.parse import urlparse

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from melting.core.infrastructure.logging import app_logger


def slugify_company_name(name: str) -> List[str]:
    """
    Generate possible slug variations for a company name.

    Returns multiple variations to try, ordered by likelihood.

    Examples:
        "TRM Labs" -> ["trm-labs", "trmlabs", "trm"]
        "Clear Street" -> ["clear-street", "clearstreet"]
        "Engine" -> ["engine"]

    Args:
        name: Company name to slugify

    Returns:
        List of possible slug variations
    """
    # Clean the name
    name = name.strip()

    # Remove common suffixes that might not be in slug
    name_clean = re.sub(
        r'\s+(Inc\.?|LLC|Ltd\.?|Corporation|Corp\.?)$',
        '',
        name,
        flags=re.IGNORECASE
    )

    # Convert to lowercase
    name_lower = name_clean.lower()

    variations = []

    # Variation 1: Replace spaces/special chars with hyphens (most common)
    slug_with_hyphens = re.sub(r'[^a-z0-9]+', '-', name_lower).strip('-')
    variations.append(slug_with_hyphens)

    # Variation 2: Remove spaces entirely (no hyphens)
    slug_no_spaces = re.sub(r'[^a-z0-9]+', '', name_lower)
    if slug_no_spaces != slug_with_hyphens.replace('-', ''):
        variations.append(slug_no_spaces)
    elif slug_no_spaces not in variations:
        variations.append(slug_no_spaces)

    # Variation 3: First word only (for multi-word names)
    words = name_lower.split()
    if len(words) > 1:
        first_word = re.sub(r'[^a-z0-9]+', '', words[0])
        if first_word and first_word not in variations:
            variations.append(first_word)

    return variations


def extract_domain_from_url(url: str) -> Optional[str]:
    """
    Extract clean domain from URL.

    Examples:
        'https://www.keychain.com/' -> 'keychain.com'
        'https://daydream.ing/welcome' -> 'daydream.ing'
        'https://whop.com/' -> 'whop.com'

    Args:
        url: Full URL

    Returns:
        Clean domain or None if invalid URL
    """
    if not url:
        return None

    try:
        parsed = urlparse(url)
        domain = parsed.netloc

        # Remove 'www.' prefix
        if domain.startswith('www.'):
            domain = domain[4:]

        return domain if domain else None
    except Exception:
        return None


def domains_match(domain1: str, domain2: str) -> tuple[bool, str]:
    """
    Check if two domains match (exact or fuzzy).

    Returns:
        (match: bool, match_type: str)
        match_type: 'exact', 'fuzzy', or 'none'

    Examples:
        'serval.com', 'serval.com' -> (True, 'exact')
        'serval.com', 'www.serval.com' -> (True, 'exact')
        'quilt.com', 'quilt.co' -> (True, 'fuzzy')  # Same root

    Args:
        domain1: First domain
        domain2: Second domain

    Returns:
        Tuple of (match_result, match_type)
    """
    # Normalize both domains
    d1 = domain1.replace('www.', '').lower()
    d2 = domain2.replace('www.', '').lower()

    # Exact match
    if d1 == d2:
        return (True, 'exact')

    # Fuzzy match: Same root domain (e.g., quilt.com vs quilt.co)
    root1 = d1.split('.')[0]
    root2 = d2.split('.')[0]

    if root1 == root2 and root1:  # Same root, not empty
        return (True, 'fuzzy')

    return (False, 'none')


async def find_company_profile(page: Page, company_name: str) -> Optional[str]:
    """
    Try to find company profile by attempting different slug variations.

    Args:
        page: Playwright page instance
        company_name: Company name to search for

    Returns:
        Verified slug if profile found, None otherwise
    """
    slug_variations = slugify_company_name(company_name)

    for slug in slug_variations:
        try:
            url = f"https://startups.gallery/companies/{slug}"
            response = await page.goto(url, wait_until='domcontentloaded', timeout=5000)

            # Check if page loaded successfully (not 404)
            if response and response.status == 200:
                # Verify it's actually a company page by checking for "Visit Website" link
                try:
                    await page.wait_for_selector('a:has-text("Visit Website")', timeout=2000)
                    return slug  # Found it!
                except PlaywrightTimeoutError:
                    # Page exists but doesn't have "Visit Website" - not a company profile
                    app_logger.debug(f"Slug {slug} exists but missing 'Visit Website' link")
                    continue
                except Exception as e:
                    app_logger.warning(f"Error checking company profile for slug {slug}: {e}")
                    continue

        except PlaywrightTimeoutError:
            # URL timed out, try next variation
            app_logger.debug(f"Timeout checking slug {slug}")
            continue
        except Exception as e:
            # Other error (network, etc.), try next variation
            app_logger.debug(f"Error checking slug {slug}: {e}")
            continue

    return None


async def get_company_domain_from_profile(page: Page, slug: str) -> Optional[str]:
    """
    Extract domain from verified company profile.

    Args:
        page: Playwright page instance
        slug: Company slug (e.g., 'stripe')

    Returns:
        Clean domain (e.g., 'stripe.com') or None if not found
    """
    try:
        url = f"https://startups.gallery/companies/{slug}"
        await page.goto(url, wait_until='networkidle')

        website_url = await page.evaluate("""
            () => {
                const link = Array.from(document.querySelectorAll('a')).find(
                    a => a.textContent.includes('Visit Website')
                );
                return link ? link.href : null;
            }
        """)

        if not website_url:
            app_logger.debug(f"No website URL found for slug {slug}")
            return None

        return extract_domain_from_url(website_url)

    except PlaywrightTimeoutError:
        app_logger.debug(f"Timeout extracting domain from profile {slug}")
        return None
    except Exception as e:
        app_logger.warning(f"Error extracting domain from profile {slug}: {e}")
        return None


def extract_company_name_from_job_text(job_text: str) -> Optional[str]:
    """
    Extract company name from job listing text.

    Job listing format:
    "Business Development Director - Manufacturing Engine · Remote - USA · Posted on Dec 11, 2025"

    Company name is the last word(s) before the first " · ".

    Args:
        job_text: Full job listing text

    Returns:
        Extracted company name or None
    """
    if ' · ' not in job_text:
        return None

    # Split by " · " to get parts
    parts = job_text.split(' · ')
    first_part = parts[0]

    # The company name is usually the last word(s) in the first part
    words = first_part.split()

    # Try last 1-3 words as company name
    for word_count in [1, 2, 3]:
        if len(words) >= word_count:
            potential_company = ' '.join(words[-word_count:])

            # Basic validation: company names usually start with capital letter
            if potential_company and potential_company[0].isupper():
                return potential_company

    return None
