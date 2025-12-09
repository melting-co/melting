"""
Apollo.io API Client

Handles company search and enrichment via Apollo.io API.
"""
import asyncio
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx

from melting.core.infrastructure.logging import app_logger
from melting.core.exceptions import SystemOperationException


class ApolloClient:
    """Client for Apollo.io API operations"""

    def __init__(self):
        self.api_key = os.getenv("APOLLO_API_KEY")
        self.base_url = "https://api.apollo.io/api/v1"

        # Rate limiting (prevent API bans)
        self._request_times: List[datetime] = []
        self._rate_limit_per_minute = 50  # Adjust based on your Apollo plan

    async def _enforce_rate_limit(self):
        """
        Enforce rate limiting by tracking requests per minute.
        Sleeps if needed to stay under the limit.
        """
        now = datetime.now()
        one_minute_ago = now - timedelta(minutes=1)

        # Remove timestamps older than 1 minute
        self._request_times = [t for t in self._request_times if t > one_minute_ago]

        # If at limit, sleep until oldest request is 1 minute old
        if len(self._request_times) >= self._rate_limit_per_minute:
            oldest = self._request_times[0]
            sleep_seconds = (oldest + timedelta(minutes=1) - now).total_seconds()
            if sleep_seconds > 0:
                app_logger.warning(f"Apollo rate limit reached. Sleeping for {sleep_seconds:.1f}s")
                await asyncio.sleep(sleep_seconds)

        # Add current timestamp
        self._request_times.append(now)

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

        Returns:
            Response JSON data

        Raises:
            SystemOperationException: If request fails
        """
        await self._enforce_rate_limit()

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
                    # Log error details for debugging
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

    async def search_company(self, company_name: str) -> Optional[Dict[str, Any]]:
        """
        Search for company by name using Apollo.io organization search.

        Uses the mixed_companies/search endpoint to search Apollo's full database.
        This is different from accounts/search which only searches your saved accounts.

        Args:
            company_name: Company name to search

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

        Raises:
            SystemOperationException: If API call fails, rate limit hit, or invalid API key
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.base_url}/mixed_companies/search",
                    headers={
                        "X-Api-Key": self.api_key,
                        "Content-Type": "application/json"
                    },
                    json={
                        "q_organization_name": company_name,
                        "page": 1,
                        "per_page": 1  # Only need best match
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    organizations = data.get("organizations", [])

                    if organizations:
                        org = organizations[0]

                        # Extract domain - try primary_domain first, fallback to website_url
                        domain = org.get("primary_domain")
                        if not domain:
                            website_url = org.get("website_url", "")
                            if website_url:
                                # Extract domain from URL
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

                    # No results found - this is OK, just means company not in Apollo DB
                    app_logger.info(f"Apollo found no results for company: {company_name}")
                    return None

                elif response.status_code == 429:
                    # Rate limit hit - FAIL FAST
                    raise SystemOperationException("Apollo API rate limit exceeded")

                elif response.status_code == 401:
                    # Invalid API key - FAIL FAST
                    raise SystemOperationException("Apollo API key invalid or expired")

                else:
                    # Any other error - FAIL FAST
                    raise SystemOperationException(
                        f"Apollo API returned error status {response.status_code}"
                    )

        except httpx.TimeoutException as e:
            raise SystemOperationException("Apollo API request timed out", e)
        except httpx.HTTPError as e:
            raise SystemOperationException("Apollo API request failed", e)
        except SystemOperationException:
            # Re-raise our own exceptions (rate limit, invalid key, etc.)
            raise
        except Exception as e:
            raise SystemOperationException("Apollo company search failed", e)

    async def search_organizations(
        self,
        query: str,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for organizations by name using Apollo.io.
        Returns multiple results. FREE - no credit tracking.

        Args:
            query: Company name to search
            limit: Maximum number of results to return (default 10)

        Returns:
            List of company data with apollo_id, name, domain, etc.

        Raises:
            SystemOperationException: If API call fails
        """
        try:
            result = await self._rate_limited_request(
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
                # Extract domain - try primary_domain first, fallback to website_url
                domain = org.get("primary_domain")
                if not domain:
                    website_url = org.get("website_url", "")
                    if website_url:
                        domain = website_url.replace("https://", "").replace("http://", "")
                        domain = domain.replace("www.", "").split("/")[0]

                # Skip companies without domain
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

    async def enrich_organization(self, domain: str) -> Dict[str, Any]:
        """
        Enrich single organization by domain.
        FREE - no credit tracking for company search flow.

        Args:
            domain: Company domain (e.g., 'stripe.com')

        Returns:
            Enriched organization data from Apollo

        Raises:
            SystemOperationException: If API request fails
        """
        result = await self._rate_limited_request(
            "GET",
            "/organizations/enrich",
            params={"domain": domain}
        )

        return result

    async def bulk_enrich_organizations(
        self,
        domains: List[str],
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        Enrich up to 10 organizations (uses N credits).

        Args:
            domains: List of company domains (max 10)
            user_id: User making the request

        Returns:
            List of enriched organization data

        Raises:
            ValidationException: If insufficient credits or too many domains
            SystemOperationException: If API request fails
        """
        from melting.core.exceptions import ValidationException
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        if len(domains) > 10:
            raise ValidationException("Bulk enrich supports maximum 10 organizations")

        credits_needed = len(domains)

        # CHECK credits before making request
        await apollo_usage_tracker.check_quota_available(
            units_needed=credits_needed,
            user_id=user_id
        )

        # Make request
        result = await self._rate_limited_request(
            "POST",
            "/organizations/bulk_enrich",
            json={"domains": domains}
        )

        # TRACK usage after success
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

        Args:
            organization_id: Apollo organization ID
            user_id: User making the request

        Returns:
            List of job postings

        Raises:
            ValidationException: If insufficient credits
            SystemOperationException: If API request fails
        """
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        # CHECK credits before making request
        await apollo_usage_tracker.check_quota_available(
            units_needed=1,
            user_id=user_id
        )

        # Make request
        result = await self._rate_limited_request(
            "GET",
            f"/organizations/{organization_id}/job_postings"
        )

        # TRACK usage after success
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

        Args:
            organization_ids: Filter by Apollo organization IDs
            person_titles: Filter by job titles
            person_locations: Filter by locations
            page: Page number
            per_page: Results per page (max 100)

        Returns:
            {
                "people": [...],
                "pagination": {...}
            }

        Raises:
            SystemOperationException: If API request fails
        """
        # Build filters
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

        # Make request (NO credit checking - search is free)
        result = await self._rate_limited_request(
            "POST",
            "/mixed_people/search",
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

        Args:
            user_id: User making the request
            email: Person's email address
            first_name: Person's first name
            last_name: Person's last name
            domain: Company domain
            person_id: Apollo person ID (from search results)
            reveal_personal_emails: Include personal emails
            reveal_phone_number: Include phone numbers

        Returns:
            Enriched person data with contact details

        Raises:
            ValidationException: If insufficient credits
            SystemOperationException: If API request fails
        """
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        # CHECK credits before making request
        await apollo_usage_tracker.check_quota_available(
            units_needed=1,
            user_id=user_id
        )

        # Build request params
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

        # Make request
        result = await self._rate_limited_request(
            "POST",
            "/people/match",
            json=params
        )

        # TRACK usage after success
        await apollo_usage_tracker.track_usage(
            operation_type="enrich_person",
            units_used=1,
            user_id=user_id,
            resource_type="contact",
            metadata={
                "person_id": person_id,
                "email": email,
                "reveal_personal_emails": reveal_personal_emails,
                "reveal_phone_number": reveal_phone_number
            }
        )

        return result.get("person", {})

    async def bulk_enrich_people(
        self,
        user_id: str,
        people: List[Dict[str, str]],
        reveal_personal_emails: bool = False,
        reveal_phone_number: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Enrich up to 10 people (uses N credits).

        Args:
            user_id: User making the request
            people: List of person identifiers (max 10)
                    Each dict should have: email, first_name, last_name, domain, or person_id
            reveal_personal_emails: Include personal emails
            reveal_phone_number: Include phone numbers

        Returns:
            List of enriched person data

        Raises:
            ValidationException: If insufficient credits or too many people
            SystemOperationException: If API request fails
        """
        from melting.core.exceptions import ValidationException
        from melting.core.usage_tracking.apollo_usage_tracker import (
            apollo_usage_tracker,
        )

        if len(people) > 10:
            raise ValidationException("Bulk enrich supports maximum 10 people")

        credits_needed = len(people)

        # CHECK credits before making request
        await apollo_usage_tracker.check_quota_available(
            units_needed=credits_needed,
            user_id=user_id
        )

        # Make request
        result = await self._rate_limited_request(
            "POST",
            "/people/bulk_match",
            json={
                "people": people,
                "reveal_personal_emails": reveal_personal_emails,
                "reveal_phone_number": reveal_phone_number
            }
        )

        # TRACK usage after success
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


# Singleton instance
apollo_client = ApolloClient()
