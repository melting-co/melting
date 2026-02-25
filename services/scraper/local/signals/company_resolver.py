"""
Company Resolver - Resolve company names/domains to company_ids via backend API.

Calls POST /api/internal/companies/resolve to look up or create companies
before uploading signals, so signals arrive pre-linked.

Usage:
    resolver = CompanyResolver(api_base_url="http://localhost:8000", api_token="secret")
    signals = await resolver.resolve_batch(signals)
    # Each signal now has company_id attached (or omitted if resolution failed)
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

RESOLVE_DELAY_SECONDS = 0.1  # 100ms between calls to respect Apollo rate limits


@dataclass
class ResolveResult:
    """Result from the backend company resolution endpoint."""

    company_id: str
    created: bool
    company_data: dict


class CompanyResolver:
    """
    Resolves company names/domains to company_ids via the backend API.

    Maintains an in-memory cache per run to avoid redundant API calls for the
    same company appearing in multiple signals.

    Failures are logged as warnings and the signal is uploaded without
    company_id — the backend's existing processing step can still link it.
    """

    def __init__(self, api_base_url: str, api_token: str, timeout: float = 30.0):
        self.api_base_url = api_base_url.rstrip("/")
        self.api_token = api_token
        self.timeout = timeout
        self._cache: dict[str, ResolveResult] = {}  # cache_key -> result

    async def resolve(self, domain: Optional[str], name: str) -> Optional[ResolveResult]:
        """
        Resolve a company to its ID, creating via Apollo if needed.

        Returns None on any error so callers can continue without a company_id.
        """
        cache_key = self._cache_key(domain, name)
        if cache_key in self._cache:
            logger.debug(f"Cache hit for {cache_key!r}")
            return self._cache[cache_key]

        url = f"{self.api_base_url}/api/internal/companies/resolve"
        payload = {"name": name}
        if domain:
            payload["domain"] = domain

        try:
            await asyncio.sleep(RESOLVE_DELAY_SECONDS)
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    url,
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self.api_token}",
                        "Content-Type": "application/json",
                    },
                )

            if response.status_code == 400:
                logger.warning(
                    f"Cannot resolve company {name!r} (domain={domain!r}): "
                    f"{response.text[:200]}"
                )
                return None

            response.raise_for_status()
            data = response.json()

            result = ResolveResult(
                company_id=data["company_id"],
                created=data["created"],
                company_data=data["company"],
            )
            self._cache[cache_key] = result

            action = "created" if result.created else "resolved"
            logger.debug(f"Company {action}: {name!r} -> {result.company_id}")
            return result

        except httpx.HTTPStatusError as e:
            logger.warning(f"HTTP error resolving company {name!r}: {e}")
            return None
        except httpx.RequestError as e:
            logger.warning(f"Request error resolving company {name!r}: {e}")
            return None

    async def resolve_batch(self, signals: list[dict]) -> list[dict]:
        """
        Resolve companies for all signals and attach company_id where possible.

        Signals whose company cannot be resolved are passed through unchanged
        (without company_id). Adds 100ms delay between API calls.
        """
        resolved_signals = []

        for signal in signals:
            domain = signal.get("company_domain") or None
            name = signal.get("company_name")

            if not name:
                resolved_signals.append(signal)
                continue

            result = await self.resolve(domain=domain, name=name)

            if result:
                signal = {**signal, "company_id": result.company_id}

            resolved_signals.append(signal)

        linked = sum(1 for s in resolved_signals if s.get("company_id"))
        logger.info(
            f"resolve_batch: {len(signals)} signals, {linked} linked, "
            f"{len(signals) - linked} unlinked"
        )
        return resolved_signals

    def _cache_key(self, domain: Optional[str], name: str) -> str:
        """Cache key: prefer domain (normalised), fall back to normalised name."""
        if domain:
            return f"domain:{domain.strip().lower()}"
        return f"name:{name.strip().lower()}"
