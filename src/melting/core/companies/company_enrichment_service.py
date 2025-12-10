"""Service for enriching companies from external sources"""
from datetime import datetime
from typing import Any, Dict

from melting.core.infrastructure.logging import app_logger
from melting.core.exceptions import ResourceNotFoundException, ValidationException


class CompanyEnrichmentService:
    """Service for enriching company data from external sources (Apollo, etc.)"""

    async def enrich_from_apollo(self, company_id: str) -> Dict[str, Any]:
        """
        Enrich company with Apollo organization data.

        Apollo organization enrichment is FREE (no credits used).

        Args:
            company_id: Company ID

        Returns:
            Enriched company data dict

        Raises:
            ResourceNotFoundException: If company not found
            ValidationException: If company has no domain
            SystemOperationException: If Apollo API fails
        """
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
        organization = apollo_data.get("organization", {})  # noqa: ignore principle linter - Apollo API

        # Build update data
        update_data = {
            "apollo_organization_id": organization.get("id"),
            "enriched_at": datetime.now()
        }

        # Update name if we only had domain as placeholder
        if organization.get("name") and company.name == company.domain:
            update_data["name"] = organization["name"]

        # Basic fields
        if organization.get("website_url"):
            update_data["website"] = organization["website_url"]
        if organization.get("industry") and not company.industry:
            update_data["industry"] = organization["industry"]
        if organization.get("short_description") and not company.description:
            update_data["description"] = organization["short_description"]
        if organization.get("estimated_num_employees"):
            update_data["company_size"] = str(organization["estimated_num_employees"])
        if organization.get("logo_url"):
            update_data["logo_url"] = organization["logo_url"]

        # Location
        location_parts = []
        if organization.get("city"):
            location_parts.append(organization["city"])
        if organization.get("state"):
            location_parts.append(organization["state"])
        if organization.get("country"):
            location_parts.append(organization["country"])
        if location_parts and not company.location:
            update_data["location"] = ", ".join(location_parts)

        # Apollo-specific fields
        if organization.get("estimated_annual_revenue"):
            update_data["revenue"] = organization["estimated_annual_revenue"]
        if organization.get("funding_stage"):
            update_data["funding_stage"] = organization["funding_stage"]
        if organization.get("total_funding"):
            update_data["funding_total"] = organization["total_funding"]
        if organization.get("phone"):
            update_data["phone"] = organization["phone"]
        if organization.get("technologies"):
            update_data["technologies"] = organization["technologies"]

        # Update company
        updated = await companies_dao.update(company_id, update_data)

        app_logger.info(f"Enriched company {updated.name} (ID: {company_id}) with Apollo data")

        return updated.model_dump()


# Singleton instance
company_enrichment_service = CompanyEnrichmentService()
