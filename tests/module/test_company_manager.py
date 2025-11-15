"""Module tests for CompanyManager"""
import pytest
from unittest.mock import AsyncMock, patch
from melting.core.companies import company_manager
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_create_company(clean_database):
    """Test creating a company via manager"""
    result = await company_manager.create_company(
        name="Test Corp",
        website="https://test.com",
        industry="Technology",
        auto_discover_job_boards=False  # Disable OpenAI discovery in tests
    )

    # create_company now returns {'company': {...}, 'discovered_urls': ...}
    assert "company" in result
    company = result["company"]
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
        website="https://unique.com",
        auto_discover_job_boards=False
    )

    with pytest.raises(ValidationException, match="already exists"):
        await company_manager.create_company(
            name="Unique Corp",
            website="https://different.com",
            auto_discover_job_boards=False
        )


@pytest.mark.asyncio
async def test_search_companies(clean_database):
    """Test searching companies"""
    await company_manager.create_company(
        name="Tech Startup",
        website="https://tech.com",
        auto_discover_job_boards=False
    )
    await company_manager.create_company(
        name="Tech Giant",
        website="https://giant.com",
        auto_discover_job_boards=False
    )

    results = await company_manager.search_companies("tech")

    assert len(results) == 2


@pytest.mark.asyncio
async def test_get_company(clean_database):
    """Test getting company by ID"""
    result = await company_manager.create_company(
        name="Test Corp",
        website="https://test.com",
        auto_discover_job_boards=False
    )
    created_company = result["company"]

    company = await company_manager.get_company(created_company["id"])

    assert company["name"] == "Test Corp"
    assert company["id"] == created_company["id"]


@pytest.mark.asyncio
async def test_list_companies(clean_database):
    """Test listing companies"""
    await company_manager.create_company(name="Company A", auto_discover_job_boards=False)
    await company_manager.create_company(name="Company B", auto_discover_job_boards=False)

    companies = await company_manager.list_companies(limit=10, offset=0)

    assert len(companies) == 2


@pytest.mark.asyncio
async def test_create_company_with_job_board_discovery(clean_database):
    """Test creating company with OpenAI job board discovery"""
    # Mock OpenAI client
    mock_discovery_result = {
        "urls": {
            "greenhouse_url": "https://job-boards.greenhouse.io/stripe",
            "lever_url": None,
            "ashby_url": None,
            "careers_page_url": "https://stripe.com/jobs"
        },
        "source": "pattern_matching",
        "api_calls_made": {"openai": False}
    }

    with patch('melting.core.common.job_board_discovery.discover_job_boards', new_callable=AsyncMock) as mock_discover:
        mock_discover.return_value = mock_discovery_result

        # Create company with auto-discovery enabled
        result = await company_manager.create_company(
            name="Stripe",
            website="https://stripe.com",
            auto_discover_job_boards=True
        )

        # Verify discovery was called
        mock_discover.assert_called_once_with(
            company_name="Stripe",
            company_website="https://stripe.com",
            use_openai_fallback=True
        )

        # Verify response structure
        assert "company" in result
        assert "discovered_urls" in result

        company = result["company"]
        discovered = result["discovered_urls"]

        # Verify company was created
        assert company["name"] == "Stripe"
        assert company["id"] is not None

        # Verify discovered URLs were returned
        assert discovered["greenhouse_url"] == "https://job-boards.greenhouse.io/stripe"
        assert discovered["careers_page_url"] == "https://stripe.com/jobs"

        # Verify URLs were stored in database
        from melting.core.dao import companies_dao
        stored_company = await companies_dao.get_by_id(company["id"])
        assert stored_company.job_board_urls is not None
        assert stored_company.job_board_urls["greenhouse"] == "https://job-boards.greenhouse.io/stripe"
        assert stored_company.job_board_urls["careers_page"] == "https://stripe.com/jobs"
        assert "lever" not in stored_company.job_board_urls  # Was None, so not stored


@pytest.mark.asyncio
async def test_create_company_discovery_failure_doesnt_fail_creation(clean_database):
    """Test that discovery failure doesn't prevent company creation"""
    # Mock discovery to fail
    with patch('melting.core.common.job_board_discovery.discover_job_boards', new_callable=AsyncMock) as mock_discover:
        mock_discover.side_effect = Exception("Discovery error")

        # Create company - should succeed despite discovery failure
        result = await company_manager.create_company(
            name="TestCorp",
            website="https://testcorp.com",
            auto_discover_job_boards=True
        )

        # Verify company was still created
        assert "company" in result
        assert result["company"]["name"] == "TestCorp"

        # Verify discovered_urls is None (because discovery failed)
        assert result["discovered_urls"] is None
