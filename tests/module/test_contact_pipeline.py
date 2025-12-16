"""Module tests for ContactPipeline"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from melting.core.pipeline.contact_pipeline import contact_pipeline
from melting.core.exceptions import ValidationException, ResourceNotFoundException


@pytest.mark.asyncio
async def test_track_contact():
    """Test tracking a contact"""
    mock_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith",
        "company_id": "test-company-id"
    }

    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "researching",
        "notes": "Potential lead",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
            mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)
            mock_relations_dao.track_contact = AsyncMock(return_value=mock_tracking)

            tracking = await contact_pipeline.track(
                user_id="test-user-id",
                contact_id="test-contact-id",
                status="researching",
                notes="Potential lead"
            )

            assert tracking["user_id"] == "test-user-id"
            assert tracking["contact_id"] == "test-contact-id"
            assert tracking["status"] == "researching"
            assert tracking["notes"] == "Potential lead"


@pytest.mark.asyncio
async def test_track_contact_invalid_status():
    """Test that tracking with invalid status fails"""
    mock_contact = {
        "id": "test-contact-id",
        "first_name": "Jane",
        "last_name": "Smith"
    }

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=mock_contact)

        with pytest.raises(ValidationException, match="Invalid status"):
            await contact_pipeline.track(
                user_id="test-user-id",
                contact_id="test-contact-id",
                status="invalid_status"
            )


@pytest.mark.asyncio
async def test_track_contact_not_found():
    """Test that tracking non-existent contact fails"""
    from uuid import uuid4

    with patch('melting.core.dao.contacts_dao.contacts_dao') as mock_contacts_dao:
        mock_contacts_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact not found"):
            await contact_pipeline.track(
                user_id="test-user-id",
                contact_id=str(uuid4())
            )


@pytest.mark.asyncio
async def test_untrack_contact():
    """Test untracking a contact"""
    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.untrack_contact = AsyncMock(return_value=True)

        result = await contact_pipeline.untrack("test-user-id", "test-contact-id")
        assert result is True


@pytest.mark.asyncio
async def test_update_contact_tracking():
    """Test updating contact tracking status"""
    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "outreach_sent",
        "notes": "Sent LinkedIn message",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=mock_tracking)

        updated = await contact_pipeline.update_status(
            user_id="test-user-id",
            contact_id="test-contact-id",
            status="outreach_sent",
            notes="Sent LinkedIn message"
        )

        assert updated["status"] == "outreach_sent"
        assert updated["notes"] == "Sent LinkedIn message"


@pytest.mark.asyncio
async def test_update_contact_tracking_invalid_status():
    """Test that updating with invalid status fails"""
    with pytest.raises(ValidationException, match="Invalid status"):
        await contact_pipeline.update_status(
            user_id="test-user-id",
            contact_id="test-contact-id",
            status="invalid_status"
        )


@pytest.mark.asyncio
async def test_update_contact_tracking_not_tracked():
    """Test that updating non-tracked contact fails"""
    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=None)

        with pytest.raises(ResourceNotFoundException, match="Contact tracking not found"):
            await contact_pipeline.update_status(
                user_id="test-user-id",
                contact_id="test-contact-id",
                status="outreach_sent"
            )


@pytest.mark.asyncio
async def test_record_contact_outreach():
    """Test recording contact outreach"""
    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "outreach_sent",
        "last_contact_date": datetime.now(),
        "notes": "Sent intro email",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=mock_tracking)

        updated = await contact_pipeline.record_outreach(
            user_id="test-user-id",
            contact_id="test-contact-id",
            notes="Sent intro email"
        )

        assert updated["status"] == "outreach_sent"
        assert updated["last_contact_date"] is not None
        assert updated["notes"] == "Sent intro email"


@pytest.mark.asyncio
async def test_schedule_followup():
    """Test scheduling followup with a contact"""
    followup_date = datetime.now() + timedelta(days=7)
    mock_tracking = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "next_followup_date": followup_date,
        "notes": "Follow up next week",
        "created_at": datetime.now(),
        "updated_at": datetime.now()
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_contact_tracking = AsyncMock(return_value=mock_tracking)

        updated = await contact_pipeline.schedule_followup(
            user_id="test-user-id",
            contact_id="test-contact-id",
            followup_date=followup_date,
            notes="Follow up next week"
        )

        assert updated["next_followup_date"] is not None
        assert updated["notes"] == "Follow up next week"


@pytest.mark.asyncio
async def test_get_tracked_contacts():
    """Test getting all tracked contacts"""
    mock_tracked = [
        {
            "user_id": "test-user-id",
            "contact_id": "contact-1",
            "status": "researching"
        },
        {
            "user_id": "test-user-id",
            "contact_id": "contact-2",
            "status": "outreach_sent"
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_user_contacts = AsyncMock(return_value=mock_tracked)

        tracked = await contact_pipeline.get_tracked("test-user-id")

        assert len(tracked) == 2


@pytest.mark.asyncio
async def test_get_tracked_contacts_filtered_by_status():
    """Test getting tracked contacts filtered by status"""
    mock_leads = [
        {
            "user_id": "test-user-id",
            "contact_id": "contact-2",
            "status": "lead"
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_user_contacts = AsyncMock(return_value=mock_leads)

        leads = await contact_pipeline.get_tracked("test-user-id", status="lead")

        assert len(leads) == 1
        assert leads[0]["status"] == "lead"


@pytest.mark.asyncio
async def test_get_contacts_needing_followup():
    """Test getting contacts needing followup"""
    mock_needing_followup = [
        {
            "user_id": "test-user-id",
            "contact_id": "contact-1",
            "status": "outreach_sent",
            "next_followup_date": datetime.now() - timedelta(days=1)
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_contacts_needing_followup = AsyncMock(return_value=mock_needing_followup)

        needing_followup = await contact_pipeline.get_needing_followup("test-user-id")

        assert len(needing_followup) == 1
        assert needing_followup[0]["contact_id"] == "contact-1"


# ============================================
# INBOX MONITORING TESTS
# ============================================


@pytest.mark.asyncio
async def test_get_contacts_to_monitor():
    """Test getting contacts to monitor for inbox scanning"""
    mock_cold = [
        {
            "contact_id": "cold-contact-1",
            "status": "outreach_sent",
            "first_name": "John",
            "last_name": "Doe",
            "contact_email": "john@example.com",
            "company_name": "Acme Corp"
        }
    ]
    mock_warm = [
        {
            "contact_id": "warm-contact-1",
            "status": "responded",
            "first_name": "Jane",
            "last_name": "Smith",
            "contact_email": "jane@example.com",
            "company_name": "Tech Inc"
        },
        {
            "contact_id": "warm-contact-2",
            "status": "lead",
            "first_name": "Bob",
            "last_name": "Wilson",
            "contact_email": "bob@example.com",
            "company_name": "StartupXYZ"
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        # First call for cold contacts, second for warm
        mock_relations_dao.get_tracked_contacts_by_statuses = AsyncMock(
            side_effect=[mock_cold, mock_warm]
        )

        result = await contact_pipeline.get_contacts_to_monitor("test-user-id")

        assert "cold" in result
        assert "warm" in result
        assert len(result["cold"]) == 1
        assert len(result["warm"]) == 2
        assert result["cold"][0]["status"] == "outreach_sent"
        assert result["warm"][0]["status"] == "responded"


@pytest.mark.asyncio
async def test_get_contacts_to_monitor_empty_user_id():
    """Test that empty user_id raises ValidationException"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await contact_pipeline.get_contacts_to_monitor("")


