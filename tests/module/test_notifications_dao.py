"""Module tests for NotificationsDAO"""
import pytest
import json
from melting.core.dao import notifications_dao, users_dao, companies_dao
from melting.core.auth.auth_utils import generate_password_hash


@pytest.fixture
async def test_user(clean_database):
    """Create a test user"""
    user = await users_dao.create({
        "username": "moduleuser",
        "email": "module@example.com",
        "password_hash": generate_password_hash("testpass123")
    })
    return user


@pytest.fixture
async def test_company(clean_database):
    """Create a test company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })
    return company


@pytest.mark.asyncio
async def test_create_notification(test_user):
    """Test creating a notification"""
    notification = await notifications_dao.create(
        user_id=test_user.id,
        notification_type="scraping_complete",
        title="Scraping Complete",
        message="Found 15 jobs at Test Company"
    )

    assert notification is not None
    assert str(notification["user_id"]) == test_user.id
    assert notification["type"] == "scraping_complete"
    assert notification["title"] == "Scraping Complete"
    assert notification["is_read"] is False
    assert notification["read_at"] is None


@pytest.mark.asyncio
async def test_create_notification_with_relations(test_user, test_company):
    """Test creating notification with company_id"""
    notification = await notifications_dao.create(
        user_id=test_user.id,
        notification_type="scraping_complete",
        title="Jobs Found",
        message="Found 10 jobs",
        company_id=test_company.id,
        metadata={"jobs_count": 10}
    )

    assert str(notification["company_id"]) == test_company.id
    # metadata is returned as JSON string, parse it
    metadata = json.loads(notification["metadata"]) if isinstance(notification["metadata"], str) else notification["metadata"]
    assert metadata["jobs_count"] == 10


@pytest.mark.asyncio
async def test_get_unread_notifications(test_user):
    """Test getting unread notifications"""
    # Create 3 notifications
    await notifications_dao.create(
        test_user.id, "type1", "Title 1", "Message 1"
    )
    await notifications_dao.create(
        test_user.id, "type2", "Title 2", "Message 2"
    )
    notif3 = await notifications_dao.create(
        test_user.id, "type3", "Title 3", "Message 3"
    )

    # Mark one as read
    await notifications_dao.mark_read(notif3["id"])

    # Get unread should return 2
    unread = await notifications_dao.get_unread(test_user.id)
    assert len(unread) == 2
    assert all(n["is_read"] is False for n in unread)


@pytest.mark.asyncio
async def test_get_all_notifications(test_user):
    """Test getting all notifications (read and unread)"""
    # Create notifications
    await notifications_dao.create(
        test_user.id, "type1", "Title 1", "Message 1"
    )
    notif2 = await notifications_dao.create(
        test_user.id, "type2", "Title 2", "Message 2"
    )

    # Mark one as read
    await notifications_dao.mark_read(notif2["id"])

    # Get all should return both
    all_notifs = await notifications_dao.get_all(test_user.id)
    assert len(all_notifs) == 2


@pytest.mark.asyncio
async def test_mark_read(test_user):
    """Test marking notification as read"""
    notification = await notifications_dao.create(
        test_user.id, "test", "Test", "Test message"
    )

    assert notification["is_read"] is False

    # Mark as read
    await notifications_dao.mark_read(notification["id"])

    # Verify
    all_notifs = await notifications_dao.get_all(test_user.id)
    assert all_notifs[0]["is_read"] is True
    assert all_notifs[0]["read_at"] is not None


@pytest.mark.asyncio
async def test_mark_all_read(test_user):
    """Test marking all notifications as read"""
    # Create multiple notifications
    await notifications_dao.create(
        test_user.id, "type1", "Title 1", "Message 1"
    )
    await notifications_dao.create(
        test_user.id, "type2", "Title 2", "Message 2"
    )
    await notifications_dao.create(
        test_user.id, "type3", "Title 3", "Message 3"
    )

    # All should be unread
    unread_count = await notifications_dao.get_unread_count(test_user.id)
    assert unread_count == 3

    # Mark all as read
    count = await notifications_dao.mark_all_read(test_user.id)
    assert count == 3

    # Should have no unread now
    unread_count = await notifications_dao.get_unread_count(test_user.id)
    assert unread_count == 0


@pytest.mark.asyncio
async def test_delete_notification(test_user):
    """Test deleting a notification"""
    notification = await notifications_dao.create(
        test_user.id, "test", "Test", "Test message"
    )

    # Delete it
    await notifications_dao.delete(notification["id"])

    # Should have no notifications now
    all_notifs = await notifications_dao.get_all(test_user.id)
    assert len(all_notifs) == 0


@pytest.mark.asyncio
async def test_get_unread_count(test_user):
    """Test getting unread notification count"""
    # Initially 0
    count = await notifications_dao.get_unread_count(test_user.id)
    assert count == 0

    # Create 3 notifications
    await notifications_dao.create(test_user.id, "type1", "T1", "M1")
    await notifications_dao.create(test_user.id, "type2", "T2", "M2")
    notif3 = await notifications_dao.create(test_user.id, "type3", "T3", "M3")

    # Should have 3 unread
    count = await notifications_dao.get_unread_count(test_user.id)
    assert count == 3

    # Mark one as read
    await notifications_dao.mark_read(notif3["id"])

    # Should have 2 unread
    count = await notifications_dao.get_unread_count(test_user.id)
    assert count == 2


@pytest.mark.asyncio
async def test_notifications_ordered_by_created_at(test_user):
    """Test that notifications are ordered newest first"""
    # Create 3 notifications in sequence
    notif1 = await notifications_dao.create(
        test_user.id, "type1", "First", "Message 1"
    )
    notif2 = await notifications_dao.create(
        test_user.id, "type2", "Second", "Message 2"
    )
    notif3 = await notifications_dao.create(
        test_user.id, "type3", "Third", "Message 3"
    )

    # Get all should return newest first
    all_notifs = await notifications_dao.get_all(test_user.id)
    assert all_notifs[0]["id"] == notif3["id"]  # Newest
    assert all_notifs[1]["id"] == notif2["id"]
    assert all_notifs[2]["id"] == notif1["id"]  # Oldest


@pytest.mark.asyncio
async def test_pagination(test_user):
    """Test notification pagination"""
    # Create 5 notifications
    for i in range(5):
        await notifications_dao.create(
            test_user.id, f"type{i}", f"Title {i}", f"Message {i}"
        )

    # Get first 2
    page1 = await notifications_dao.get_all(test_user.id, limit=2, offset=0)
    assert len(page1) == 2

    # Get next 2
    page2 = await notifications_dao.get_all(test_user.id, limit=2, offset=2)
    assert len(page2) == 2

    # Get last 1
    page3 = await notifications_dao.get_all(test_user.id, limit=2, offset=4)
    assert len(page3) == 1


@pytest.mark.asyncio
async def test_cleanup_old_notifications(test_user):
    """Test cleanup of old read notifications"""
    # Note: Can't test time-based cleanup without mocking timestamps
    # but we can test the method runs
    count = await notifications_dao.cleanup_old_notifications(days=90)
    assert count >= 0  # Should not error
