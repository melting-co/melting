"""Module tests for CompanyPipelineManager"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch

from melting.core.companies.company_pipeline_manager import company_pipeline_manager
from melting.core.exceptions import ValidationException, ResourceNotFoundException


@pytest.mark.asyncio
async def test_get_pipeline_companies():
    """Test getting pipeline companies"""
    mock_companies = [
        {
            "company_id": "company-1",
            "company_name": "Stripe",
            "status": "researching",
            "priority": "high",
            "interested_job_ids": [],
            "contacts_count": 2,
            "contacts_responded": 0
        }
    ]

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_dao.get_pipeline_companies = AsyncMock(return_value=mock_companies)
            mock_dao.get_pipeline_companies_count = AsyncMock(return_value=1)
            mock_jobs_dao.get_by_ids = AsyncMock(return_value=[])

            result = await company_pipeline_manager.get_pipeline_companies(
                user_id="user-1",
                status="researching"
            )

            assert result["total"] == 1
            assert len(result["companies"]) == 1
            assert result["companies"][0]["company_name"] == "Stripe"


@pytest.mark.asyncio
async def test_get_pipeline_companies_invalid_status():
    """Test that invalid status raises ValidationException"""
    with pytest.raises(ValidationException, match="Invalid status"):
        await company_pipeline_manager.get_pipeline_companies(
            user_id="user-1",
            status="invalid_status"
        )


@pytest.mark.asyncio
async def test_get_pipeline_companies_invalid_priority():
    """Test that invalid priority raises ValidationException"""
    with pytest.raises(ValidationException, match="Invalid priority"):
        await company_pipeline_manager.get_pipeline_companies(
            user_id="user-1",
            priority="invalid_priority"
        )


@pytest.mark.asyncio
async def test_update_company_status_valid_transition():
    """Test valid status transition"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching",
        "priority": "medium"
    }

    mock_updated = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "outreach_started",
        "priority": "medium",
        "outreach_started_at": datetime.now()
    }

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)
        mock_dao.update_company_status = AsyncMock(return_value=mock_updated)

        result = await company_pipeline_manager.update_company_status(
            user_id="user-1",
            company_id="company-1",
            new_status="outreach_started"
        )

        assert result["previous_status"] == "researching"
        assert result["new_status"] == "outreach_started"


@pytest.mark.asyncio
async def test_update_company_status_invalid_transition():
    """Test that invalid status transitions raise ValidationException"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching",
        "priority": "medium"
    }

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)

        # Can't go directly from researching to interviewing
        with pytest.raises(ValidationException, match="Cannot transition"):
            await company_pipeline_manager.update_company_status(
                user_id="user-1",
                company_id="company-1",
                new_status="interviewing"
            )


@pytest.mark.asyncio
async def test_update_company_status_not_found():
    """Test that updating non-tracked company raises ResourceNotFoundException"""
    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_company_tracking = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="not in your pipeline"):
            await company_pipeline_manager.update_company_status(
                user_id="user-1",
                company_id="company-1",
                new_status="outreach_started"
            )


@pytest.mark.asyncio
async def test_update_company_priority():
    """Test updating company priority"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching",
        "priority": "medium"
    }

    mock_updated = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching",
        "priority": "high"
    }

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)
        mock_dao.update_company_priority = AsyncMock(return_value=mock_updated)

        result = await company_pipeline_manager.update_company_priority(
            user_id="user-1",
            company_id="company-1",
            priority="high"
        )

        assert result["priority"] == "high"


@pytest.mark.asyncio
async def test_update_company_priority_invalid():
    """Test that invalid priority raises ValidationException"""
    with pytest.raises(ValidationException, match="Invalid priority"):
        await company_pipeline_manager.update_company_priority(
            user_id="user-1",
            company_id="company-1",
            priority="super_high"
        )