@pytest.mark.asyncio
async def test_mark_responded_from_outreach_sent():
    """Test marking contact as responded from outreach_sent status"""
    mock_updated = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "responded",
        "followup_count": 0
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.update_tracking_status = AsyncMock(return_value=mock_updated)
        mock_relations_dao.reset_followup_count = AsyncMock(return_value=mock_updated)

        new_status = await contact_pipeline.mark_responded(
            user_id="test-user-id",
            contact_id="test-contact-id",
            previous_status="outreach_sent"
        )

        assert new_status == "responded"
        mock_relations_dao.update_tracking_status.assert_called_once_with(
            "test-user-id", "test-contact-id", "responded"
        )
        mock_relations_dao.reset_followup_count.assert_called_once()


@pytest.mark.asyncio
async def test_mark_responded_from_responded_status():
    """Test marking contact as responded when already responded - no status change"""
    mock_updated = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "responded",
        "followup_count": 0
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.reset_followup_count = AsyncMock(return_value=mock_updated)

        new_status = await contact_pipeline.mark_responded(
            user_id="test-user-id",
            contact_id="test-contact-id",
            previous_status="responded"
        )

        assert new_status == "responded"
        # update_tracking_status should NOT be called for responded -> responded
        mock_relations_dao.update_tracking_status = AsyncMock()
        mock_relations_dao.reset_followup_count.assert_called_once()


@pytest.mark.asyncio
async def test_mark_responded_from_lead_status():
    """Test marking contact as responded when already a lead - no status change"""
    mock_updated = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "lead",
        "followup_count": 0
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.reset_followup_count = AsyncMock(return_value=mock_updated)

        new_status = await contact_pipeline.mark_responded(
            user_id="test-user-id",
            contact_id="test-contact-id",
            previous_status="lead"
        )

        assert new_status == "lead"
        mock_relations_dao.reset_followup_count.assert_called_once()


@pytest.mark.asyncio
async def test_mark_responded_empty_user_id():
    """Test that empty user_id raises ValidationException"""
    with pytest.raises(ValidationException, match="User ID is required"):
        await contact_pipeline.mark_responded("", "test-contact-id", "outreach_sent")


@pytest.mark.asyncio
async def test_mark_responded_empty_contact_id():
    """Test that empty contact_id raises ValidationException"""
    with pytest.raises(ValidationException, match="Contact ID is required"):
        await contact_pipeline.mark_responded("test-user-id", "", "outreach_sent")


