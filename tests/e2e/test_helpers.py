"""
Helper functions for E2E tests.
Following DataLinx pattern: tests use unique identifiers instead of database truncation.
"""
import time


def unique_name(base: str) -> str:
    """
    Generate unique name using timestamp.

    This ensures test isolation without database truncation.
    Each test creates uniquely named entities that don't conflict.

    Example:
        company_name = unique_name("Stripe")  # "Stripe_1704916800123"
    """
    return f"{base}_{int(time.time() * 1000)}"


def unique_email(base: str) -> str:
    """
    Generate unique email using timestamp.

    Example:
        email = unique_email("test")  # "test_1704916800123@example.com"
    """
    timestamp = int(time.time() * 1000)
    username = base.split("@")[0] if "@" in base else base
    return f"{username}_{timestamp}@example.com"


def unique_url(base_domain: str, path: str = "") -> str:
    """
    Generate unique URL using timestamp.

    Example:
        url = unique_url("company.com", "/jobs/backend")
        # "https://company_1704916800123.com/jobs/backend"
    """
    timestamp = int(time.time() * 1000)
    if "/" in base_domain:
        parts = base_domain.split("/", 1)
        domain = parts[0]
        existing_path = f"/{parts[1]}" if len(parts) > 1 else ""
        return f"https://{domain}_{timestamp}{existing_path}{path}"
    else:
        return f"https://{base_domain}_{timestamp}{path}"
