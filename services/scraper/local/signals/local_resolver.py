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


class LocalResolver:
    """
    Resolves company names/domains to company_ids using local cache and Apollo.

    Flow:
    1. Try cache lookup by domain (most reliable)
    2. Try cache lookup by name (fallback)
    3. If not in cache, search Apollo by company name
    4. If Apollo finds a domain, add to cache with temporary local ID
    5. Signal gets uploaded with company_id; backend reconciles IDs

    Local IDs use "local:" prefix to distinguish from production UUIDs.
    Production will match by domain/name and link to real company records.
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

            # Create local company entry
            local_id = f"local:{uuid.uuid4()}"
            company_data = {
                "id": local_id,
                "name": apollo_result.name,
                "domain": apollo_result.domain,
                "apollo_id": apollo_result.apollo_id,
            }

            # Add to persistent cache
            self.cache.add_company(company_data)

            result = ResolveResult(
                company_id=local_id,
                domain=apollo_result.domain,
                name=apollo_result.name,
                source="apollo",
                created=True,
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

    def _cache_key(self, domain: Optional[str], name: str) -> str:
        """Generate cache key for session cache."""
        if domain:
            return f"domain:{domain.strip().lower()}"
        return f"name:{name.strip().lower()}"