@pytest.mark.asyncio
async def test_increment_followup_count():
    """Test incrementing followup count"""
    mock_updated = {
        "user_id": "test-user-id",
        "contact_id": "test-contact-id",
        "status": "outreach_sent",
        "followup_count": 2
    }

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.increment_followup_count = AsyncMock(return_value=mock_updated)

        new_count = await contact_pipeline.increment_followup_count(
            user_id="test-user-id",
            contact_id="test-contact-id"
        )

        assert new_count == 2
        mock_relations_dao.increment_followup_count.assert_called_once_with(
            "test-user-id", "test-contact-id"
        )


@pytest.mark.asyncio
async def test_get_contacts_needing_followup_by_days():
    """Test getting contacts needing followup based on business days"""
    # Contact with last_contact_date 5 business days ago and 1 follow-up
    five_days_ago = datetime.now() - timedelta(days=7)  # Approximate 5 business days
    mock_contacts = [
        {
            "contact_id": "contact-1",
            "status": "outreach_sent",
            "last_contact_date": five_days_ago,
            "followup_count": 1,
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@example.com",
            "company_name": "Acme Corp"
        },
        {
            "contact_id": "contact-2",
            "status": "responded",
            "last_contact_date": five_days_ago,
            "followup_count": 2,
            "first_name": "Jane",
            "last_name": "Smith",
            "email": "jane@example.com",
            "company_name": "Tech Inc"
        },
        {
            "contact_id": "contact-3",
            "status": "outreach_sent",
            "last_contact_date": five_days_ago,
            "followup_count": 3,  # At max - should NOT be included
            "first_name": "Bob",
            "last_name": "Wilson",
            "email": "bob@example.com",
            "company_name": "StartupXYZ"
        },
        {
            "contact_id": "contact-4",
            "status": "outreach_sent",
            "last_contact_date": None,  # No last_contact_date - should be skipped
            "followup_count": 0,
            "first_name": "Alice",
            "last_name": "Brown",
            "email": "alice@example.com",
            "company_name": "NewCo"
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_contacts_with_tracking_info = AsyncMock(return_value=mock_contacts)

        result = await contact_pipeline.get_contacts_needing_followup_by_days("test-user-id")

        # Should include contact-1 and contact-2 (below max follow-ups, threshold exceeded)
        # Should exclude contact-3 (at max follow-ups) and contact-4 (no last_contact_date)
        assert len(result) == 2
        contact_ids = [c["contact_id"] for c in result]
        assert "contact-1" in contact_ids
        assert "contact-2" in contact_ids
        assert "contact-3" not in contact_ids
        assert "contact-4" not in contact_ids

        # Verify days_since_contact was added
        for contact in result:
            assert "days_since_contact" in contact


@pytest.mark.asyncio
async def test_get_contacts_for_dead_lead():
    """Test getting contacts that should be marked as dead_lead"""
    # Contact with 3+ follow-ups and threshold exceeded
    five_days_ago = datetime.now() - timedelta(days=7)  # Approximate 5 business days
    mock_contacts = [
        {
            "contact_id": "contact-1",
            "status": "outreach_sent",
            "last_contact_date": five_days_ago,
            "followup_count": 3,  # At max - should be included
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@example.com",
            "company_name": "Acme Corp"
        },
        {
            "contact_id": "contact-2",
            "status": "responded",
            "last_contact_date": five_days_ago,
            "followup_count": 4,  # Over max - should be included
            "first_name": "Jane",
            "last_name": "Smith",
            "email": "jane@example.com",
            "company_name": "Tech Inc"
        },
        {
            "contact_id": "contact-3",
            "status": "outreach_sent",
            "last_contact_date": five_days_ago,
            "followup_count": 2,  # Below max - should NOT be included
            "first_name": "Bob",
            "last_name": "Wilson",
            "email": "bob@example.com",
            "company_name": "StartupXYZ"
        },
        {
            "contact_id": "contact-4",
            "status": "lead",
            "last_contact_date": datetime.now() - timedelta(days=1),  # Threshold not exceeded
            "followup_count": 3,
            "first_name": "Alice",
            "last_name": "Brown",
            "email": "alice@example.com",
            "company_name": "NewCo"
        }
    ]

    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.get_contacts_with_tracking_info = AsyncMock(return_value=mock_contacts)

        result = await contact_pipeline.get_contacts_for_dead_lead("test-user-id")

        # Should include contact-1 and contact-2 (at/over max follow-ups, threshold exceeded)
        # Should exclude contact-3 (below max) and contact-4 (threshold not exceeded)
        assert len(result) == 2
        contact_ids = [c["contact_id"] for c in result]
        assert "contact-1" in contact_ids
        assert "contact-2" in contact_ids
        assert "contact-3" not in contact_ids
        assert "contact-4" not in contact_ids


@pytest.mark.asyncio
async def test_dead_lead_status_is_valid():
    """Test that dead_lead is a valid tracking status"""
    from melting.core.pipeline.contact_pipeline import VALID_CONTACT_TRACKING_STATUSES

    assert "dead_lead" in VALID_CONTACT_TRACKING_STATUSES
