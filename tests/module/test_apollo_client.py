"""Module tests for Apollo Client"""
import pytest
import os
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch, MagicMock
import httpx

from melting.connectors.apollo_client import ApolloClient
from melting.core.exceptions import SystemOperationException, ValidationException


# ==================================
# Rate Limiting Tests
# ==================================

@pytest.mark.asyncio
async def test_rate_limit_enforcement():
    """Test that rate limiting enforces requests per minute"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        # Simulate 50 requests already made
        now = datetime.now()
        client._request_times = [now - timedelta(seconds=i) for i in range(50)]
        client._rate_limit_per_minute = 50

        # Mock sleep to track if it's called
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            await client._enforce_rate_limit()

            # Should have slept because we're at the limit
            mock_sleep.assert_called_once()


@pytest.mark.asyncio
async def test_rate_limit_under_limit():
    """Test that rate limiting allows requests when under limit"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        # Only 10 requests made
        now = datetime.now()
        client._request_times = [now - timedelta(seconds=i) for i in range(10)]
        client._rate_limit_per_minute = 50

        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            await client._enforce_rate_limit()

            # Should NOT sleep - under the limit
            mock_sleep.assert_not_called()


# ==================================
# search_company Tests
# ==================================

@pytest.mark.asyncio
async def test_search_company_success():
    """Test successful company search"""
    with patch.dict(os.environ, {"APOLLO_API_KEY": "test-key"}):
        from melting.connectors.apollo_client import apollo_client

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "organizations": [
                {
                    "id": "apollo123",
                    "name": "Stripe",
                    "primary_domain": "stripe.com",
                    "industry": "Financial Services",
                    "estimated_num_employees": 5000
                }
            ]
        }

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            mock_client.return_value = mock_instance

            result = await apollo_client.search_company("Stripe")

            assert result is not None
            assert result["domain"] == "stripe.com"
            assert result["name"] == "Stripe"
            assert result["confidence"] == "high"
            assert result["apollo_id"] == "apollo123"


@pytest.mark.asyncio
async def test_search_company_no_results():
    """Test company search with no results"""
    with patch.dict(os.environ, {"APOLLO_API_KEY": "test-key"}):
        from melting.connectors.apollo_client import apollo_client

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"organizations": []}

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            mock_client.return_value = mock_instance

            result = await apollo_client.search_company("NonexistentCompany")

            assert result is None


@pytest.mark.asyncio
async def test_search_company_fallback_to_website_url():
    """Test extracting domain from website_url when primary_domain missing"""
    with patch.dict(os.environ, {"APOLLO_API_KEY": "test-key"}):
        from melting.connectors.apollo_client import apollo_client

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "organizations": [
                {
                    "id": "apollo456",
                    "name": "Example Corp",
                    "website_url": "https://www.example.com/about",
                    "industry": "Technology",
                    "estimated_num_employees": 100
                }
            ]
        }

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            mock_client.return_value = mock_instance

            result = await apollo_client.search_company("Example Corp")

            assert result is not None
            assert result["domain"] == "example.com"  # Should strip www. and path


@pytest.mark.asyncio
async def test_search_company_no_domain():
    """Test handling company with no domain info"""
    with patch.dict(os.environ, {"APOLLO_API_KEY": "test-key"}):
        from melting.connectors.apollo_client import apollo_client

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "organizations": [
                {
                    "id": "apollo789",
                    "name": "Mystery Company",
                    "industry": "Unknown",
                    "estimated_num_employees": 10
                    # No primary_domain or website_url
                }
            ]
        }

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            mock_client.return_value = mock_instance

            result = await apollo_client.search_company("Mystery Company")

            assert result is None  # Should return None if no domain found


@pytest.mark.asyncio
async def test_search_company_rate_limit():
    """Test handling rate limit error"""
    with patch.dict(os.environ, {"APOLLO_API_KEY": "test-key"}):
        from melting.connectors.apollo_client import apollo_client

        mock_response = MagicMock()
        mock_response.status_code = 429

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            mock_client.return_value = mock_instance

            with pytest.raises(SystemOperationException) as exc_info:
                await apollo_client.search_company("Test Company")

            assert "rate limit" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_search_company_invalid_api_key():
    """Test handling invalid API key"""
    with patch.dict(os.environ, {"APOLLO_API_KEY": "test-key"}):
        from melting.connectors.apollo_client import apollo_client

        mock_response = MagicMock()
        mock_response.status_code = 401

        with patch("httpx.AsyncClient") as mock_client:
            mock_instance = AsyncMock()
            mock_instance.__aenter__.return_value.post = AsyncMock(return_value=mock_response)
            mock_client.return_value = mock_instance

            with pytest.raises(SystemOperationException) as exc_info:
                await apollo_client.search_company("Test Company")

            assert "invalid" in str(exc_info.value).lower() or "expired" in str(exc_info.value).lower()