@pytest.mark.asyncio
async def test_maybe_advance_company_status_outreach_sent():
    """Test auto-advance from researching to outreach_started"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching"
    }

    mock_contacts = [
        {"contact_id": "contact-1", "status": "outreach_sent"}
    ]

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)
        mock_dao.get_user_contacts_at_company = AsyncMock(return_value=mock_contacts)
        mock_dao.update_company_status = AsyncMock(return_value={})

        result = await company_pipeline_manager.maybe_advance_company_status(
            user_id="user-1",
            company_id="company-1"
        )

        assert result is not None
        assert result["new_status"] == "outreach_started"
        assert result["auto_update"] is True


@pytest.mark.asyncio
async def test_maybe_advance_company_status_responded():
    """Test auto-advance from outreach_started to in_conversation"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "outreach_started"
    }

    mock_contacts = [
        {"contact_id": "contact-1", "status": "responded"}
    ]

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)
        mock_dao.get_user_contacts_at_company = AsyncMock(return_value=mock_contacts)
        mock_dao.update_company_status = AsyncMock(return_value={})

        result = await company_pipeline_manager.maybe_advance_company_status(
            user_id="user-1",
            company_id="company-1"
        )

        assert result is not None
        assert result["new_status"] == "in_conversation"
        assert result["reason"] == "contact_responded"


@pytest.mark.asyncio
async def test_maybe_advance_company_status_no_change():
    """Test that manual statuses don't auto-advance"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "interviewing"  # Manual stage
    }

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)

        result = await company_pipeline_manager.maybe_advance_company_status(
            user_id="user-1",
            company_id="company-1"
        )

        # Should return None - no auto-advance for manual stages
        assert result is None


@pytest.mark.asyncio
async def test_get_pipeline_stats():
    """Test getting pipeline statistics"""
    mock_summary = {
        "researching": 5,
        "outreach_started": 3,
        "in_conversation": 2,
        "interviewing": 1
    }

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        mock_dao.get_pipeline_summary = AsyncMock(return_value=mock_summary)
        mock_dao.get_pipeline_companies_count = AsyncMock(side_effect=[3, 6, 2])

        result = await company_pipeline_manager.get_pipeline_stats(user_id="user-1")

        assert result["total_companies"] == 11
        assert "pipeline_summary" in result
        assert "response_rate" in result
        assert "by_priority" in result


@pytest.mark.asyncio
async def test_update_interested_jobs():
    """Test updating interested jobs"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching"
    }

    mock_jobs = [
        {"id": "job-1", "company_id": "company-1", "title": "Backend Engineer"},
        {"id": "job-2", "company_id": "company-1", "title": "Frontend Engineer"}
    ]

    mock_updated = {
        "user_id": "user-1",
        "company_id": "company-1",
        "interested_job_ids": ["job-1", "job-2"]
    }

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)
            mock_dao.update_interested_jobs = AsyncMock(return_value=mock_updated)
            mock_jobs_dao.get_by_ids = AsyncMock(return_value=mock_jobs)

            result = await company_pipeline_manager.update_interested_jobs(
                user_id="user-1",
                company_id="company-1",
                job_ids=["job-1", "job-2"]
            )

            assert result["interested_job_ids"] == ["job-1", "job-2"]


@pytest.mark.asyncio
async def test_update_interested_jobs_invalid_ids():
    """Test that invalid job IDs raise ValidationException"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching"
    }

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)
            mock_jobs_dao.get_by_ids = AsyncMock(return_value=[])  # No jobs found

            with pytest.raises(ValidationException, match="Job IDs not found"):
                await company_pipeline_manager.update_interested_jobs(
                    user_id="user-1",
                    company_id="company-1",
                    job_ids=["invalid-job-id"]
                )


@pytest.mark.asyncio
async def test_update_interested_jobs_wrong_company():
    """Test that jobs from wrong company raise ValidationException"""
    mock_tracking = {
        "user_id": "user-1",
        "company_id": "company-1",
        "status": "researching"
    }

    mock_jobs = [
        {"id": "job-1", "company_id": "company-2", "title": "Backend Engineer"}  # Wrong company
    ]

    with patch("melting.core.dao.user_relations_dao.user_relations_dao") as mock_dao:
        with patch("melting.core.dao.jobs_dao.jobs_dao") as mock_jobs_dao:
            mock_dao.get_company_tracking = AsyncMock(return_value=mock_tracking)
            mock_jobs_dao.get_by_ids = AsyncMock(return_value=mock_jobs)

            with pytest.raises(ValidationException, match="do not belong to this company"):
                await company_pipeline_manager.update_interested_jobs(
                    user_id="user-1",
                    company_id="company-1",
                    job_ids=["job-1"]
                )
