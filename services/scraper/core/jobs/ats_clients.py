"""
ATS Client Implementations

Adapters that wrap existing ATS connectors to implement the ATSClient interface.
These allow the registry to work with existing client implementations.
"""

from typing import Dict, List, Optional

from connectors.ashby_client import ashby_client
from connectors.dover_client import dover_client
from connectors.greenhouse_client import greenhouse_client
from connectors.lever_client import lever_client
from connectors.yc_client import yc_client

from .ats_registry import ATSClient


class AshbyATSClient(ATSClient):
    """Ashby ATS client adapter."""

    @property
    def name(self) -> str:
        return "ashby"

    def build_url(self, slug: str) -> str:
        return f"https://jobs.ashbyhq.com/{slug}"

    async def fetch_jobs(self, url: str) -> Dict:
        return await ashby_client.fetch_jobs(url)

    def normalize_jobs(self, jobs: List[dict], slug: str) -> List[dict]:
        """Normalize Ashby job format to standard format."""
        normalized = []
        for job in jobs:
            location = job.get("location")
            if isinstance(location, dict):
                location = location.get("name")

            normalized.append({
                "title": job["title"],
                "application_url": job.get("hostedUrl") or f"https://jobs.ashbyhq.com/{slug}/{job['id']}",
                "location": location,
                "department": job.get("department"),
                "employment_type": job.get("employmentType"),
                "remote_status": None,
            })
        return normalized


class LeverATSClient(ATSClient):
    """Lever ATS client adapter."""

    @property
    def name(self) -> str:
        return "lever"

    def build_url(self, slug: str) -> str:
        return f"https://jobs.lever.co/{slug}"

    async def fetch_jobs(self, url: str) -> Dict:
        return await lever_client.fetch_jobs(url)

    def normalize_jobs(self, jobs: List[dict], slug: str) -> List[dict]:
        """Normalize Lever job format to standard format."""
        return [
            {
                "title": job["title"],
                "application_url": job["absolute_url"],
                "location": job.get("location"),
                "department": job.get("department"),
                "employment_type": job.get("employment_type"),
                "remote_status": job.get("workplace_type"),
            }
            for job in jobs
        ]


class GreenhouseATSClient(ATSClient):
    """Greenhouse ATS client adapter."""

    @property
    def name(self) -> str:
        return "greenhouse"

    def build_url(self, slug: str) -> str:
        return f"https://job-boards.greenhouse.io/{slug}"

    async def fetch_jobs(self, url: str) -> Dict:
        return await greenhouse_client.fetch_all_jobs(url)

    def normalize_jobs(self, jobs: List[dict], slug: str) -> List[dict]:
        """Normalize Greenhouse job format to standard format."""
        normalized = []
        for job in jobs:
            # Greenhouse API returns location as {"name": "Remote"}
            location = job["location"]
            location_name = location["name"] if location else None

            normalized.append({
                "title": job["title"],
                "application_url": job["absolute_url"],
                "location": location_name,
                "department": None,  # Not in API response
                "employment_type": None,
                "remote_status": None,
            })
        return normalized


class YCATSClient(ATSClient):
    """Y Combinator ATS client adapter."""

    @property
    def name(self) -> str:
        return "yc"

    def build_url(self, slug: str) -> str:
        return f"https://www.ycombinator.com/companies/{slug}/jobs"

    async def fetch_jobs(self, url: str) -> Dict:
        return await yc_client.fetch_jobs(url)

    def normalize_jobs(self, jobs: List[dict], slug: str) -> List[dict]:
        """Normalize YC job format to standard format."""
        normalized = []
        for job in jobs:
            # Build scraper_metadata with YC-specific fields
            # Uses existing scraper_metadata JSONB column in jobs table
            scraper_metadata = {}
            if job.get("salaryRange"):
                scraper_metadata["salary_range"] = job["salaryRange"]
            if job.get("equityRange"):
                scraper_metadata["equity_range"] = job["equityRange"]
            if job.get("visa"):
                scraper_metadata["visa_sponsorship"] = job["visa"]
            if job.get("minExperience"):
                scraper_metadata["min_experience"] = job["minExperience"]
            if job.get("skills"):
                scraper_metadata["skills"] = job["skills"]

            normalized.append({
                "title": job["title"],
                "application_url": f"https://www.ycombinator.com{job['url']}",
                "location": job.get("location"),
                "department": job.get("prettyRole"),
                "employment_type": job.get("type"),
                "remote_status": None,
                "scraper_metadata": scraper_metadata if scraper_metadata else None,
            })
        return normalized


class DoverATSClient(ATSClient):
    """Dover ATS client adapter."""

    @property
    def name(self) -> str:
        return "dover"

    def build_url(self, slug: str) -> str:
        return f"https://app.dover.com/jobs/{slug}"

    async def fetch_jobs(self, url: str) -> Dict:
        return await dover_client.fetch_jobs(url)

    def normalize_jobs(self, jobs: List[dict], slug: str) -> List[dict]:
        """Normalize Dover job format to standard format."""
        normalized = []
        for job in jobs:
            # Build location string from locations array
            locations = job.get("locations", [])
            location_str = self._format_locations(locations)

            # Extract remote status from location_type
            remote_status = self._get_remote_status(locations)

            normalized.append({
                "title": job["title"],
                "application_url": f"https://app.dover.com/apply/{slug}/{job['id']}/",
                "location": location_str,
                "department": job.get("department"),  # Attached by _flatten_job_groups
                "employment_type": None,
                "remote_status": remote_status,
            })
        return normalized

    def _format_locations(self, locations: List[dict]) -> Optional[str]:
        """Format locations array into display string."""
        # e.g., "Palo Alto, CA; Remote"
        parts = []
        for loc in locations:
            name = loc.get("name", "")
            loc_type = loc.get("location_type", "")
            if loc_type == "REMOTE":
                parts.append("Remote")
            elif name:
                parts.append(name)
        return "; ".join(parts) if parts else None

    def _get_remote_status(self, locations: List[dict]) -> Optional[str]:
        """Extract remote status from locations."""
        types = {loc.get("location_type") for loc in locations}
        if "REMOTE" in types:
            return "Remote"
        if "HYBRID" in types:
            return "Hybrid"
        if "IN_OFFICE" in types:
            return "On-site"
        return None


def create_default_registry():
    """
    Create and populate the default ATS registry.

    Returns:
        ATSRegistry with all standard ATS clients registered
    """
    from .ats_registry import ATSRegistry

    registry = ATSRegistry()
    registry.register(AshbyATSClient())
    registry.register(LeverATSClient())
    registry.register(GreenhouseATSClient())
    registry.register(YCATSClient())
    registry.register(DoverATSClient())
    return registry


# Default registry instance
ats_registry = create_default_registry()
