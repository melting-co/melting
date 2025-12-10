"""Module tests for ContactTrackingManager"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from melting.core.contacts.contact_tracking_manager import contact_tracking_manager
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

            tracking = await contact_tracking_manager.track_contact(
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
            await contact_tracking_manager.track_contact(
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
            await contact_tracking_manager.track_contact(
                user_id="test-user-id",
                contact_id=str(uuid4())
            )


@pytest.mark.asyncio
async def test_untrack_contact():
    """Test untracking a contact"""
    with patch('melting.core.dao.user_relations_dao.user_relations_dao') as mock_relations_dao:
        mock_relations_dao.untrack_contact = AsyncMock(return_value=True)

        result = await contact_tracking_manager.untrack_contact("test-user-id", "test-contact-id")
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

        updated = await contact_tracking_manager.update_contact_tracking(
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
        await contact_tracking_manager.update_contact_tracking(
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
            await contact_tracking_manager.update_contact_tracking(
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

        updated = await contact_tracking_manager.record_contact_outreach(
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

        updated = await contact_tracking_manager.schedule_followup(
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

        tracked = await contact_tracking_manager.get_tracked_contacts("test-user-id")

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

        leads = await contact_tracking_manager.get_tracked_contacts("test-user-id", status="lead")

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

        needing_followup = await contact_tracking_manager.get_contacts_needing_followup("test-user-id")

        assert len(needing_followup) == 1
        assert needing_followup[0]["contact_id"] == "contact-1"
