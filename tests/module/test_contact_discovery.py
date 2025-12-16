"""Module tests for ContactDiscovery"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.discovery.contact_discovery import contact_discovery
from melting.core.exceptions import ValidationException


# ============================================
# APOLLO INTEGRATION TESTS
# ============================================

@pytest.mark.asyncio
async def test_search_apollo_people():
    """Test searching people in Apollo (free search)"""
    mock_apollo_results = {
        "people": [
            {
                "id": "apollo-person-1",
                "first_name": "Jane",
                "last_name": "Smith",
                "title": "Engineering Manager",
                "organization_name": "Stripe",
                "city": "San Francisco",
                "state": "CA"
            },
            {
                "id": "apollo-person-2",
                "first_name": "John",
                "last_name": "Doe",
                "title": "Senior Engineer",
                "organization_name": "Stripe",
                "city": "Seattle",
                "state": "WA"
            }
        ],
        "pagination": {
            "page": 1,
            "per_page": 25,
            "total": 2
        }
    }

    with patch('melting.connectors.apollo_client.apollo_client') as mock_apollo:
        mock_apollo.search_people = AsyncMock(return_value=mock_apollo_results)

        result = await contact_discovery.search_apollo_people(
            user_id="test-user-id",
            person_titles=["Engineering Manager"],
            page=1,
            per_page=25
        )

        assert len(result["people"]) == 2
        assert result["people"][0]["first_name"] == "Jane"
        assert result["people"][1]["first_name"] == "John"
        assert result["pagination"]["total"] == 2

        mock_apollo.search_people.assert_called_once_with(
            organization_ids=None,
            person_titles=["Engineering Manager"],
            person_locations=None,
            page=1,
            per_page=25
        )


@pytest.mark.asyncio
async def test_search_apollo_people_empty_user_id():
    """Test searching with empty user ID fails"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await contact_discovery.search_apollo_people(user_id="")
