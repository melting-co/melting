"""Module tests for CompanyEnrichmentService"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from melting.core.companies.company_enrichment_service import company_enrichment_service
from melting.core.dao.models import Company
from melting.core.exceptions import ValidationException, ResourceNotFoundException


@pytest.mark.asyncio
async def test_enrich_from_apollo():
    """Test enriching company with Apollo data"""
    mock_company = Company(
        id="test-company-id",
        name="Stripe",
        domain="stripe.com",
        website="https://stripe.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    mock_apollo_data = {
        "organization": {
            "id": "apollo-org-123",
            "estimated_annual_revenue": "10B",
            "funding_stage": "IPO",
            "total_funding": "2.3B",
            "phone": "+1-555-0199",
            "technologies": ["Python", "React", "PostgreSQL"],
            "industry": "Financial Services",
            "estimated_num_employees": 8000,
            "city": "San Francisco",
            "state": "CA",
            "country": "USA"
        }
    }

    mock_updated = MagicMock()
    mock_updated.name = "Stripe"
    mock_updated.model_dump.return_value = {
        "id": "test-company-id",
        "name": "Stripe",
        "domain": "stripe.com",
        "website": "https://stripe.com",
        "apollo_organization_id": "apollo-org-123",
        "funding_stage": "IPO",
        "phone": "+1-555-0199",
        "technologies": ["Python", "React", "PostgreSQL"],
        "industry": "Financial Services",
        "company_size": "8000",
        "location": "San Francisco, CA, USA",
        "enriched_at": datetime.now(),
    }

    with patch('melting.core.dao.companies_dao') as mock_dao:
        with patch('melting.connectors.apollo_client.apollo_client') as mock_apollo:
            mock_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_apollo.enrich_organization = AsyncMock(return_value=mock_apollo_data)
            mock_dao.update = AsyncMock(return_value=mock_updated)

            result = await company_enrichment_service.enrich_from_apollo(
                company_id="test-company-id"
            )

            assert result["apollo_organization_id"] == "apollo-org-123"
            assert result["funding_stage"] == "IPO"
            assert result["technologies"] == ["Python", "React", "PostgreSQL"]
            assert result["location"] == "San Francisco, CA, USA"
            assert result["phone"] == "+1-555-0199"

            mock_dao.get_by_id.assert_called_once_with("test-company-id")
            mock_apollo.enrich_organization.assert_called_once_with(domain="stripe.com")
            mock_dao.update.assert_called_once()


@pytest.mark.asyncio
async def test_enrich_from_apollo_company_not_found():
    """Test enriching non-existent company fails"""
    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Company not found"):
            await company_enrichment_service.enrich_from_apollo(
                company_id="nonexistent-id"
            )


@pytest.mark.asyncio
async def test_enrich_from_apollo_no_domain():
    """Test enriching company without domain fails"""
    mock_company = Company(
        id="test-company-id",
        name="Test Corp",
        domain=None,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=mock_company)

        with pytest.raises(ValidationException, match="must have domain"):
            await company_enrichment_service.enrich_from_apollo(
                company_id="test-company-id"
            )


@pytest.mark.asyncio
async def test_enrich_from_apollo_empty_company_id():
    """Test enriching with empty company ID fails"""
    with pytest.raises(ValidationException, match="Company ID is required"):
        await company_enrichment_service.enrich_from_apollo(company_id="")
