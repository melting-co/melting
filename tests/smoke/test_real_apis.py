"""
Real API smoke tests - run daily to verify third-party APIs are stable.

These tests make REAL API calls and cost real money.
Only run via scheduled GitHub Action, not on every PR.

Each test makes minimal requests (1-2) to verify the endpoint works.

IMPORTANT: The conftest.py fixture ensures these tests use real API URLs,
not any fake API server URLs that may be set in the environment.
"""
import os
import pytest

# Skip if not in smoke test mode
pytestmark = pytest.mark.skipif(
    os.getenv("RUN_SMOKE_TESTS") != "true",
    reason="Smoke tests only run in scheduled CI"
)


@pytest.mark.smoke
class TestApolloRealAPI:
    """Verify Apollo API endpoints are stable."""

    async def test_company_search_endpoint_works(self):
        """Verify /mixed_companies/search returns expected structure."""
        # Import after fixture clears fake API env vars
        from melting.connectors.apollo_client import ApolloClient
        client = ApolloClient()

        # Verify we're hitting real API
        assert "apollo.io" in client.base_url, "Should use real Apollo API"

        result = await client.search_company("Stripe")

        # Verify response structure (not specific values)
        assert result is not None
        assert "domain" in result
        assert "name" in result

    async def test_organization_enrich_endpoint_works(self):
        """Verify /organizations/enrich returns expected structure."""
        from melting.connectors.apollo_client import ApolloClient
        client = ApolloClient()

        result = await client.enrich_organization("stripe.com")

        assert "organization" in result

    async def test_people_search_endpoint_works(self):
        """Verify /mixed_people/api_search returns expected structure."""
        from melting.connectors.apollo_client import ApolloClient
        client = ApolloClient()

        result = await client.search_people(
            person_titles=["CEO"],
            per_page=1
        )

        assert "people" in result
        assert "pagination" in result


@pytest.mark.smoke
class TestScraperRealAPI:
    """Verify scraper microservice is healthy."""

    async def test_scraper_health_check(self):
        """Verify scraper service is reachable."""
        import httpx
        from melting.connectors.scraper_client import ScraperClient
        client = ScraperClient()

        # Skip if scraper not configured
        if not client._is_configured():
            pytest.skip("Scraper service not configured")

        # Verify we're not hitting fake API
        assert "localhost:4001" not in client.base_url, "Should use real scraper service"

        async with httpx.AsyncClient() as http:
            response = await http.get(
                f"{client.base_url}/health",
                headers=client._get_headers()
            )

        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
