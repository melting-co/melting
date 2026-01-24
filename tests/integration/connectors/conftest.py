"""
Connector integration tests configuration.

All tests in this directory automatically use the fake API server.
"""
import pytest


@pytest.fixture(autouse=True)
def require_fake_api(fake_api_server):
    """All tests in this directory use the fake API server."""
