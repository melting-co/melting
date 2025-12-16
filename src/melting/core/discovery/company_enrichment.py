"""Company enrichment - enriching and discovering companies via Apollo API"""

from datetime import datetime
from typing import Any, Dict, List

from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.infrastructure.logging import app_logger


class CompanyEnrichment:
    """Enriches and discovers companies with Apollo organization data."""

    async def search_companies(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search companies by name with Apollo fallback.

        1. Search local DB first
        2. If no results, search Apollo
        3. Return results with 'source' field ('local' or 'apollo')

        Args:
            query: Company name to search
            limit: Maximum number of results

        Returns:
            List of companies with source field
        """
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao import companies_dao

        if not query or not query.strip():
            raise ValidationException("Search query is required")

        query = query.strip()

        # Step 1: Search local DB
        companies = await companies_dao.search(query, limit=limit)

        if companies:
            results = []
            for c in companies:
                company_dict = c.model_dump()
                company_dict["source"] = "local"
                results.append(company_dict)
            app_logger.info(f"Search '{query}' found {len(results)} results in local DB")
            return results

        # Step 2: No local results - search Apollo
        app_logger.info(f"No local results for '{query}', searching Apollo")
        try:
            apollo_results = await apollo_client.search_organizations(query, limit=limit)

            results = []
            for org in apollo_results:
                results.append({
                    "apollo_id": org.get("apollo_id"),  # noqa: Apollo API response
                    "name": org.get("name"),  # noqa: Apollo API response
                    "domain": org.get("domain"),  # noqa: Apollo API response
                    "industry": org.get("industry"),  # noqa: Apollo API response
                    "employee_count": org.get("employee_count"),  # noqa: Apollo API response
                    "city": org.get("city"),  # noqa: Apollo API response
                    "state": org.get("state"),  # noqa: Apollo API response
                    "country": org.get("country"),  # noqa: Apollo API response
                    "logo_url": org.get("logo_url"),  # noqa: Apollo API response
                    "source": "apollo",
                })

            app_logger.info(f"Apollo search for '{query}' returned {len(results)} results")
            return results

        except Exception as e:
            app_logger.warning(f"Apollo search failed for '{query}': {e}")
            return []

    async def select_apollo_company(self, apollo_id: str, domain: str) -> Dict[str, Any]:
        """Select an Apollo search result, enrich it, and save to local DB."""
        from melting.core.dao import companies_dao

        if not apollo_id or not apollo_id.strip():
            raise ValidationException("Apollo ID is required")
        if not domain or not domain.strip():
            raise ValidationException("Domain is required")

        domain = domain.strip().lower()

        # Check if company already exists by domain
        existing = await companies_dao.get_by_domain(domain)
        if existing:
            app_logger.info(f"Company already exists for domain {domain}: {existing.id}")
            result = existing.model_dump()
            result["source"] = "local"
            return result

        # Create shell company with domain (enrichment will fill details)
        company = await companies_dao.create({
            "name": domain,  # Temporary - enrichment updates this
            "domain": domain
        })

        # Enrich with Apollo data
        enriched = await self.enrich_from_apollo(company.id)

        # Store apollo_id if enrichment returned different ID
        if apollo_id and enriched.get("apollo_organization_id") != apollo_id:
            await companies_dao.update(company.id, {"apollo_organization_id": apollo_id})
            enriched["apollo_organization_id"] = apollo_id

        app_logger.info(f"Created company from Apollo: {enriched['name']} (ID: {company.id})")

        enriched["source"] = "local"
        return enriched

    async def enrich_from_apollo(self, company_id: str) -> Dict[str, Any]:
        """Enrich company with Apollo organization data (FREE - no credits)."""
        from melting.connectors.apollo_client import apollo_client
        from melting.core.dao import companies_dao

        if not company_id or not company_id.strip():
            raise ValidationException("Company ID is required")

        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        if not company.domain:
            raise ValidationException("Company must have domain for Apollo enrichment")

        # Get Apollo data (free - no credit tracking)
        apollo_data = await apollo_client.enrich_organization(domain=company.domain)
        organization = apollo_data.get("organization") or {}  # noqa: Apollo API response

        # Build update data
        update_data = {
            "apollo_organization_id": organization.get("id"),  # noqa: Apollo API response
            "enriched_at": datetime.now()
        }

        # Update name if we only had domain as placeholder
        if organization.get("name") and company.name == company.domain:  # noqa: Apollo API response
            update_data["name"] = organization["name"]

        # Basic fields
        if organization.get("website_url"):  # noqa: Apollo API response
            update_data["website"] = organization["website_url"]
        if organization.get("industry") and not company.industry:  # noqa: Apollo API response
            update_data["industry"] = organization["industry"]
        if organization.get("short_description") and not company.description:  # noqa: Apollo API response
            update_data["description"] = organization["short_description"]
        if organization.get("estimated_num_employees"):  # noqa: Apollo API response
            update_data["company_size"] = str(organization["estimated_num_employees"])
        if organization.get("logo_url"):  # noqa: Apollo API response
            update_data["logo_url"] = organization["logo_url"]

        # Location
        location_parts = []
        if organization.get("city"):  # noqa: Apollo API response
            location_parts.append(organization["city"])
        if organization.get("state"):  # noqa: Apollo API response
            location_parts.append(organization["state"])
        if organization.get("country"):  # noqa: Apollo API response
            location_parts.append(organization["country"])
        if location_parts and not company.location:
            update_data["location"] = ", ".join(location_parts)

        # Apollo-specific fields
        if organization.get("estimated_annual_revenue"):  # noqa: Apollo API response
            update_data["revenue"] = organization["estimated_annual_revenue"]
        if organization.get("funding_stage"):  # noqa: Apollo API response
            update_data["funding_stage"] = organization["funding_stage"]
        if organization.get("total_funding"):  # noqa: Apollo API response
            update_data["funding_total"] = organization["total_funding"]
        if organization.get("phone"):  # noqa: Apollo API response
            update_data["phone"] = organization["phone"]
        if organization.get("technologies"):  # noqa: Apollo API response
            update_data["technologies"] = organization["technologies"]

        # Update company
        updated = await companies_dao.update(company_id, update_data)

        app_logger.info(f"Enriched company {updated.name} (ID: {company_id}) with Apollo data")

        return updated.model_dump()


# Singleton instance
company_enrichment = CompanyEnrichment()


def get_company_enrichment() -> CompanyEnrichment:
    """Get the company enrichment singleton"""
    return company_enrichment
