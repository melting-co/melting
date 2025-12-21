"""
Pytest configuration for scraper microservice tests.

Adds services/scraper to sys.path so scraper imports work correctly.
"""

import os
import sys
from pathlib import Path

import pytest

# Find project root by looking for pyproject.toml
_current = Path(__file__).parent
while not (_current / "pyproject.toml").exists() and _current != _current.parent:
    _current = _current.parent
PROJECT_ROOT = _current

# Add services/scraper to path BEFORE any scraper imports
SCRAPER_DIR = PROJECT_ROOT / "services" / "scraper"
if str(SCRAPER_DIR) not in sys.path:
    sys.path.insert(0, str(SCRAPER_DIR))


@pytest.fixture(autouse=True, scope="session")
def scraper_test_env():
    """Set up environment variables for scraper tests."""
    original = os.environ.copy()
    os.environ["ENVIRONMENT"] = "test"
    os.environ["SCRAPER_AUTH_TOKEN"] = "test-token"
    os.environ.setdefault("OPENAI_API_KEY", "test-openai-key")
    yield
    os.environ.clear()
    os.environ.update(original)


@pytest.fixture(autouse=True)
def reset_browser_manager_state():
    """Reset browser manager global state before each test."""
    from core import browser_manager

    # Reset global state
    browser_manager._browser_semaphore = None
    browser_manager._active_browsers = 0
    browser_manager._queued_requests = 0
    yield
    # Clean up after test
    browser_manager._browser_semaphore = None
    browser_manager._active_browsers = 0
    browser_manager._queued_requests = 0
