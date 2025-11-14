"""
Apollo.io API Client

Handles company search and enrichment via Apollo.io API.
"""
import os
from typing import Optional, Dict, Any
import httpx

from melting.core.common.logging import app_logger
from melting.core.exceptions import SystemOperationException


class ApolloClient:
    """Client for Apollo.io API operations"""

    def __init__(self):
        self.api_key = os.getenv("APOLLO_API_KEY")
        self.base_url = "https://api.apollo.io/api/v1"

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
                        "Api-Key": self.api_key,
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


# Singleton instance
apollo_client = ApolloClient()
