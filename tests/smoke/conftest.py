"""
Smoke test configuration.

IMPORTANT: Smoke tests must use REAL API URLs, not fake API URLs.
This fixture ensures env vars are cleared so clients use their defaults.
"""
import os
import pytest


@pytest.fixture(autouse=True)
def use_real_apis():
    """Ensure smoke tests use real APIs, not fake API server."""
    # Save and clear any fake API env vars
    saved = {}
    fake_api_vars = ["APOLLO_BASE_URL"]  # SCRAPER_SERVICE_URL is needed for real scraper

    for var in fake_api_vars:
        if var in os.environ:
            saved[var] = os.environ.pop(var)

    yield

    # Restore env vars
    for var, value in saved.items():
        os.environ[var] = value
