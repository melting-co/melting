"""
Company Cache - Local cache of companies synced from production.

Provides offline company lookup by domain/name for signal resolution,
reducing API calls and enabling fully local signal processing.

Cache file lives in services/scraper/local/signals/cache/companies.json (gitignored).

Usage:
    cache = CompanyCache()
    await cache.sync_from_prod()  # Pull latest from production

    result = cache.lookup("stripe.com")  # By domain
    if result:
        company_id = result["id"]

    # After Apollo enrichment, add new company to local cache
    cache.add_company({"id": "...", "name": "...", "domain": "..."})
"""

import json
import logging
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_CACHE_DIR = Path(__file__).parent / "cache"


@dataclass
class CachedCompany:
    """A company entry in the local cache."""

    id: str
    name: str
    domain: Optional[str]
    apollo_id: Optional[str]


class CompanyCache:
    """
    Local cache of companies synced from production.

    Provides fast offline lookup by domain (primary) and name (secondary).
    Cache is persisted to disk and survives restarts.

    Index structure:
    - domain_index: domain -> company_id (fast exact match)
    - name_index: lowercase_name -> company_id (fallback)
    - companies: company_id -> full company data
    """

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or _DEFAULT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_path = self.cache_dir / "companies.json"

        # In-memory indices
        self._companies: dict[str, dict] = {}  # id -> company data
        self._domain_index: dict[str, str] = {}  # domain -> id
        self._name_index: dict[str, str] = {}  # lowercase name -> id

        # Load existing cache
        self._load()

    def _load(self) -> None:
        """Load cache from disk into memory indices."""
        if not self.cache_path.exists():
            logger.debug("No company cache file, starting empty")
            return

        try:
            with open(self.cache_path) as f:
                data = json.load(f)

            companies = data["companies"]
            self._build_indices(companies)
            logger.info(f"Loaded {len(self._companies)} companies from cache")

        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.error(f"Company cache corrupted, starting fresh: {e}")
            self._companies = {}
            self._domain_index = {}
            self._name_index = {}

    def _build_indices(self, companies: list[dict]) -> None:
        """Build in-memory indices from company list."""
        self._companies = {}
        self._domain_index = {}
        self._name_index = {}

        for company in companies:
            company_id = company["id"]
            self._companies[company_id] = company

            domain = company.get("domain")
            if domain:
                normalized = self._normalize_domain(domain)
                self._domain_index[normalized] = company_id

            name = company.get("name")
            if name:
                normalized = name.strip().lower()
                # Don't overwrite if already present (first wins)
                if normalized not in self._name_index:
                    self._name_index[normalized] = company_id

    def _save(self) -> None:
        """Persist cache to disk atomically."""
        companies = list(self._companies.values())
        data = {
            "version": 1,
            "count": len(companies),
            "companies": companies,
        }

        # Atomic write
        fd, tmp_path = tempfile.mkstemp(dir=self.cache_dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, self.cache_path)
            logger.debug(f"Saved {len(companies)} companies to cache")
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError as cleanup_err:
                logger.warning(f"Could not clean up temp file {tmp_path}: {cleanup_err}")
            raise

    async def sync_from_prod(
        self,
        production_url: Optional[str] = None,
        webhook_secret: Optional[str] = None,
        timeout: float = 60.0,
    ) -> int:
        """
        Sync company cache from production via GET /api/internal/companies/export.

        Returns the number of companies synced.
        """
        url = production_url or os.getenv("PRODUCTION_URL")
        secret = webhook_secret or os.getenv("SCRAPER_WEBHOOK_SECRET")

        if not url:
            raise ValueError("PRODUCTION_URL not set")
        if not secret:
            raise ValueError("SCRAPER_WEBHOOK_SECRET not set")

        endpoint = f"{url.rstrip('/')}/api/internal/companies/export"
        logger.info(f"Syncing company cache from {endpoint}")

        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                endpoint,
                headers={"Authorization": f"Bearer {secret}"},
            )
            response.raise_for_status()

        data = response.json()
        companies = data["companies"]

        self._build_indices(companies)
        self._save()

        logger.info(f"Synced {len(companies)} companies from production")
        return len(companies)

    def lookup(self, domain: Optional[str] = None, name: Optional[str] = None) -> Optional[dict]:
        """
        Look up a company by domain (primary) or name (fallback).

        Returns the full company dict if found, None otherwise.
        """
        # Try domain first (more reliable)
        if domain:
            normalized = self._normalize_domain(domain)
            company_id = self._domain_index.get(normalized)
            if company_id:
                logger.debug(f"Cache hit by domain: {domain} -> {company_id}")
                return self._companies.get(company_id)

        # Fall back to name
        if name:
            normalized = name.strip().lower()
            company_id = self._name_index.get(normalized)
            if company_id:
                logger.debug(f"Cache hit by name: {name} -> {company_id}")
                return self._companies.get(company_id)

        logger.debug(f"Cache miss: domain={domain}, name={name}")
        return None

    def lookup_by_domain(self, domain: str) -> Optional[dict]:
        """Look up a company by domain only."""
        return self.lookup(domain=domain)

    def lookup_by_name(self, name: str) -> Optional[dict]:
        """Look up a company by name only."""
        return self.lookup(name=name)

    def add_company(self, company: dict) -> None:
        """
        Add a company to the local cache (e.g., after Apollo enrichment).

        Expects at minimum: id, name. domain is optional but recommended.
        Persists to disk immediately.
        """
        company_id = company.get("id")
        if not company_id:
            raise ValueError("Company must have an id")

        self._companies[company_id] = company

        domain = company.get("domain")
        if domain:
            normalized = self._normalize_domain(domain)
            self._domain_index[normalized] = company_id

        name = company.get("name")
        if name:
            normalized = name.strip().lower()
            if normalized not in self._name_index:
                self._name_index[normalized] = company_id

        self._save()
        logger.debug(f"Added company to cache: {company.get('name')} ({company_id})")

    def get_stats(self) -> dict:
        """Return cache statistics."""
        return {
            "total_companies": len(self._companies),
            "indexed_domains": len(self._domain_index),
            "indexed_names": len(self._name_index),
            "cache_path": str(self.cache_path),
        }

    def _normalize_domain(self, domain: str) -> str:
        """
        Normalize domain for consistent lookup.

        Handles full URLs, www prefixes, and case.
        """
        domain = domain.strip().lower()

        # Handle full URLs
        if domain.startswith(("http://", "https://")):
            parsed = urlparse(domain)
            domain = parsed.netloc or domain

        # Remove www prefix
        if domain.startswith("www."):
            domain = domain[4:]

        # Remove trailing slashes/paths
        domain = domain.split("/")[0]

        return domain

    def clear(self) -> None:
        """Clear the cache (both memory and disk)."""
        self._companies = {}
        self._domain_index = {}
        self._name_index = {}

        if self.cache_path.exists():
            self.cache_path.unlink()
            logger.info("Company cache cleared")
