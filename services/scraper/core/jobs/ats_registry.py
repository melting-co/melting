"""
ATS Registry Pattern

Provides a pluggable registry for ATS (Applicant Tracking System) clients.
Adding a new ATS only requires:
1. Creating a client that implements ATSClient
2. Registering it with the registry

This replaces the hardcoded ATS loop in job_fetcher.py.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple

from core.logging import logger


class ATSClient(ABC):
    """
    Abstract base class for ATS API clients.

    Each ATS implementation must provide:
    - name: Unique identifier (e.g., "ashby", "lever", "greenhouse")
    - build_url: Construct job board URL from company slug
    - fetch_jobs: Fetch jobs from the ATS API
    - normalize_jobs: Convert ATS-specific format to standard format
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this ATS."""
        pass

    @abstractmethod
    def build_url(self, slug: str) -> str:
        """Build the canonical job board URL for a company slug."""
        pass

    @abstractmethod
    async def fetch_jobs(self, url: str) -> Dict:
        """
        Fetch jobs from the ATS API.

        Args:
            url: Job board URL

        Returns:
            Dict with:
                - total_jobs: Number of jobs found
                - jobs: List of raw job dicts from API
                - redirected_to: (optional) Redirect URL if ATS redirected

        Raises:
            Exception: On API errors (404 should return empty result, not raise)
        """
        pass

    @abstractmethod
    def normalize_jobs(self, jobs: List[dict], slug: str) -> List[dict]:
        """
        Convert ATS-specific job format to standard format.

        Args:
            jobs: Raw jobs from fetch_jobs()
            slug: Company slug (for building URLs if needed)

        Returns:
            List of normalized job dicts with fields:
                - title: Job title
                - application_url: URL to apply
                - location: Location string
                - department: Department name (optional)
                - employment_type: Full-time/Part-time/Contract (optional)
                - remote_status: Remote work info (optional)
        """
        pass


class ATSRegistry:
    """
    Registry of ATS clients for job discovery.

    Usage:
        registry = ATSRegistry()
        registry.register(AshbyATSClient())
        registry.register(LeverATSClient())

        # Discover jobs across all registered ATS
        result = await registry.discover_jobs(["openai", "open-ai"], "openai.com")
        if result:
            ats_name, url, jobs = result
    """

    def __init__(self):
        self._clients: Dict[str, ATSClient] = {}

    def register(self, client: ATSClient) -> None:
        """Register an ATS client."""
        self._clients[client.name] = client
        logger.info(f"Registered ATS client: {client.name}")

    def get_client(self, name: str) -> Optional[ATSClient]:
        """Get a registered client by name."""
        return self._clients.get(name)

    def list_clients(self) -> List[str]:
        """List all registered ATS names."""
        return list(self._clients.keys())

    async def discover_jobs(
        self,
        slugs: List[str],
        domain: Optional[str] = None,
    ) -> Optional[Tuple[str, str, List[dict]]]:
        """
        Try all registered ATS clients to discover jobs.

        Iterates through slugs and ATS clients, returning on first match.

        Args:
            slugs: List of possible company slugs to try
            domain: Company domain (for logging)

        Returns:
            Tuple of (ats_name, url, normalized_jobs) or None if not found
        """
        logger.info(f"ATS discovery for domain={domain} with slugs: {slugs}")

        for slug in slugs:
            for name, client in self._clients.items():
                url = client.build_url(slug)
                try:
                    result = await client.fetch_jobs(url)

                    # Check if ATS returned jobs
                    if result["total_jobs"] > 0:
                        jobs = client.normalize_jobs(result["jobs"], slug)
                        logger.info(
                            f"ATS discovery found {name} for slug={slug}: "
                            f"{url} ({len(jobs)} jobs)"
                        )
                        return (name, url, jobs)

                except Exception as e:
                    logger.debug(f"{name} API failed for {slug}: {e}")
                    continue

        logger.info(f"ATS discovery found no match for domain={domain}")
        return None

    async def fetch_from_known_ats(
        self,
        ats_name: str,
        slug: str,
    ) -> Optional[Tuple[str, List[dict], Optional[str]]]:
        """
        Fetch jobs from a known ATS type.

        Args:
            ats_name: Name of the ATS ("ashby", "lever", "greenhouse")
            slug: Company slug

        Returns:
            Tuple of (url, normalized_jobs, redirected_to) or None if failed
        """
        client = self._clients.get(ats_name)
        if not client:
            logger.warning(f"Unknown ATS type: {ats_name}")
            return None

        url = client.build_url(slug)
        result = await client.fetch_jobs(url)

        # Check for redirect (company doesn't use this ATS)
        if result.get("redirected_to"):
            return (url, [], result["redirected_to"])

        jobs = client.normalize_jobs(result["jobs"], slug)
        return (url, jobs, None)
