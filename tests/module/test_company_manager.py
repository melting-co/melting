"""Module tests for CompanyManager"""
import pytest
from unittest.mock import AsyncMock, patch
from melting.core.companies import company_manager
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_create_company(clean_database):
    """Test creating a company via manager"""
    company = await company_manager.create_company(
        name="Test Corp",
        website="https://test.com",
        industry="Technology"
    )

    # create_company returns company dict directly
    assert company["name"] == "Test Corp"
    assert company["website"] == "https://test.com"
    assert company["id"] is not None


@pytest.mark.asyncio
async def test_create_company_without_name(clean_database):
    """Test that creating company without name fails"""
    with pytest.raises(ValidationException, match="Company name is required"):
        await company_manager.create_company(name="", website="https://test.com")


@pytest.mark.asyncio
async def test_create_duplicate_company(clean_database):
    """Test that duplicate company names are rejected"""
    await company_manager.create_company(
        name="Unique Corp",
        website="https://unique.com"
    )

    with pytest.raises(ValidationException, match="already exists"):
        await company_manager.create_company(
            name="Unique Corp",
            website="https://different.com"
        )


@pytest.mark.asyncio
async def test_search_companies(clean_database):
    """Test searching companies"""
    await company_manager.create_company(
        name="Tech Startup",
        website="https://tech.com"
    )
    await company_manager.create_company(
        name="Tech Giant",
        website="https://giant.com"
    )

    results = await company_manager.search_companies("tech")

    assert len(results) == 2


@pytest.mark.asyncio
async def test_get_company(clean_database):
    """Test getting company by ID"""
    created_company = await company_manager.create_company(
        name="Test Corp",
        website="https://test.com"
    )

    company = await company_manager.get_company(created_company["id"])

    assert company["name"] == "Test Corp"
    assert company["id"] == created_company["id"]


@pytest.mark.asyncio
async def test_list_companies(clean_database):
    """Test listing companies"""
    await company_manager.create_company(name="Company A")
    await company_manager.create_company(name="Company B")

    companies = await company_manager.list_companies(limit=10, offset=0)

    assert len(companies) == 2
