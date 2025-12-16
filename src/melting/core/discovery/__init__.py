# discovery/ - External API integrations
#
# Purpose: Find and enrich data from external sources.
#
# Contains:
# - Job board scraping (Greenhouse, Lever, Ashby)
# - Apollo people/company search
# - Apollo enrichment
# - Source scraping (startups.gallery, etc.)
#
# Key characteristic: These operations are expensive (API credits, time,
# external dependencies). They should be called intentionally, not as
# side effects of simple operations.

from melting.core.discovery.company_enrichment import company_enrichment
from melting.core.discovery.contact_discovery import contact_discovery
from melting.core.discovery.contact_enrichment import contact_enrichment
from melting.core.discovery.job_discovery import job_discovery

__all__ = [
    "job_discovery",
    "contact_discovery",
    "contact_enrichment",
    "company_enrichment",
]
