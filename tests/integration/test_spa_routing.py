"""
SPA Routing Integration Tests

Verifies that frontend routes work correctly:
- SPA routes serve index.html
- Static assets are served
- API routes return proper responses (not index.html)

NOTE: Tests that require frontend build files are skipped in CI
when the frontend hasn't been built.
"""

import os
import pytest
from httpx import AsyncClient

# Check if frontend build exists
FRONTEND_BUILD_PATH = "./frontend/build/index.html"
FRONTEND_BUILD_EXISTS = os.path.exists(FRONTEND_BUILD_PATH)
SKIP_REASON = f"Frontend build not found at {FRONTEND_BUILD_PATH} (run 'npm run build' in frontend/)"


@pytest.mark.skipif(not FRONTEND_BUILD_EXISTS, reason=SKIP_REASON)
class TestSPARouting:
    """Test SPA routing serves index.html for frontend routes."""

    @pytest.mark.asyncio
    async def test_root_serves_index_html(self, client: AsyncClient):
        """Root path should serve index.html."""
        response = await client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_login_serves_index_html(self, client: AsyncClient):
        """Login route should serve index.html for React Router."""
        response = await client.get("/login")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_company_route_serves_index_html(self, client: AsyncClient):
        """Company detail route should serve index.html."""
        response = await client.get("/companies/test-company-id")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_job_route_serves_index_html(self, client: AsyncClient):
        """Job detail route should serve index.html."""
        response = await client.get("/jobs/test-job-id")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_nested_spa_route_serves_index_html(self, client: AsyncClient):
        """Arbitrary nested SPA routes should serve index.html."""
        response = await client.get("/some/nested/route")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_settings_with_query_serves_index_html(self, client: AsyncClient):
        """Settings with query params should serve index.html."""
        response = await client.get("/settings?gmail=connected")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]


class TestStaticAssets:
    """Test static asset serving."""

    @pytest.mark.asyncio
    async def test_missing_js_returns_404(self, client: AsyncClient):
        """Missing JS files should 404, not serve index.html."""
        response = await client.get("/assets/nonexistent.js")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_missing_css_returns_404(self, client: AsyncClient):
        """Missing CSS files should 404, not serve index.html."""
        response = await client.get("/assets/nonexistent.css")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_missing_root_static_returns_404(self, client: AsyncClient):
        """Missing root-level static files should 404."""
        response = await client.get("/nonexistent.png")
        assert response.status_code == 404


class TestAPIRoutePriority:
    """Test that API routes take priority over SPA catch-all."""

    @pytest.mark.asyncio
    async def test_api_route_not_served_as_html(self, client: AsyncClient):
        """API routes should return JSON, not index.html."""
        response = await client.get("/api/auth/session")
        # Should return 401 (not authenticated) or valid JSON, not HTML
        assert response.status_code in [200, 401]
        assert "application/json" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_nonexistent_api_returns_json_not_html(self, client: AsyncClient):
        """Non-existent API routes should return JSON error, not index.html."""
        response = await client.get("/api/nonexistent/route")
        # Should return 401 (auth first) or 404, but never HTML
        assert response.status_code in [401, 404]
        assert "text/html" not in response.headers["content-type"]