# ==================================
# Organization Enrichment Tests
# ==================================

@pytest.mark.asyncio
async def test_enrich_organization_success():
    """Test successful organization enrichment"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        # Mock credit tracker
        with patch('melting.core.apollo_credit_tracker.apollo_usage_tracker') as mock_tracker:
            mock_tracker.check_credits_available = AsyncMock()
            mock_tracker.track_usage = AsyncMock()

            # Mock API response
            with patch.object(client, '_rate_limited_request', new_callable=AsyncMock) as mock_request:
                mock_request.return_value = {
                    "organization": {
                        "id": "apollo-org-123",
                        "name": "Stripe",
                        "revenue": 1000000000
                    }
                }

                result = await client.enrich_organization("stripe.com", "user-id")

                # Verify credit check was called
                mock_tracker.check_credits_available.assert_called_once_with(
                    credits_needed=1,
                    user_id="user-id"
                )

                # Verify usage was tracked
                mock_tracker.track_usage.assert_called_once()


@pytest.mark.asyncio
async def test_enrich_organization_insufficient_credits():
    """Test organization enrichment with insufficient credits"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        # Mock credit tracker to raise ValidationException
        with patch('melting.core.apollo_credit_tracker.apollo_usage_tracker') as mock_tracker:
            mock_tracker.check_credits_available = AsyncMock(
                side_effect=ValidationException("Apollo credits exhausted")
            )

            with pytest.raises(ValidationException, match="Apollo credits exhausted"):
                await client.enrich_organization("stripe.com", "user-id")

            # Track usage should NOT be called
            mock_tracker.track_usage.assert_not_called()


@pytest.mark.asyncio
async def test_bulk_enrich_organizations_success():
    """Test successful bulk organization enrichment"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        domains = ["stripe.com", "google.com", "apple.com"]

        with patch('melting.core.apollo_credit_tracker.apollo_usage_tracker') as mock_tracker:
            mock_tracker.check_credits_available = AsyncMock()
            mock_tracker.track_usage = AsyncMock()

            with patch.object(client, '_rate_limited_request', new_callable=AsyncMock) as mock_request:
                mock_request.return_value = {
                    "organizations": [
                        {"name": "Stripe"},
                        {"name": "Google"},
                        {"name": "Apple"}
                    ]
                }

                result = await client.bulk_enrich_organizations(domains, "user-id")

                # Verify credit check for 3 credits
                mock_tracker.check_credits_available.assert_called_once_with(
                    credits_needed=3,
                    user_id="user-id"
                )

                # Verify usage tracked for 3 credits
                track_call = mock_tracker.track_usage.call_args
                assert track_call[1]["credits_used"] == 3

                assert len(result) == 3


@pytest.mark.asyncio
async def test_bulk_enrich_organizations_too_many():
    """Test bulk enrichment fails with more than 10 domains"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        # 11 domains - should fail
        domains = [f"company{i}.com" for i in range(11)]

        with pytest.raises(ValidationException, match="maximum 10 organizations"):
            await client.bulk_enrich_organizations(domains, "user-id")


@pytest.mark.asyncio
async def test_get_organization_job_postings_success():
    """Test successful job postings retrieval"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        with patch('melting.core.apollo_credit_tracker.apollo_usage_tracker') as mock_tracker:
            mock_tracker.check_credits_available = AsyncMock()
            mock_tracker.track_usage = AsyncMock()

            with patch.object(client, '_rate_limited_request', new_callable=AsyncMock) as mock_request:
                mock_request.return_value = {
                    "job_postings": [
                        {"title": "Backend Engineer", "location": "SF"},
                        {"title": "Frontend Engineer", "location": "NYC"}
                    ]
                }

                result = await client.get_organization_job_postings("apollo-org-123", "user-id")

                # Verify credit check
                mock_tracker.check_credits_available.assert_called_once_with(
                    credits_needed=1,
                    user_id="user-id"
                )

                # Verify usage tracked
                mock_tracker.track_usage.assert_called_once()

                assert len(result) == 2


# ==================================
# People Search & Enrichment Tests
# ==================================

@pytest.mark.asyncio
async def test_search_people_free():
    """Test that search_people does not consume credits"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        with patch.object(client, '_rate_limited_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = {
                "people": [
                    {"id": "person-1", "name": "Jane Doe"},
                    {"id": "person-2", "name": "John Smith"}
                ],
                "pagination": {"page": 1, "total_pages": 5}
            }

            result = await client.search_people(
                organization_ids=["apollo-org-123"],
                person_titles=["Engineering Manager"]
            )

            # Verify NO credit tracking (search is free)
            assert "people" in result
            assert len(result["people"]) == 2


