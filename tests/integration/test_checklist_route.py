"""
Tests for Checklist API route.
"""
import pytest


class TestChecklistRoute:
    """Tests for GET /api/tracking/checklist endpoint."""

    @pytest.mark.asyncio
    async def test_get_checklist_requires_auth(self, client):
        """Endpoint returns 401 without authentication."""
        response = await client.get("/api/tracking/checklist")

        assert response.status_code == 401
