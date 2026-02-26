"""
Apollo Client (Local) - Standalone Apollo.io client for local signal processing.

Simplified version of the backend Apollo client without backend dependencies
(no app_logger, no usage tracking). Used for company enrichment during local
signal resolution.

Usage:
    client = LocalApolloClient()
    result = await client.search_company("Stripe")
    if result:
        print(result["domain"])  # stripe.com
"""

import asyncio
import logging
import os
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

# Rate limit: 50 requests per minute (same as backend)
RATE_LIMIT_REQUESTS = 50
RATE_LIMIT_WINDOW_SECONDS = 60


@dataclass
class CompanyResult:
    """Result from Apollo company search."""

    apollo_id: str
    name: str
    domain: str
    # Basic fields
    industry: Optional[str] = None
    employee_count: Optional[int] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    logo_url: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None
    # Enrichment fields (stored in JSONB on backend)
    revenue: Optional[str] = None
    funding_stage: Optional[str] = None
    funding_total: Optional[int] = None
    phone: Optional[str] = None
    technologies: Optional[list[str]] = None
    linkedin_url: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dict for storage."""
        return {
            "apollo_id": self.apollo_id,
            "name": self.name,
            "domain": self.domain,
            "industry": self.industry,
            "employee_count": self.employee_count,
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "logo_url": self.logo_url,
            "website": self.website,
            "description": self.description,
            "revenue": self.revenue,
            "funding_stage": self.funding_stage,
            "funding_total": self.funding_total,
            "phone": self.phone,
            "technologies": self.technologies,
            "linkedin_url": self.linkedin_url,
        }


class LocalApolloClient:
    """
    Standalone Apollo.io client for local signal processing.

    Rate-limited to 50 requests per minute. Provides company search
    and enrichment without backend dependencies.
    """

    def __init__(self, api_key: Optional[str] = None, timeout: float = 30.0):
        self.api_key = api_key or os.getenv("APOLLO_API_KEY")
        self.base_url = os.getenv("APOLLO_BASE_URL", "https://api.apollo.io/api/v1")
        self.timeout = timeout

        # Simple token bucket rate limiter
        self._tokens = RATE_LIMIT_REQUESTS
        self._last_refill = asyncio.get_event_loop().time() if asyncio.get_event_loop().is_running() else 0

    async def _acquire_token(self) -> None:
        """Acquire a rate limit token, waiting if necessary."""
        loop = asyncio.get_event_loop()
        now = loop.time()

        # Refill tokens based on elapsed time
        elapsed = now - self._last_refill
        refill = int(elapsed * RATE_LIMIT_REQUESTS / RATE_LIMIT_WINDOW_SECONDS)
        if refill > 0:
            self._tokens = min(RATE_LIMIT_REQUESTS, self._tokens + refill)
            self._last_refill = now

        # Wait if no tokens available
        while self._tokens <= 0:
            wait_time = RATE_LIMIT_WINDOW_SECONDS / RATE_LIMIT_REQUESTS
            logger.debug(f"Rate limit: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
            self._tokens += 1

        self._tokens -= 1

    async def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs: Any,
    ) -> dict:
        """Make rate-limited request to Apollo API."""
        if not self.api_key:
            raise ValueError("APOLLO_API_KEY not set")

        await self._acquire_token()

        url = f"{self.base_url}{endpoint}"
        logger.debug(f"Apollo request: {method} {endpoint}")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.request(
                method,
                url,
                headers={
                    "X-Api-Key": self.api_key,
                    "Content-Type": "application/json",
                },
                **kwargs,
            )

            if response.status_code == 200:
                return response.json()

            if response.status_code == 429:
                raise ApolloRateLimitError("Apollo API rate limit exceeded")

            if response.status_code == 401:
                raise ApolloAuthError("Apollo API key invalid or expired")

            error_body = response.text[:500]
            logger.error(f"Apollo API error {response.status_code}: {error_body}")
            raise ApolloAPIError(f"Apollo API returned {response.status_code}: {error_body}")

    async def search_company(self, company_name: str) -> Optional[CompanyResult]:
        """
        Search for a company by name.

        Returns the best match with domain, or None if not found.
        This is a FREE operation (no Apollo credits consumed).
        """
        try:
            data = await self._request(
                "POST",
                "/mixed_companies/search",
                json={
                    "q_organization_name": company_name,
                    "page": 1,
                    "per_page": 1,
                },
            )
        except (ApolloRateLimitError, ApolloAuthError):
            raise
        except ApolloAPIError as e:
            logger.warning(f"Apollo search failed for {company_name!r}: {e}")
            return None

        organizations = data.get("organizations", [])
        if not organizations:
            logger.debug(f"Apollo: no results for {company_name!r}")
            return None

        org = organizations[0]
        domain = self._extract_domain(org)

        if not domain:
            logger.warning(f"Apollo found {company_name!r} but no domain")
            return None

        return CompanyResult(
            apollo_id=org["id"],
            name=org.get("name", company_name),
            domain=domain,
            industry=org.get("industry"),
            employee_count=org.get("estimated_num_employees"),
            city=org.get("city"),
            state=org.get("state"),
            country=org.get("country"),
            logo_url=org.get("logo_url"),
            website=org.get("website_url"),
            description=org.get("short_description"),
            revenue=org.get("estimated_annual_revenue"),
            funding_stage=org.get("funding_stage"),
            funding_total=org.get("total_funding"),
            phone=org.get("phone"),
            technologies=org.get("technologies"),
            linkedin_url=org.get("linkedin_url"),
        )

    async def enrich_by_domain(self, domain: str) -> Optional[CompanyResult]:
        """
        Enrich a company by domain.

        This is a FREE operation (no Apollo credits consumed for org enrichment).
        """
        try:
            data = await self._request(
                "GET",
                "/organizations/enrich",
                params={"domain": domain},
            )
        except (ApolloRateLimitError, ApolloAuthError):
            raise
        except ApolloAPIError as e:
            logger.warning(f"Apollo enrich failed for {domain!r}: {e}")
            return None

        org = data.get("organization")
        if not org:
            logger.debug(f"Apollo: no enrichment data for {domain!r}")
            return None

        return CompanyResult(
            apollo_id=org["id"],
            name=org.get("name", ""),
            domain=domain,
            industry=org.get("industry"),
            employee_count=org.get("estimated_num_employees"),
            city=org.get("city"),
            state=org.get("state"),
            country=org.get("country"),
            logo_url=org.get("logo_url"),
            website=org.get("website_url"),
            description=org.get("short_description"),
            revenue=org.get("estimated_annual_revenue"),
            funding_stage=org.get("funding_stage"),
            funding_total=org.get("total_funding"),
            phone=org.get("phone"),
            technologies=org.get("technologies"),
            linkedin_url=org.get("linkedin_url"),
        )

    def _extract_domain(self, org: dict) -> Optional[str]:
        """Extract and normalize domain from Apollo organization data."""
        domain = org.get("primary_domain")
        if domain:
            return self._normalize_domain(domain)

        website_url = org.get("website_url")
        if website_url:
            return self._normalize_domain(website_url)

        return None

    def _normalize_domain(self, url_or_domain: str) -> str:
        """Normalize a URL or domain to just the domain part."""
        s = url_or_domain.strip().lower()

        if s.startswith(("http://", "https://")):
            parsed = urlparse(s)
            s = parsed.netloc or s

        if s.startswith("www."):
            s = s[4:]

        return s.split("/")[0]


class ApolloAPIError(Exception):
    """Base exception for Apollo API errors."""


class ApolloRateLimitError(ApolloAPIError):
    """Raised when Apollo rate limit is exceeded."""


class ApolloAuthError(ApolloAPIError):
    """Raised when Apollo API key is invalid."""