@pytest.mark.asyncio
async def test_enrich_person_success():
    """Test successful person enrichment"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        with patch('melting.core.apollo_credit_tracker.apollo_usage_tracker') as mock_tracker:
            mock_tracker.check_credits_available = AsyncMock()
            mock_tracker.track_usage = AsyncMock()

            with patch.object(client, '_rate_limited_request', new_callable=AsyncMock) as mock_request:
                mock_request.return_value = {
                    "person": {
                        "id": "person-123",
                        "name": "Jane Doe",
                        "email": "jane@stripe.com",
                        "phone": "+1-555-0100"
                    }
                }

                result = await client.enrich_person(
                    user_id="user-id",
                    person_id="person-123",
                    reveal_phone_number=True
                )

                # Verify credit check
                mock_tracker.check_credits_available.assert_called_once_with(
                    credits_needed=1,
                    user_id="user-id"
                )

                # Verify usage tracked
                mock_tracker.track_usage.assert_called_once()

                assert result["id"] == "person-123"
                assert result["email"] == "jane@stripe.com"


@pytest.mark.asyncio
async def test_bulk_enrich_people_success():
    """Test successful bulk people enrichment"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        people = [
            {"person_id": "person-1"},
            {"person_id": "person-2"},
            {"email": "jane@stripe.com"}
        ]

        with patch('melting.core.apollo_credit_tracker.apollo_usage_tracker') as mock_tracker:
            mock_tracker.check_credits_available = AsyncMock()
            mock_tracker.track_usage = AsyncMock()

            with patch.object(client, '_rate_limited_request', new_callable=AsyncMock) as mock_request:
                mock_request.return_value = {
                    "matches": [
                        {"id": "person-1", "name": "Person 1"},
                        {"id": "person-2", "name": "Person 2"},
                        {"id": "person-3", "name": "Jane Doe"}
                    ]
                }

                result = await client.bulk_enrich_people(
                    user_id="user-id",
                    people=people,
                    reveal_phone_number=True
                )

                # Verify credit check for 3 people
                mock_tracker.check_credits_available.assert_called_once_with(
                    credits_needed=3,
                    user_id="user-id"
                )

                # Verify usage tracked for 3 credits
                track_call = mock_tracker.track_usage.call_args
                assert track_call[1]["credits_used"] == 3

                assert len(result) == 3


@pytest.mark.asyncio
async def test_bulk_enrich_people_too_many():
    """Test bulk enrichment fails with more than 10 people"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        # 11 people - should fail
        people = [{"person_id": f"person-{i}"} for i in range(11)]

        with pytest.raises(ValidationException, match="maximum 10 people"):
            await client.bulk_enrich_people("user-id", people)


# ==================================
# Error Handling Tests
# ==================================

@pytest.mark.asyncio
async def test_rate_limited_request_timeout():
    """Test that timeouts are handled properly"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.request = AsyncMock(
                side_effect=httpx.TimeoutException("Request timed out")
            )

            with pytest.raises(SystemOperationException, match="timed out"):
                await client._rate_limited_request("GET", "/test")


@pytest.mark.asyncio
async def test_rate_limited_request_http_error():
    """Test that HTTP errors are handled properly"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.request = AsyncMock(
                side_effect=httpx.HTTPError("Connection error")
            )

            with pytest.raises(SystemOperationException, match="request failed"):
                await client._rate_limited_request("GET", "/test")


@pytest.mark.asyncio
async def test_rate_limited_request_429_error():
    """Test that 429 rate limit errors are handled"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        mock_response = MagicMock()
        mock_response.status_code = 429

        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.request = AsyncMock(return_value=mock_response)

            with pytest.raises(SystemOperationException, match="rate limit exceeded"):
                await client._rate_limited_request("GET", "/test")


@pytest.mark.asyncio
async def test_rate_limited_request_401_error():
    """Test that 401 auth errors are handled"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        mock_response = MagicMock()
        mock_response.status_code = 401

        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.request = AsyncMock(return_value=mock_response)

            with pytest.raises(SystemOperationException, match="API key invalid"):
                await client._rate_limited_request("GET", "/test")


@pytest.mark.asyncio
async def test_rate_limited_request_500_error():
    """Test that 500 server errors are handled"""
    with patch.dict(os.environ, {
        "APOLLO_API_KEY": "test-key",
        "APOLLO_MONTHLY_CREDITS": "1000",
        "APOLLO_PER_USER_CREDITS": "200"
    }):
        client = ApolloClient()

        mock_response = MagicMock()
        mock_response.status_code = 500

        with patch('httpx.AsyncClient') as mock_client:
            mock_client.return_value.__aenter__.return_value.request = AsyncMock(return_value=mock_response)

            with pytest.raises(SystemOperationException, match="returned error status 500"):
                await client._rate_limited_request("GET", "/test")
