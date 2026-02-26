"""
Local Company Resolver - Resolve signals to companies using local cache + Apollo.

Resolution flow:
1. Check local company cache (synced from production)
2. If not found, search Apollo by company name
3. If Apollo finds domain, add to local cache for future lookups
4. Attach company_id to signal if resolved

This eliminates the need to call the production API during resolution,
enabling fully offline signal processing.

Usage:
    cache = CompanyCache()
    apollo = LocalApolloClient()
    resolver = LocalResolver(cache, apollo)

    resolved = await resolver.resolve_batch(signals)
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass
from typing import Optional

from .apollo_client import ApolloAPIError, ApolloAuthError, ApolloRateLimitError, LocalApolloClient
from .company_cache import CompanyCache

logger = logging.getLogger(__name__)

RESOLVE_DELAY_SECONDS = 0.1  # 100ms between Apollo calls


@dataclass
class ResolveResult:
    """Result from company resolution."""

    company_id: str
    domain: str
    name: str
    source: str  # "cache" or "apollo"
    created: bool  # True if newly discovered via Apollo
    # Basic company data for backend upsert
    apollo_id: Optional[str] = None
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

    def to_company_payload(self) -> dict:
        """Convert to company payload for backend upsert."""
        payload = {
            "name": self.name,
            "domain": self.domain,
            "apollo_id": self.apollo_id,
            "industry": self.industry,
            "employee_count": self.employee_count,
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "logo_url": self.logo_url,
            "website": self.website,
            "description": self.description,
        }
        # Build enrichment dict for JSONB storage
        enrichment = {}
        if self.revenue:
            enrichment["revenue"] = self.revenue
        if self.funding_stage:
            enrichment["funding_stage"] = self.funding_stage
        if self.funding_total:
            enrichment["funding_total"] = self.funding_total
        if self.phone:
            enrichment["phone"] = self.phone
        if self.technologies:
            enrichment["technologies"] = self.technologies
        if self.linkedin_url:
            enrichment["linkedin_url"] = self.linkedin_url
        if enrichment:
            payload["enrichment"] = enrichment
        return payload


class LocalResolver:
    """
    Resolves company names/domains to company_ids using local cache and Apollo.

    Flow:
    1. Try cache lookup by domain (most reliable)
    2. Try cache lookup by name (fallback)
    3. If not in cache, search Apollo by company name
    4. If Apollo finds a domain, add to cache with generated UUID
    5. Signal gets uploaded with company_id; backend upserts by domain
    """

    def __init__(
        self,
        cache: CompanyCache,
        apollo: LocalApolloClient,
        create_local_companies: bool = True,
    ):
        self.cache = cache
        self.apollo = apollo
        self.create_local_companies = create_local_companies

        # In-memory cache for this run (avoids repeated Apollo calls)
        self._session_cache: dict[str, ResolveResult] = {}

    async def resolve(
        self,
        domain: Optional[str],
        name: str,
    ) -> Optional[ResolveResult]:
        """
        Resolve a company to its ID.

        Returns None if company cannot be resolved.
        """
        cache_key = self._cache_key(domain, name)

        # Check session cache first
        if cache_key in self._session_cache:
            logger.debug(f"Session cache hit: {cache_key}")
            return self._session_cache[cache_key]

        # Try local cache by domain
        if domain:
            company = self.cache.lookup_by_domain(domain)
            if company:
                result = ResolveResult(
                    company_id=company["id"],
                    domain=company["domain"],
                    name=company["name"],
                    source="cache",
                    created=False,
                    apollo_id=company.get("apollo_id"),
                    industry=company.get("industry"),
                    employee_count=company.get("employee_count"),
                    city=company.get("city"),
                    state=company.get("state"),
                    country=company.get("country"),
                    logo_url=company.get("logo_url"),
                    website=company.get("website"),
                    description=company.get("description"),
                    revenue=company.get("revenue"),
                    funding_stage=company.get("funding_stage"),
                    funding_total=company.get("funding_total"),
                    phone=company.get("phone"),
                    technologies=company.get("technologies"),
                    linkedin_url=company.get("linkedin_url"),
                )
                self._session_cache[cache_key] = result
                return result

        # Try local cache by name
        if name:
            company = self.cache.lookup_by_name(name)
            if company:
                result = ResolveResult(
                    company_id=company["id"],
                    domain=company["domain"],
                    name=company["name"],
                    source="cache",
                    created=False,
                    apollo_id=company.get("apollo_id"),
                    industry=company.get("industry"),
                    employee_count=company.get("employee_count"),
                    city=company.get("city"),
                    state=company.get("state"),
                    country=company.get("country"),
                    logo_url=company.get("logo_url"),
                    website=company.get("website"),
                    description=company.get("description"),
                    revenue=company.get("revenue"),
                    funding_stage=company.get("funding_stage"),
                    funding_total=company.get("funding_total"),
                    phone=company.get("phone"),
                    technologies=company.get("technologies"),
                    linkedin_url=company.get("linkedin_url"),
                )
                self._session_cache[cache_key] = result
                return result

        # Not in cache - try Apollo
        if not self.create_local_companies:
            logger.debug(f"Not in cache, Apollo disabled: {name}")
            return None

        try:
            await asyncio.sleep(RESOLVE_DELAY_SECONDS)
            apollo_result = await self.apollo.search_company(name)

            if apollo_result is None:
                logger.debug(f"Apollo found nothing for: {name}")
                return None

            # Create company entry with full Apollo data
            local_id = str(uuid.uuid4())
            company_data = {
                "id": local_id,
                "name": apollo_result.name,
                "domain": apollo_result.domain,
                "apollo_id": apollo_result.apollo_id,
                "industry": apollo_result.industry,
                "employee_count": apollo_result.employee_count,
                "city": apollo_result.city,
                "state": apollo_result.state,
                "country": apollo_result.country,
                "logo_url": apollo_result.logo_url,
                "website": apollo_result.website,
                "description": apollo_result.description,
                "revenue": apollo_result.revenue,
                "funding_stage": apollo_result.funding_stage,
                "funding_total": apollo_result.funding_total,
                "phone": apollo_result.phone,
                "technologies": apollo_result.technologies,
                "linkedin_url": apollo_result.linkedin_url,
            }

            # Add to persistent cache
            self.cache.add_company(company_data)

            result = ResolveResult(
                company_id=local_id,
                domain=apollo_result.domain,
                name=apollo_result.name,
                source="apollo",
                created=True,
                apollo_id=apollo_result.apollo_id,
                industry=apollo_result.industry,
                employee_count=apollo_result.employee_count,
                city=apollo_result.city,
                state=apollo_result.state,
                country=apollo_result.country,
                logo_url=apollo_result.logo_url,
                website=apollo_result.website,
                description=apollo_result.description,
                revenue=apollo_result.revenue,
                funding_stage=apollo_result.funding_stage,
                funding_total=apollo_result.funding_total,
                phone=apollo_result.phone,
                technologies=apollo_result.technologies,
                linkedin_url=apollo_result.linkedin_url,
            )
            self._session_cache[cache_key] = result

            logger.info(f"Apollo resolved: {name} -> {apollo_result.domain} ({local_id})")
            return result

        except (ApolloRateLimitError, ApolloAuthError) as e:
            logger.error(f"Apollo error resolving {name}: {e}")
            raise
        except ApolloAPIError as e:
            logger.warning(f"Apollo API error for {name}: {e}")
            return None

    async def resolve_batch(self, signals: list[dict]) -> list[dict]:
        """
        Resolve companies for all signals and attach company_id where possible.

        Signals whose company cannot be resolved are passed through unchanged.
        """
        resolved_signals = []
        stats = {"total": 0, "cache_hits": 0, "apollo_hits": 0, "unresolved": 0}

        for signal in signals:
            stats["total"] += 1
            domain = signal.get("company_domain")
            name = signal.get("company_name")

            if not name:
                resolved_signals.append(signal)
                stats["unresolved"] += 1
                continue

            result = await self.resolve(domain=domain, name=name)

            if result:
                signal = {
                    **signal,
                    "company_id": result.company_id,
                    "company_domain": result.domain,  # May be updated from Apollo
                }
                if result.source == "cache":
                    stats["cache_hits"] += 1
                else:
                    stats["apollo_hits"] += 1
            else:
                stats["unresolved"] += 1

            resolved_signals.append(signal)

        logger.info(
            f"resolve_batch: {stats['total']} signals, "
            f"{stats['cache_hits']} cache hits, "
            f"{stats['apollo_hits']} Apollo hits, "
            f"{stats['unresolved']} unresolved"
        )
        return resolved_signals

    def get_stats(self) -> dict:
        """Get resolver statistics for current session."""
        cache_stats = self.cache.get_stats()
        return {
            "session_cache_size": len(self._session_cache),
            "company_cache": cache_stats,
        }

    def get_resolved_companies(self) -> list[dict]:
        """
        Get all unique companies resolved in this session.

        Returns company payloads suitable for backend upsert.
        Deduped by domain.
        """
        seen_domains: set[str] = set()
        companies: list[dict] = []

        for result in self._session_cache.values():
            if result.domain and result.domain not in seen_domains:
                seen_domains.add(result.domain)
                companies.append(result.to_company_payload())

        return companies

    def _cache_key(self, domain: Optional[str], name: str) -> str:
        """Generate cache key for session cache."""
        if domain:
            return f"domain:{domain.strip().lower()}"
        return f"name:{name.strip().lower()}"
