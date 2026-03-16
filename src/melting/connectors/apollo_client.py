"""
Apollo.io API Client

Handles company search and enrichment via Apollo.io API.
"""
import asyncio
import os
import time
from typing import Any, Dict, List, Optional

import httpx

from melting.core.exceptions import SystemOperationException
from melting.infra.client_rate_limiter import InMemoryRateLimiter
from melting.infra.logging import app_logger

# Circuit breaker settings
CIRCUIT_FAILURE_THRESHOLD = 5  # Open circuit after N consecutive failures
CIRCUIT_RESET_SECONDS = 60  # How long circuit stays open

# Rate limit per instance (Apollo allows 50/min total, divide for multi-instance)
RATE_LIMIT_PER_INSTANCE = 15


class ApolloClient:
    """Client for Apollo.io API operations"""

    def __init__(self):
        self.api_key = os.getenv("APOLLO_API_KEY")
        # Configurable base URL for testing with fake API server
        self.base_url = os.getenv("APOLLO_BASE_URL", "https://api.apollo.io/api/v1")

        # Thread-safe rate limiting (reduced for multi-instance safety)
        self._rate_limiter = InMemoryRateLimiter(
            max_requests_per_window=RATE_LIMIT_PER_INSTANCE,
            window_seconds=60
        )

        # Circuit breaker state
        self._consecutive_failures = 0
        self._circuit_open_until: Optional[float] = None

    async def _rate_limited_request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Make rate-limited HTTP request to Apollo API.

        Args:
            method: HTTP method (GET, POST)
            endpoint: API endpoint (e.g., '/organizations/enrich')
            **kwargs: Additional arguments for httpx (params, json, etc.)
        """
        await self._rate_limiter.acquire()

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Log request for debugging
                app_logger.info(f"Apollo API request: {method} {endpoint}")
                if 'json' in kwargs:
                    app_logger.info(f"Apollo API request body: {kwargs['json']}")

                response = await client.request(
                    method,
                    f"{self.base_url}{endpoint}",
                    headers={
                        "X-Api-Key": self.api_key,
                        "Content-Type": "application/json"
                    },
                    **kwargs
                )

                if response.status_code == 200:
                    return response.json()

                elif response.status_code == 429:
                    raise SystemOperationException("Apollo API rate limit exceeded")

                elif response.status_code == 401:
                    raise SystemOperationException("Apollo API key invalid or expired")

                else:
                    error_body = response.text
                    app_logger.error(f"Apollo API error {response.status_code}: {error_body}")
                    raise SystemOperationException(
                        f"Apollo API returned error status {response.status_code}"
                    )

        except httpx.TimeoutException as e:
            raise SystemOperationException("Apollo API request timed out", e)
        except httpx.HTTPError as e:
            raise SystemOperationException("Apollo API request failed", e)
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Apollo API request failed", e)

    async def _request_with_retry(
        self,
        method: str,
        endpoint: str,
        retries: int = 2,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Make request with circuit breaker and retry logic.

        - Retries transient failures with exponential backoff
        - Opens circuit after consecutive failures to fail fast
        - Does not retry 4xx errors (rate limit, auth)
        """
        # Check circuit breaker
        if self._circuit_open_until and time.time() < self._circuit_open_until:
            raise SystemOperationException(
                "Apollo API circuit breaker open - service temporarily unavailable"
            )

        for attempt in range(retries + 1):
            try:
                result = await self._rate_limited_request(method, endpoint, **kwargs)
                self._consecutive_failures = 0  # Reset on success
                return result
            except SystemOperationException as e:
                error_msg = str(e).lower()
                # Don't retry 4xx errors (rate limit, auth, not found)
                if "rate limit" in error_msg or "invalid" in error_msg or "expired" in error_msg:
                    raise

                self._consecutive_failures += 1

                # Open circuit after threshold
                if self._consecutive_failures >= CIRCUIT_FAILURE_THRESHOLD:
                    self._circuit_open_until = time.time() + CIRCUIT_RESET_SECONDS
                    app_logger.error(
                        f"Apollo circuit breaker opened after {CIRCUIT_FAILURE_THRESHOLD} "
                        f"consecutive failures - will retry in {CIRCUIT_RESET_SECONDS}s"
                    )

                # Retry with backoff if attempts remain
                if attempt < retries:
                    wait_time = 2 ** attempt  # 1s, 2s
                    app_logger.warning(
                        f"Apollo request failed (attempt {attempt + 1}/{retries + 1}), "
                        f"retrying in {wait_time}s: {e}"
                    )
                    await asyncio.sleep(wait_time)
                    continue
                raise

        raise SystemOperationException("Apollo request failed after retries")

    async def search_company(self, company_name: str) -> Optional[Dict[str, Any]]:
        """
        Search for company by name using Apollo.io organization search.

        Uses the mixed_companies/search endpoint to search Apollo's full database.
        This is different from accounts/search which only searches your saved accounts.

        Returns:
            Company data with domain, or None if not found (but company exists)
            {
                "name": "Stripe",
                "domain": "stripe.com",
                "industry": "Technology",
                "size": 5000,
                "apollo_id": "abc123",
                "confidence": "high"
            }
        """
        data = await self._request_with_retry(
            "POST",
            "/mixed_companies/search",
            json={
                "q_organization_name": company_name,
                "page": 1,
                "per_page": 1  # Only need best match
            }
        )

        organizations = data.get("organizations", [])

        if organizations:
            org = organizations[0]

            domain = org.get("primary_domain")
            if not domain:
                website_url = org.get("website_url", "")
                if website_url:
                    domain = website_url.replace("https://", "").replace("http://", "")
                    domain = domain.replace("www.", "").split("/")[0]

            if not domain:
                app_logger.warning(f"Apollo found company but no domain: {company_name}")
                return None

            return {
                "name": org.get("name"),
                "domain": domain,
                "industry": org.get("industry"),
                "size": org.get("estimated_num_employees"),
                "apollo_id": org.get("id"),
                "confidence": "high"  # Apollo is authoritative
            }

        app_logger.info(f"Apollo found no results for company: {company_name}")
        return None

    async def search_organizations(
        self,
        query: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for organizations by name using Apollo.io.
        Returns multiple results. FREE - no credit tracking.

        Returns:
            List of company data with apollo_id, name, domain, etc.
        """
        try:
            result = await self._request_with_retry(
                "POST",
                "/mixed_companies/search",
                json={
                    "q_organization_name": query,
                    "page": 1,
                    "per_page": limit
                }
            )

            organizations = result.get("organizations", [])
            results = []

            for org in organizations:
                domain = org.get("primary_domain")
                if not domain:
                    website_url = org.get("website_url", "")
                    if website_url:
                        domain = website_url.replace("https://", "").replace("http://", "")
                        domain = domain.replace("www.", "").split("/")[0]

                if not domain:
                    continue

                results.append({
                    "apollo_id": org.get("id"),
                    "name": org.get("name"),
                    "domain": domain,
                    "industry": org.get("industry"),
                    "employee_count": org.get("estimated_num_employees"),
                    "city": org.get("city"),
                    "state": org.get("state"),
                    "country": org.get("country"),
                    "logo_url": org.get("logo_url"),
                })

            app_logger.info(f"Apollo search for '{query}' returned {len(results)} results")
            return results

        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Apollo organization search failed", e)

    # ============================================
    # ORGANIZATION ENDPOINTS (Credit-consuming)
    # ============================================

    async def enrich_organization(self, domain: str, user_id: str) -> Dict[str, Any]:
        """
        Enrich single organization by domain (uses 1 credit).

        Returns:
            Enriched organization data from Apollo
        """
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        await apollo_usage_tracker.check_quota_available(
            units_needed=1,
            user_id=user_id
        )

        result = await self._request_with_retry(
            "GET",
            "/organizations/enrich",
            params={"domain": domain}
        )

        await apollo_usage_tracker.track_usage(
            operation_type="enrich_organization",
            units_used=1,
            user_id=user_id,
            resource_type="company",
            metadata={"domain": domain}
        )

        return result

    async def bulk_enrich_organizations(
        self,
        domains: List[str],
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Enrich up to 10 organizations (uses N credits).

        Returns:
            List of enriched organization data
        """
        from melting.core.exceptions import ValidationException
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        if len(domains) > 10:
            raise ValidationException("Bulk enrich supports maximum 10 organizations")

        credits_needed = len(domains)

        await apollo_usage_tracker.check_quota_available(
            units_needed=credits_needed,
            user_id=user_id
        )

        result = await self._request_with_retry(
            "POST",
            "/organizations/bulk_enrich",
            json={"domains": domains}
        )

        await apollo_usage_tracker.track_usage(
            operation_type="bulk_enrich_organizations",
            units_used=credits_needed,
            user_id=user_id,
            resource_type="company",
            metadata={"domains": domains, "count": len(domains)}
        )

        return result.get("organizations", [])

    async def get_organization_job_postings(
        self,
        organization_id: str,
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get job postings for an organization (uses 1 credit).

        Returns:
            List of job postings
        """
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        await apollo_usage_tracker.check_quota_available(
            units_needed=1,
            user_id=user_id
        )

        result = await self._request_with_retry(
            "GET",
            f"/organizations/{organization_id}/job_postings"
        )

        await apollo_usage_tracker.track_usage(
            operation_type="get_job_postings",
            units_used=1,
            user_id=user_id,
            resource_type="job",
            metadata={"organization_id": organization_id}
        )

        return result.get("job_postings", [])

    # ============================================
    # PEOPLE ENDPOINTS
    # ============================================

    async def search_people(
        self,
        organization_ids: Optional[List[str]] = None,
        person_titles: Optional[List[str]] = None,
        person_locations: Optional[List[str]] = None,
        page: int = 1,
        per_page: int = 25
    ) -> Dict[str, Any]:
        """
        Search people in Apollo database (FREE - no credits).

        Returns basic info only (no emails/phones).
        Use enrich_person() to get contact details.

        Returns:
            {
                "people": [...],
                "pagination": {...}
            }
        """
        filters = {
            "page": page,
            "per_page": per_page
        }

        if organization_ids:
            filters["organization_ids"] = organization_ids

        if person_titles:
            filters["person_titles"] = person_titles

        if person_locations:
            filters["person_locations"] = person_locations

        # Note: Apollo deprecated /mixed_people/search, now uses /mixed_people/api_search
        result = await self._request_with_retry(
            "POST",
            "/mixed_people/api_search",
            json=filters
        )

        return result

    async def enrich_person(
        self,
        user_id: str,
        email: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        domain: Optional[str] = None,
        person_id: Optional[str] = None,
        reveal_personal_emails: bool = False,
        reveal_phone_number: bool = False
    ) -> Dict[str, Any]:
        """
        Enrich single person (uses 1 credit).

        Returns:
            Enriched person data with contact details
        """
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        await apollo_usage_tracker.check_quota_available(
            units_needed=1,
            user_id=user_id
        )

        params = {
            "reveal_personal_emails": reveal_personal_emails,
            "reveal_phone_number": reveal_phone_number
        }

        if person_id:
            params["id"] = person_id
        if email:
            params["email"] = email
        if first_name:
            params["first_name"] = first_name
        if last_name:
            params["last_name"] = last_name
        if domain:
            params["domain"] = domain

        result = await self._request_with_retry(
            "POST",
            "/people/match",
            json=params
        )

        person = result.get("person", {})

        # If no email was found, the enrichment was unsuccessful
        if person.get("email"):
            await apollo_usage_tracker.track_usage(
                operation_type="enrich_person",
                units_used=1,
                user_id=user_id,
                resource_type="contact",
                metadata={
                    "person_id": person_id,
                    "email": person.get("email"),
                    "reveal_personal_emails": reveal_personal_emails,
                    "reveal_phone_number": reveal_phone_number
                }
            )
        else:
            app_logger.info(
                f"Apollo enrichment returned no email for user {user_id}, "
                f"person_id={person_id}, name={first_name} {last_name} - no credit charged"
            )

        return person

    async def bulk_enrich_people(
        self,
        user_id: str,
        people: List[Dict[str, str]],
        reveal_personal_emails: bool = False,
        reveal_phone_number: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Enrich up to 10 people (uses N credits).

        Returns:
            List of enriched person data
        """
        from melting.core.exceptions import ValidationException
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        if len(people) > 10:
            raise ValidationException("Bulk enrich supports maximum 10 people")

        credits_needed = len(people)

        await apollo_usage_tracker.check_quota_available(
            units_needed=credits_needed,
            user_id=user_id
        )

        result = await self._request_with_retry(
            "POST",
            "/people/bulk_match",
            json={
                "people": people,
                "reveal_personal_emails": reveal_personal_emails,
                "reveal_phone_number": reveal_phone_number
            }
        )

        await apollo_usage_tracker.track_usage(
            operation_type="bulk_enrich_people",
            units_used=credits_needed,
            user_id=user_id,
            resource_type="contact",
            metadata={
                "count": len(people),
                "reveal_personal_emails": reveal_personal_emails,
                "reveal_phone_number": reveal_phone_number
            }
        )

        return result.get("matches", [])


apollo_client = ApolloClient()
