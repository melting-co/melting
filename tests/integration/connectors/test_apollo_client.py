"""
Integration tests for ApolloClient using fake API server.

These tests verify the HTTP layer works correctly:
- Request serialization
- Response parsing
- Error handling
- Rate limiting
"""
import pytest
from melting.connectors.apollo_client import ApolloClient
from melting.core.exceptions import SystemOperationException


class TestApolloClientSearch:
    """Tests for company search functionality."""

    async def test_search_company_success(self):
        """Verify successful company search returns parsed data."""
        client = ApolloClient()

        result = await client.search_company("Acme Corp")

        assert result is not None
        assert result["name"] == "Acme Corp"
        assert result["domain"] == "acme.com"
        assert result["apollo_id"] == "5f5e2b3b4f6c7d8e9a0b1c2d"

    async def test_search_company_not_found(self):
        """Verify handling when no results found."""
        client = ApolloClient()

        result = await client.search_company("__not_found__")

        assert result is None

    async def test_search_company_rate_limited(self):
        """Verify 429 handling raises appropriate exception."""
        client = ApolloClient()

        with pytest.raises(SystemOperationException) as exc_info:
            await client.search_company("__rate_limit__")

        assert "rate limit" in str(exc_info.value).lower()

    async def test_search_company_server_error(self):
        """Verify 500 handling raises appropriate exception."""
        client = ApolloClient()

        with pytest.raises(SystemOperationException) as exc_info:
            await client.search_company("__error__")

        assert "error" in str(exc_info.value).lower()

    async def test_search_organizations_multiple_results(self):
        """Verify search_organizations returns list of results."""
        client = ApolloClient()

        results = await client.search_organizations("Acme", limit=10)

        assert len(results) > 0
        assert results[0]["name"] == "Acme Corp"
        assert results[0]["domain"] == "acme.com"


class TestApolloClientEnrich:
    """Tests for enrichment functionality."""

    async def test_enrich_organization_success(self, test_user):
        """Verify organization enrichment returns full data."""
        client = ApolloClient()

        result = await client.enrich_organization("acme.com", user_id=test_user.id)

        assert "organization" in result
        org = result["organization"]
        assert org["name"] == "Acme Corp"
        assert org["domain"] == "acme.com"
        assert org["estimated_num_employees"] == 500

    async def test_enrich_organization_not_found(self, test_user):
        """Verify handling when organization not found."""
        client = ApolloClient()

        result = await client.enrich_organization("__not_found__.com", user_id=test_user.id)

        assert result["organization"] is None


class TestApolloClientPeopleSearch:
    """Tests for people search functionality."""

    async def test_search_people_success(self):
        """Verify people search returns results."""
        client = ApolloClient()

        result = await client.search_people(
            person_titles=["VP of Engineering"],
            per_page=10
        )

        assert "people" in result
        assert "pagination" in result
        assert len(result["people"]) > 0
        assert result["people"][0]["name"] == "Jane Smith"

    async def test_search_people_not_found(self):
        """Verify handling when no people found."""
        client = ApolloClient()

        result = await client.search_people(
            person_titles=["__not_found__"],
            per_page=10
        )

        assert result["people"] == []


class TestApolloClientPersonEnrich:
    """Tests for person enrichment functionality."""

    async def test_enrich_person_by_email(self, test_user):
        """Verify person enrichment by email."""
        client = ApolloClient()

        result = await client.enrich_person(
            user_id=test_user.id,
            email="jane.smith@acme.com"
        )

        assert result is not None
        assert result["email"] == "jane.smith@acme.com"
        assert result["name"] == "Jane Smith"

    async def test_enrich_person_not_found(self, test_user):
        """Verify handling when person not found."""
        client = ApolloClient()

        result = await client.enrich_person(
            user_id=test_user.id,
            email="__not_found__@example.com"
        )

        # When person not found, returns empty dict with no email
        assert result == {} or result.get("email") is None
