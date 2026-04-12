"""
Tests for DigestDAO - Daily digest audit trail

Tests CRUD operations on digest_history table.
Schema: id (UUID), user_id (UUID FK), digest_date (DATE), digest_json (JSONB),
        email_sent (BOOLEAN), email_message_id (VARCHAR), error_message (TEXT),
        created_at (TIMESTAMPTZ), UNIQUE(user_id, digest_date)
"""
from datetime import date

import pytest

from melting.core.dao.digest_dao import digest_dao
from melting.core.exceptions import SystemOperationException


class TestDigestCreate:
    """Tests for creating digest records."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_create_digest(self, test_user):
        """Create a digest and verify all returned fields."""
        digest_json = {
            "signals": [{"type": "hiring", "company": "Acme"}],
            "summary": "1 new signal today",
        }

        result = await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 19),
            digest_json=digest_json,
        )

        assert result["id"] is not None
        assert str(result["user_id"]) == str(test_user.id)
        assert result["digest_date"] == date(2026, 3, 19)
        assert result["email_sent"] is False
        assert result["email_message_id"] is None
        assert result["error_message"] is None
        assert result["created_at"] is not None

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_create_duplicate_user_date_raises(self, test_user):
        """Unique constraint on (user_id, digest_date) prevents duplicates."""
        digest_json = {"summary": "first"}

        await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 18),
            digest_json=digest_json,
        )

        with pytest.raises(SystemOperationException):
            await digest_dao.create(
                user_id=test_user.id,
                digest_date=date(2026, 3, 18),
                digest_json={"summary": "duplicate"},
            )

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_create_same_date_different_users(self, test_user, second_user):
        """Different users can have digests on the same date."""
        digest_json = {"summary": "daily digest"}

        result_a = await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 17),
            digest_json=digest_json,
        )
        result_b = await digest_dao.create(
            user_id=second_user.id,
            digest_date=date(2026, 3, 17),
            digest_json=digest_json,
        )

        assert result_a["id"] != result_b["id"]
        assert str(result_a["user_id"]) != str(result_b["user_id"])


class TestGetByUserAndDate:
    """Tests for fetching a specific digest by user and date."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_existing_digest(self, test_user):
        """Fetch a digest that exists."""
        digest_json = {"signals": [], "summary": "nothing new"}
        created = await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 15),
            digest_json=digest_json,
        )

        result = await digest_dao.get_by_user_and_date(
            user_id=test_user.id,
            digest_date=date(2026, 3, 15),
        )

        assert result is not None
        assert result["id"] == created["id"]
        assert result["digest_date"] == date(2026, 3, 15)

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_nonexistent_digest_returns_none(self, test_user):
        """Returns None when no digest exists for user+date."""
        result = await digest_dao.get_by_user_and_date(
            user_id=test_user.id,
            digest_date=date(2025, 1, 1),
        )

        assert result is None

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_does_not_cross_users(self, test_user, second_user):
        """Digest for user A is not returned when querying user B."""
        await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 14),
            digest_json={"summary": "user A digest"},
        )

        result = await digest_dao.get_by_user_and_date(
            user_id=second_user.id,
            digest_date=date(2026, 3, 14),
        )

        assert result is None


class TestGetHistoryByUser:
    """Tests for paginated digest history."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_history_ordered_by_date_desc(self, test_user):
        """History returns digests in reverse chronological order."""
        for day in [10, 12, 11]:
            await digest_dao.create(
                user_id=test_user.id,
                digest_date=date(2026, 3, day),
                digest_json={"day": day},
            )

        history = await digest_dao.get_history_by_user(user_id=test_user.id)

        assert len(history) == 3
        assert history[0]["digest_date"] == date(2026, 3, 12)
        assert history[1]["digest_date"] == date(2026, 3, 11)
        assert history[2]["digest_date"] == date(2026, 3, 10)

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_history_empty(self, test_user):
        """Returns empty list when user has no digests."""
        history = await digest_dao.get_history_by_user(user_id=test_user.id)

        assert history == []

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_history_pagination_limit(self, test_user):
        """Limit controls how many results are returned."""
        for day in range(1, 6):
            await digest_dao.create(
                user_id=test_user.id,
                digest_date=date(2026, 3, day),
                digest_json={"day": day},
            )

        history = await digest_dao.get_history_by_user(
            user_id=test_user.id, limit=2,
        )

        assert len(history) == 2
        # Most recent first
        assert history[0]["digest_date"] == date(2026, 3, 5)
        assert history[1]["digest_date"] == date(2026, 3, 4)

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_history_pagination_offset(self, test_user):
        """Offset skips the first N results."""
        for day in range(1, 6):
            await digest_dao.create(
                user_id=test_user.id,
                digest_date=date(2026, 3, day),
                digest_json={"day": day},
            )

        history = await digest_dao.get_history_by_user(
            user_id=test_user.id, limit=2, offset=2,
        )

        assert len(history) == 2
        assert history[0]["digest_date"] == date(2026, 3, 3)
        assert history[1]["digest_date"] == date(2026, 3, 2)

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_get_history_does_not_cross_users(self, test_user, second_user):
        """History only returns digests for the requested user."""
        await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 8),
            digest_json={"owner": "user_a"},
        )
        await digest_dao.create(
            user_id=second_user.id,
            digest_date=date(2026, 3, 8),
            digest_json={"owner": "user_b"},
        )

        history = await digest_dao.get_history_by_user(user_id=test_user.id)

        assert len(history) == 1
        assert str(history[0]["user_id"]) == str(test_user.id)


class TestMarkEmailSent:
    """Tests for marking a digest as emailed."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_mark_email_sent(self, test_user):
        """Sets email_sent=True and stores message ID."""
        created = await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 7),
            digest_json={"summary": "to be sent"},
        )

        await digest_dao.mark_email_sent(
            digest_id=str(created["id"]),
            email_message_id="msg_abc123",
        )

        result = await digest_dao.get_by_user_and_date(
            user_id=test_user.id,
            digest_date=date(2026, 3, 7),
        )

        assert result["email_sent"] is True
        assert result["email_message_id"] == "msg_abc123"


class TestMarkEmailFailed:
    """Tests for marking a digest email as failed."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_mark_email_failed(self, test_user):
        """Sets email_sent=False and stores error message."""
        created = await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 6),
            digest_json={"summary": "will fail"},
        )

        await digest_dao.mark_email_failed(
            digest_id=str(created["id"]),
            error_message="SMTP connection refused",
        )

        result = await digest_dao.get_by_user_and_date(
            user_id=test_user.id,
            digest_date=date(2026, 3, 6),
        )

        assert result["email_sent"] is False
        assert result["error_message"] == "SMTP connection refused"

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_mark_email_failed_after_sent(self, test_user):
        """A previously sent digest can be marked as failed (retry scenario)."""
        created = await digest_dao.create(
            user_id=test_user.id,
            digest_date=date(2026, 3, 5),
            digest_json={"summary": "sent then failed"},
        )

        await digest_dao.mark_email_sent(
            digest_id=str(created["id"]),
            email_message_id="msg_xyz789",
        )
        await digest_dao.mark_email_failed(
            digest_id=str(created["id"]),
            error_message="Delivery bounced",
        )

        result = await digest_dao.get_by_user_and_date(
            user_id=test_user.id,
            digest_date=date(2026, 3, 5),
        )

        assert result["email_sent"] is False
        assert result["error_message"] == "Delivery bounced"
