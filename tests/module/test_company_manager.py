"""Module tests for CompanyManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.companies import company_manager
from melting.core.dao.models import Company
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_create_company():
    """Test creating a company via manager"""
    # Mock company that will be returned
    mock_company = Company(
        id="test-company-id",
        name="Test Corp",
        website="https://test.com",
        industry="Technology",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        # Setup mocks
        mock_dao.get_by_name = AsyncMock(return_value=None)  # No existing company
        mock_dao.create = AsyncMock(return_value=mock_company)

        # Call manager
        company = await company_manager.create_company(
            name="Test Corp",
            website="https://test.com",
            industry="Technology"
        )

        # Assertions
        assert company["name"] == "Test Corp"
        assert company["website"] == "https://test.com"
        assert company["id"] == "test-company-id"

        # Verify DAO was called correctly
        mock_dao.get_by_name.assert_called_once_with("Test Corp")
        mock_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_create_company_without_name():
    """Test that creating company without name fails"""
    # No mocks needed - validation happens before DAO access
    with pytest.raises(ValidationException, match="Company name is required"):
        await company_manager.create_company(name="", website="https://test.com")


@pytest.mark.asyncio
async def test_create_duplicate_company():
    """Test that duplicate company names are rejected"""
    # Mock existing company
    existing_company = Company(
        id="existing-id",
        name="Unique Corp",
        website="https://unique.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        # Mock get_by_name to return existing company
        mock_dao.get_by_name = AsyncMock(return_value=existing_company)

        # Attempt to create duplicate
        with pytest.raises(ValidationException, match="already exists"):
            await company_manager.create_company(
                name="Unique Corp",
                website="https://different.com"
            )

        # Verify DAO was called
        mock_dao.get_by_name.assert_called_once_with("Unique Corp")
        # create should NOT be called
        mock_dao.create.assert_not_called()


@pytest.mark.asyncio
async def test_search_companies():
    """Test searching companies"""
    # Mock search results
    mock_companies = [
        Company(id="id-1", name="Tech Startup", website="https://tech.com", created_at=datetime.now(), updated_at=datetime.now()),
        Company(id="id-2", name="Tech Giant", website="https://giant.com", created_at=datetime.now(), updated_at=datetime.now())
    ]

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.search = AsyncMock(return_value=mock_companies)

        results = await company_manager.search_companies("tech")

        assert len(results) == 2
        assert results[0]["name"] == "Tech Startup"
        assert results[1]["name"] == "Tech Giant"

        # Verify DAO was called
        mock_dao.search.assert_called_once_with("tech", limit=100)


@pytest.mark.asyncio
async def test_get_company():
    """Test getting company by ID"""
    # Mock company
    mock_company = Company(
        id="test-company-id",
        name="Test Corp",
        website="https://test.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=mock_company)

        company = await company_manager.get_company("test-company-id")

        assert company["name"] == "Test Corp"
        assert company["id"] == "test-company-id"

        # Verify DAO was called
        mock_dao.get_by_id.assert_called_once_with("test-company-id")


@pytest.mark.asyncio
async def test_list_companies():
    """Test listing companies"""
    # Mock company list
    mock_companies = [
        Company(id="id-a", name="Company A", created_at=datetime.now(), updated_at=datetime.now()),
        Company(id="id-b", name="Company B", created_at=datetime.now(), updated_at=datetime.now())
    ]

    with patch('melting.core.dao.companies_dao') as mock_dao:
        mock_dao.list_all = AsyncMock(return_value=mock_companies)

        companies = await company_manager.list_companies(limit=10, offset=0)

        assert len(companies) == 2
        assert companies[0]["name"] == "Company A"
        assert companies[1]["name"] == "Company B"

        # Verify DAO was called
        mock_dao.list_all.assert_called_once_with(limit=10, offset=0)
