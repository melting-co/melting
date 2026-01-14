"""Module tests for Company Expert Agent Tools

Tests all agent tools in isolation with mocked modules.
Each tool should return {"status": "success"} or {"status": "failed"}.

NOTE: The tools use local imports inside function bodies, so we patch
the full module path (e.g., 'melting.core.company.company_manager')

The Company Expert Agent has 4 research-focused tools:
- find_jobs: Find job openings at a company
- get_company_profile: Get basic company information
- get_company_research: Get AI-generated research reports
- get_company_news: Get recent news and blog articles
"""
import pytest
from unittest.mock import AsyncMock, patch

from melting.agents.company_expert_tools import (
    find_jobs_tool,
    get_company_profile_tool,
    get_company_research_tool,
    get_company_news_tool,
)
from melting.core.exceptions import ValidationException, SystemOperationException


# =============================================================================
# find_jobs_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_find_jobs_tool_success():
    """Test find_jobs returns simplified job list on success"""
    # Arrange
    mock_result = {
        "jobs": [
            {
                "id": "job-1",
                "title": "Backend Engineer",
                "location": "San Francisco",
                "role_type": "Backend",
                "seniority_level": "Mid",
                "remote_policy": "Hybrid",
                "application_url": "https://company.com/jobs/1"
            }
        ],
        "count": 1,
        "source": "cache",
        "message": "Found 1 job"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.get_jobs', new_callable=AsyncMock) as mock_find:
            mock_uid.return_value = "user-123"
            mock_find.return_value = mock_result

            # Act
            result = await find_jobs_tool.ainvoke({
                "company_id": "company-123",
                "limit": 10
            })

            # Assert
            assert result["status"] == "success"
            assert result["count"] == 1
            assert result["jobs"][0]["title"] == "Backend Engineer"
            mock_find.assert_called_once_with(
                user_id="user-123",
                company_id="company-123",
                role_filter=None
            )


@pytest.mark.asyncio
async def test_find_jobs_tool_with_role_filter():
    """Test find_jobs passes role_filter correctly and triggers discovery when empty"""
    # Arrange - first call returns empty cache, second call triggers discovery
    cache_result = {
        "jobs": [],
        "count": 0,
    }
    discovery_result = {
        "jobs": [],
        "count": 0,
        "discovery_status": "pending",
        "message": "Queued for job discovery"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.get_jobs', new_callable=AsyncMock) as mock_get:
            with patch('melting.core.company.company_manager.company_manager.find_jobs', new_callable=AsyncMock) as mock_find:
                mock_uid.return_value = "user-123"
                mock_get.return_value = cache_result
                mock_find.return_value = discovery_result

                # Act
                result = await find_jobs_tool.ainvoke({
                    "company_id": "company-123",
                    "role_filter": "engineer",
                    "limit": 5
                })

                # Assert
                assert result["status"] == "success"
                # get_jobs called first, then find_jobs
                mock_get.assert_called_once_with(
                    user_id="user-123",
                    company_id="company-123",
                    role_filter="engineer"
                )
                mock_find.assert_called_once_with(
                    user_id="user-123",
                    company_id="company-123",
                    role_filter="engineer",
                )


@pytest.mark.asyncio
async def test_find_jobs_tool_validation_error():
    """Test find_jobs returns failed status on validation error"""
    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.get_jobs', new_callable=AsyncMock) as mock_find:
            mock_uid.return_value = "user-123"
            mock_find.side_effect = ValidationException("Company not found")

            # Act
            result = await find_jobs_tool.ainvoke({
                "company_id": "invalid-id",
                "limit": 10
            })

            # Assert
            assert result["status"] == "failed"
            assert "Company not found" in result["message"]


@pytest.mark.asyncio
async def test_find_jobs_tool_system_error():
    """Test find_jobs returns failed status on system error"""
    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.get_jobs', new_callable=AsyncMock) as mock_find:
            mock_uid.return_value = "user-123"
            mock_find.side_effect = SystemOperationException("Database error")

            # Act
            result = await find_jobs_tool.ainvoke({
                "company_id": "company-123",
                "limit": 10
            })

            # Assert
            assert result["status"] == "failed"
            assert "Failed to find jobs" in result["message"]


# =============================================================================
# get_company_profile_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_company_profile_tool_success():
    """Test get_company_profile returns company data"""
    # Arrange
    mock_company = {
        "id": "company-123",
        "name": "Acme Corp",
        "website": "https://acme.com",
        "description": "A great company",
        "industry": "Technology",
        "company_size": "100-500",
        "location": "San Francisco",
        "funding_stage": "Series B",
        "funding_total": 50000000,
        "revenue": None,
        "technologies": ["Python", "React"]
    }

    with patch('melting.core.company.company_manager.company_manager.get', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_company

        # Act
        result = await get_company_profile_tool.ainvoke({
            "company_id": "company-123"
        })

        # Assert
        assert result["status"] == "success"
        assert result["profile"]["name"] == "Acme Corp"
        assert result["profile"]["industry"] == "Technology"


@pytest.mark.asyncio
async def test_get_company_profile_tool_not_found():
    """Test get_company_profile re-raises ValidationException for not found.

    NOTE: Unlike other tools, get_company_profile_tool re-raises ValidationException
    (see company_expert_tools.py). This is intentional - the exception
    becomes an HTTP 400 error to the client.
    """
    # Arrange
    with patch('melting.core.company.company_manager.company_manager.get', new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = ValidationException("Company not found")

        # Act & Assert - ValidationException should bubble up (not return failed status)
        with pytest.raises(ValidationException):
            await get_company_profile_tool.ainvoke({
                "company_id": "invalid-id"
            })


@pytest.mark.asyncio
async def test_get_company_profile_tool_system_error():
    """Test get_company_profile returns failed status on system error"""
    # Arrange
    with patch('melting.core.company.company_manager.company_manager.get', new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = SystemOperationException("Database connection failed")

        # Act
        result = await get_company_profile_tool.ainvoke({
            "company_id": "company-123"
        })

        # Assert
        assert result["status"] == "failed"
        assert "Failed to get company profile" in result["message"]


# =============================================================================
# get_company_research_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_company_research_tool_success():
    """Test get_company_research returns full report"""
    # Arrange
    mock_result = {
        "report": {
            "executive_summary": "A leading tech company...",
            "key_facts": {"founded": "2020", "team_size": "50-100"},
            "leadership": "Founded by Jane Doe...",
            "products_technology": "They build AI tools...",
            "funding_investors": "Series A from Sequoia...",
            "culture": "Remote-first, collaborative..."
        },
        "generated_at": "2024-01-15T10:00:00Z",
        "is_stale": False
    }

    with patch('melting.core.company.company_manager.company_manager.get_research_report', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_research_tool.ainvoke({
            "company_id": "company-123"
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_report"] is True
        assert "executive_summary" in result["report"]
        assert result["is_stale"] is False


@pytest.mark.asyncio
async def test_get_company_research_tool_with_sections():
    """Test get_company_research filters to requested sections"""
    # Arrange
    mock_result = {
        "report": {
            "executive_summary": "A leading tech company...",
            "key_facts": {"founded": "2020", "team_size": "50-100"},
            "leadership": "Founded by Jane Doe...",
            "funding_investors": "Series A from Sequoia...",
            "culture": "Remote-first..."
        },
        "generated_at": "2024-01-15T10:00:00Z",
        "is_stale": False
    }

    with patch('melting.core.company.company_manager.company_manager.get_research_report', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_research_tool.ainvoke({
            "company_id": "company-123",
            "sections": ["funding_investors", "key_facts"]
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_report"] is True
        # Should only have requested sections
        assert "funding_investors" in result["report"]
        assert "key_facts" in result["report"]
        assert "leadership" not in result["report"]
        assert "culture" not in result["report"]


@pytest.mark.asyncio
async def test_get_company_research_tool_no_report():
    """Test get_company_research handles missing report"""
    # Arrange
    mock_result = {
        "report": None,
        "generated_at": None,
        "is_stale": False
    }

    with patch('melting.core.company.company_manager.company_manager.get_research_report', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_research_tool.ainvoke({
            "company_id": "company-123"
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_report"] is False
        assert "No research report exists" in result["message"]


@pytest.mark.asyncio
async def test_get_company_research_tool_stale_report():
    """Test get_company_research indicates stale reports"""
    # Arrange
    mock_result = {
        "report": {
            "executive_summary": "Old info..."
        },
        "generated_at": "2023-01-01T10:00:00Z",
        "is_stale": True
    }

    with patch('melting.core.company.company_manager.company_manager.get_research_report', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_research_tool.ainvoke({
            "company_id": "company-123"
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_report"] is True
        assert result["is_stale"] is True


@pytest.mark.asyncio
async def test_get_company_research_tool_validation_error():
    """Test get_company_research handles validation errors"""
    # Arrange
    with patch('melting.core.company.company_manager.company_manager.get_research_report', new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = ValidationException("Company not found")

        # Act
        result = await get_company_research_tool.ainvoke({
            "company_id": "invalid-id"
        })

        # Assert
        assert result["status"] == "failed"
        assert "Company not found" in result["message"]


# =============================================================================
# get_company_news_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_company_news_tool_success():
    """Test get_company_news returns news articles"""
    # Arrange
    mock_result = {
        "articles": [
            {
                "title": "Company Raises $50M",
                "url": "https://company.com/blog/funding",
                "summary": "Exciting news about funding...",
                "published_date": "2024-01-10"
            },
            {
                "title": "New Product Launch",
                "url": "https://company.com/blog/launch",
                "summary_raw": "We're launching our new product...",
                "published_date": "2024-01-05"
            }
        ],
        "blog_url": "https://company.com/blog"
    }

    with patch('melting.core.company.company_manager.company_manager.get_news', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_news_tool.ainvoke({
            "company_id": "company-123",
            "limit": 10
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_news"] is True
        assert result["count"] == 2
        assert result["articles"][0]["title"] == "Company Raises $50M"
        assert result["blog_url"] == "https://company.com/blog"


@pytest.mark.asyncio
async def test_get_company_news_tool_no_news():
    """Test get_company_news handles no articles"""
    # Arrange
    mock_result = {
        "articles": [],
        "news_status": None
    }

    with patch('melting.core.company.company_manager.company_manager.get_news', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_news_tool.ainvoke({
            "company_id": "company-123",
            "limit": 10
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_news"] is False
        assert "No news articles found" in result["message"]


@pytest.mark.asyncio
async def test_get_company_news_tool_processing():
    """Test get_company_news indicates processing status"""
    # Arrange
    mock_result = {
        "articles": [],
        "news_status": "processing"
    }

    with patch('melting.core.company.company_manager.company_manager.get_news', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_news_tool.ainvoke({
            "company_id": "company-123",
            "limit": 10
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_news"] is False
        assert result["news_status"] == "processing"
        assert "in progress" in result["message"]


@pytest.mark.asyncio
async def test_get_company_news_tool_completed_no_results():
    """Test get_company_news handles completed with no results"""
    # Arrange
    mock_result = {
        "articles": [],
        "news_status": "completed"
    }

    with patch('melting.core.company.company_manager.company_manager.get_news', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_news_tool.ainvoke({
            "company_id": "company-123",
            "limit": 10
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_news"] is False
        assert "no articles were found" in result["message"]


@pytest.mark.asyncio
async def test_get_company_news_tool_failed():
    """Test get_company_news handles failed status"""
    # Arrange
    mock_result = {
        "articles": [],
        "news_status": "failed",
        "news_error": "Could not access blog"
    }

    with patch('melting.core.company.company_manager.company_manager.get_news', new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_result

        # Act
        result = await get_company_news_tool.ainvoke({
            "company_id": "company-123",
            "limit": 10
        })

        # Assert
        assert result["status"] == "success"
        assert result["has_news"] is False
        assert "failed" in result["message"]


@pytest.mark.asyncio
async def test_get_company_news_tool_validation_error():
    """Test get_company_news handles validation errors"""
    # Arrange
    with patch('melting.core.company.company_manager.company_manager.get_news', new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = ValidationException("Company not found")

        # Act
        result = await get_company_news_tool.ainvoke({
            "company_id": "invalid-id",
            "limit": 10
        })

        # Assert
        assert result["status"] == "failed"
        assert "Company not found" in result["message"]
