"""Module tests for Company Expert Agent Tools

Tests all agent tools in isolation with mocked modules.
Each tool should return {"status": "success"} or {"status": "failed"}.

NOTE: The tools use local imports inside function bodies, so we patch
the full module path (e.g., 'melting.core.company.company_manager')
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from melting.agents.company_expert_tools import (
    find_jobs_tool,
    find_contacts_tool,
    enrich_contacts_tool,
    get_company_profile_tool,
    search_contacts_tool,
    draft_email_tool,
    send_email_tool,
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
        "source": "queued",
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
# find_contacts_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_find_contacts_tool_success():
    """Test find_contacts returns simplified contact list"""
    # Arrange
    mock_result = {
        "contacts": [
            {
                "id": "contact-1",
                "first_name": "John",
                "last_name": "Doe",
                "title": "Engineering Manager",
                "linkedin_url": "https://linkedin.com/in/johndoe",
                "location": "San Francisco",
                "email": "john@company.com",
                "enriched_at": "2024-01-01"
            }
        ],
        "count": 1,
        "source": "database",
        "message": "Found 1 contact"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.get_contacts', new_callable=AsyncMock) as mock_find:
            mock_uid.return_value = "user-123"
            mock_find.return_value = mock_result

            # Act
            result = await find_contacts_tool.ainvoke({
                "company_id": "company-123",
                "limit": 50
            })

            # Assert
            assert result["status"] == "success"
            assert result["count"] == 1
            assert result["contacts"][0]["name"] == "John Doe"
            assert result["contacts"][0]["has_email"] is True
            assert result["contacts"][0]["enriched"] is True


@pytest.mark.asyncio
async def test_find_contacts_tool_with_title_filter():
    """Test find_contacts passes title_filter correctly and triggers discovery when empty"""
    # Arrange - cache returns empty, triggers discovery
    cache_result = {
        "contacts": [],
        "count": 0,
        "source": "database",
        "message": "No contacts found"
    }
    discovery_result = {
        "contacts": [],
        "count": 0,
        "source": "apollo",
        "message": "No contacts found"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.get_contacts', new_callable=AsyncMock) as mock_get:
            with patch('melting.core.company.company_manager.company_manager.find_contacts', new_callable=AsyncMock) as mock_find:
                mock_uid.return_value = "user-123"
                mock_get.return_value = cache_result
                mock_find.return_value = discovery_result

                # Act
                result = await find_contacts_tool.ainvoke({
                    "company_id": "company-123",
                    "title_filter": "recruiter",
                    "limit": 10
                })

                # Assert
                assert result["status"] == "success"
                # get_contacts called first, then find_contacts since cache was empty
                mock_get.assert_called_once_with(
                    user_id="user-123",
                    company_id="company-123",
                    title_filter="recruiter",
                    limit=10
                )
                mock_find.assert_called_once_with(
                    user_id="user-123",
                    company_id="company-123",
                    title_filter="recruiter",
                    limit=10,
                )


@pytest.mark.asyncio
async def test_find_contacts_tool_validation_error():
    """Test find_contacts handles validation errors"""
    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.get_contacts', new_callable=AsyncMock) as mock_find:
            mock_uid.return_value = "user-123"
            mock_find.side_effect = ValidationException("Company not found")

            # Act
            result = await find_contacts_tool.ainvoke({
                "company_id": "invalid-id",
                "limit": 50
            })

            # Assert
            assert result["status"] == "failed"


# =============================================================================
# enrich_contacts_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_enrich_contacts_tool_by_ids():
    """Test enrich_contacts with contact IDs"""
    # Arrange
    mock_result = {
        "enriched": [
            {
                "id": "contact-1",
                "first_name": "John",
                "last_name": "Doe",
                "title": "Manager",
                "email": "john@company.com",
                "phone": "+1234567890",
                "linkedin_url": "https://linkedin.com/in/johndoe"
            }
        ],
        "credits_used": 1,
        "message": "Enriched 1 contact"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.enrich_contacts_batch', new_callable=AsyncMock) as mock_enrich:
            mock_uid.return_value = "user-123"
            mock_enrich.return_value = mock_result

            # Act
            result = await enrich_contacts_tool.ainvoke({
                "contact_ids": ["contact-1"]
            })

            # Assert
            assert result["status"] == "success"
            assert result["credits_used"] == 1
            assert len(result["enriched"]) == 1
            assert result["enriched"][0]["email"] == "john@company.com"


@pytest.mark.asyncio
async def test_enrich_contacts_tool_by_names():
    """Test enrich_contacts with contact names"""
    # Arrange
    mock_result = {
        "enriched": [
            {
                "id": "contact-1",
                "first_name": "Jane",
                "last_name": "Smith",
                "title": "Director",
                "email": "jane@company.com",
                "phone": None,
                "linkedin_url": None
            }
        ],
        "credits_used": 1,
        "message": "Enriched 1 contact"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.enrich_contacts_batch', new_callable=AsyncMock) as mock_enrich:
            mock_uid.return_value = "user-123"
            mock_enrich.return_value = mock_result

            # Act
            result = await enrich_contacts_tool.ainvoke({
                "contact_names": ["Jane Smith"],
                "company_id": "company-123"
            })

            # Assert
            assert result["status"] == "success"


@pytest.mark.asyncio
async def test_enrich_contacts_tool_validation_error():
    """Test enrich_contacts handles validation errors"""
    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.enrich_contacts_batch', new_callable=AsyncMock) as mock_enrich:
            mock_uid.return_value = "user-123"
            mock_enrich.side_effect = ValidationException("Either contact_ids or contact_names is required")

            # Act
            result = await enrich_contacts_tool.ainvoke({
                "company_id": "company-123"
            })

            # Assert
            assert result["status"] == "failed"
            assert "required" in result["message"].lower()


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
# search_contacts_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_search_contacts_tool_by_name():
    """Test search_contacts with name criteria"""
    # Arrange
    mock_results = [
        {
            "id": "contact-1",
            "first_name": "Ben",
            "last_name": "Johnson",
            "title": "Engineer",
            "email": "ben@company.com",
            "location": "NYC",
            "linkedin_url": None,
            "relevance": 0.9
        }
    ]

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.search_contacts', new_callable=AsyncMock) as mock_search:
            mock_uid.return_value = "user-123"
            mock_search.return_value = mock_results

            # Act
            result = await search_contacts_tool.ainvoke({
                "company_id": "company-123",
                "criteria": [
                    {"field": "name", "value": "Ben", "exclude": False}
                ],
                "limit": 10
            })

            # Assert
            assert result["status"] == "success"
            assert result["count"] == 1
            assert result["contacts"][0]["name"] == "Ben Johnson"


@pytest.mark.asyncio
async def test_search_contacts_tool_with_multiple_criteria():
    """Test search_contacts with multiple AND criteria"""
    # Arrange
    mock_results = []

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.search_contacts', new_callable=AsyncMock) as mock_search:
            mock_uid.return_value = "user-123"
            mock_search.return_value = mock_results

            # Act
            result = await search_contacts_tool.ainvoke({
                "company_id": "company-123",
                "criteria": [
                    {"field": "title", "value": "engineer", "exclude": False},
                    {"field": "location", "value": "SF", "exclude": False}
                ],
                "limit": 10
            })

            # Assert
            assert result["status"] == "success"
            assert result["count"] == 0

            # Verify criteria were passed correctly
            call_args = mock_search.call_args
            assert len(call_args[1]["criteria"]) == 2


@pytest.mark.asyncio
async def test_search_contacts_tool_with_exclude():
    """Test search_contacts with exclude criteria"""
    # Arrange
    mock_results = [
        {
            "id": "contact-1",
            "first_name": "Alice",
            "last_name": "Engineer",
            "title": "Software Engineer",
            "email": None,
            "location": None,
            "linkedin_url": None,
            "relevance": 0.8
        }
    ]

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.search_contacts', new_callable=AsyncMock) as mock_search:
            mock_uid.return_value = "user-123"
            mock_search.return_value = mock_results

            # Act
            result = await search_contacts_tool.ainvoke({
                "company_id": "company-123",
                "criteria": [
                    {"field": "title", "value": "engineer", "exclude": False},
                    {"field": "title", "value": "manager", "exclude": True}
                ],
                "limit": 10
            })

            # Assert
            assert result["status"] == "success"

            # Verify exclude was passed
            call_args = mock_search.call_args
            criteria = call_args[1]["criteria"]
            assert criteria[1]["exclude"] is True


@pytest.mark.asyncio
async def test_search_contacts_tool_validation_error():
    """Test search_contacts handles validation errors"""
    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.company.company_manager.company_manager.search_contacts', new_callable=AsyncMock) as mock_search:
            mock_uid.return_value = "user-123"
            mock_search.side_effect = ValidationException("Invalid company_id")

            # Act
            result = await search_contacts_tool.ainvoke({
                "company_id": "invalid",
                "criteria": [{"field": "name", "value": "test", "exclude": False}],
                "limit": 10
            })

            # Assert
            assert result["status"] == "failed"


# =============================================================================
# draft_email_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_draft_email_tool_create_new():
    """Test draft_email creates new draft"""
    # Arrange
    mock_result = {
        "draft": {
            "id": "draft-123",
            "to_email": "contact@company.com",
            "to_name": "John Doe"
        },
        "action": "created"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.outreach.email_service.email_service.create_or_update_draft', new_callable=AsyncMock) as mock_create:
            mock_uid.return_value = "user-123"
            mock_create.return_value = mock_result

            # Act
            result = await draft_email_tool.ainvoke({
                "contact_id": "contact-123",
                "company_id": "company-123",
                "subject": "Hello",
                "body": "This is my message",
                "message_type": "cold_outreach",
                "create_new": True
            })

            # Assert
            assert result["status"] == "success"
            assert result["draft_id"] == "draft-123"
            assert result["action"] == "created"


@pytest.mark.asyncio
async def test_draft_email_tool_update_existing():
    """Test draft_email updates existing draft when create_new=False"""
    # Arrange
    mock_result = {
        "draft": {
            "id": "draft-123",
            "to_email": "contact@company.com",
            "to_name": "John Doe"
        },
        "action": "updated"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.outreach.email_service.email_service.create_or_update_draft', new_callable=AsyncMock) as mock_create:
            mock_uid.return_value = "user-123"
            mock_create.return_value = mock_result

            # Act
            result = await draft_email_tool.ainvoke({
                "contact_id": "contact-123",
                "company_id": "company-123",
                "subject": "Hello - Revised",
                "body": "This is my revised message",
                "message_type": "cold_outreach",
                "create_new": False
            })

            # Assert
            assert result["status"] == "success"
            assert result["action"] == "updated"


@pytest.mark.asyncio
async def test_draft_email_tool_invalid_type():
    """Test draft_email rejects invalid message_type"""
    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        mock_uid.return_value = "user-123"

        # Act
        result = await draft_email_tool.ainvoke({
            "contact_id": "contact-123",
            "company_id": "company-123",
            "subject": "Hello",
            "body": "Message",
            "message_type": "invalid_type",
            "create_new": True
        })

        # Assert
        assert result["status"] == "failed"
        assert "Invalid message_type" in result["message"]


@pytest.mark.asyncio
async def test_draft_email_tool_validation_error():
    """Test draft_email handles validation errors"""
    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.outreach.email_service.email_service.create_or_update_draft', new_callable=AsyncMock) as mock_create:
            mock_uid.return_value = "user-123"
            mock_create.side_effect = ValidationException("Contact not found")

            # Act
            result = await draft_email_tool.ainvoke({
                "contact_id": "invalid-contact",
                "company_id": "company-123",
                "subject": "Hello",
                "body": "Message",
                "message_type": "cold_outreach",
                "create_new": True
            })

            # Assert
            assert result["status"] == "failed"
            assert "Contact not found" in result["message"]


# =============================================================================
# send_email_tool Tests
# =============================================================================

@pytest.mark.asyncio
async def test_send_email_tool_success():
    """Test send_email successfully sends draft"""
    # Arrange
    mock_draft = {
        "id": "draft-123",
        "status": "draft",
        "to_email": "contact@company.com",
        "subject": "Hello",
        "body_text": "Message body",
        "contact_id": "contact-123",
        "company_id": "company-123"
    }

    mock_send_result = {
        "id": "msg-456",
        "to_email": "contact@company.com",
        "to_name": "John Doe",
        "sent_at": "2024-01-01T10:00:00"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.outreach.outreach_manager.outreach_manager.get_message', new_callable=AsyncMock) as mock_get:
            with patch('melting.core.outreach.email_service.email_service.send_email', new_callable=AsyncMock) as mock_send:
                mock_uid.return_value = "user-123"
                mock_get.return_value = mock_draft
                mock_send.return_value = mock_send_result

                # Act
                result = await send_email_tool.ainvoke({
                    "draft_id": "draft-123"
                })

                # Assert
                assert result["status"] == "success"
                assert result["message_id"] == "msg-456"
                assert "sent successfully" in result["message"]


@pytest.mark.asyncio
async def test_send_email_tool_draft_not_found():
    """Test send_email handles missing draft"""
    from melting.core.exceptions import ResourceNotFoundException

    # Arrange
    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.outreach.outreach_manager.outreach_manager.get_message', new_callable=AsyncMock) as mock_get:
            mock_uid.return_value = "user-123"
            mock_get.side_effect = ResourceNotFoundException("Message not found")

            # Act
            result = await send_email_tool.ainvoke({
                "draft_id": "nonexistent-draft"
            })

            # Assert
            assert result["status"] == "failed"
            assert "not found" in result["message"]


@pytest.mark.asyncio
async def test_send_email_tool_not_a_draft():
    """Test send_email rejects already-sent messages"""
    # Arrange
    mock_message = {
        "id": "msg-123",
        "status": "sent",  # Not a draft
        "to_email": "contact@company.com"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.outreach.outreach_manager.outreach_manager.get_message', new_callable=AsyncMock) as mock_get:
            mock_uid.return_value = "user-123"
            mock_get.return_value = mock_message

            # Act
            result = await send_email_tool.ainvoke({
                "draft_id": "msg-123"
            })

            # Assert
            assert result["status"] == "failed"
            assert "not a draft" in result["message"]


@pytest.mark.asyncio
async def test_send_email_tool_validation_error():
    """Test send_email handles validation errors from send"""
    # Arrange
    mock_draft = {
        "id": "draft-123",
        "status": "draft",
        "to_email": "contact@company.com",
        "subject": "Hello",
        "body_text": "Message",
        "contact_id": "contact-123",
        "company_id": "company-123"
    }

    with patch('melting.core.auth.user_context.get_current_user_id') as mock_uid:
        with patch('melting.core.outreach.outreach_manager.outreach_manager.get_message', new_callable=AsyncMock) as mock_get:
            with patch('melting.core.outreach.email_service.email_service.send_email', new_callable=AsyncMock) as mock_send:
                mock_uid.return_value = "user-123"
                mock_get.return_value = mock_draft
                mock_send.side_effect = ValidationException("Gmail not connected")

                # Act
                result = await send_email_tool.ainvoke({
                    "draft_id": "draft-123"
                })

                # Assert
                assert result["status"] == "failed"
                assert "Gmail not connected" in result["message"]
