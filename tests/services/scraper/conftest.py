"""
Pytest configuration for scraper microservice tests.

Adds services/scraper to sys.path so scraper imports work correctly.
"""

import os
import sys
import tempfile
from pathlib import Path

# Set environment BEFORE any scraper imports (config is loaded at import time)
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SCRAPER_AUTH_TOKEN", "test-token")
os.environ.setdefault("WEBHOOK_SECRET", "test-webhook-secret")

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


@pytest.fixture
async def job_queue_db(tmp_path):
    """
    Create a temporary SQLite database for job queue tests.

    Yields a JobQueue instance with a fresh database.
    Cleans up the database file after the test.
    """
    from core.job_queue import JobQueue

    # Create a temporary database file
    db_path = tmp_path / "test_jobs.db"

    # Patch environment variable before creating JobQueue
    original_path = os.environ.get("JOB_QUEUE_DB_PATH")
    os.environ["JOB_QUEUE_DB_PATH"] = str(db_path)

    # Create fresh JobQueue instance (don't use singleton)
    queue = JobQueue()
    await queue.initialize()

    yield queue

    # Restore original environment
    if original_path:
        os.environ["JOB_QUEUE_DB_PATH"] = original_path
    else:
        os.environ.pop("JOB_QUEUE_DB_PATH", None)


@pytest.fixture
def mock_webhook_secret():
    """Set up a test webhook secret."""
    original = os.environ.get("WEBHOOK_SECRET")
    os.environ["WEBHOOK_SECRET"] = "test-webhook-secret"
    yield "test-webhook-secret"
    if original:
        os.environ["WEBHOOK_SECRET"] = original
    else:
        os.environ.pop("WEBHOOK_SECRET", None)
