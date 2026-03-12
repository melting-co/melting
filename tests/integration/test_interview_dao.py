"""Tests for InterviewDAO - CRUD and query operations."""

import pytest
from datetime import datetime, timezone, timedelta

from melting.core.dao.interview_dao import interview_dao


class TestInterviewCreate:
    """Tests for creating interviews."""

    @pytest.mark.asyncio
    async def test_create_interview(self, test_user, test_company, test_job):
        """Test creating an interview with all fields."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=3)
        interview = await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            job_id=test_job.id,
            scheduled_at=scheduled,
            interview_type="technical",
            duration_minutes=90,
            location="https://zoom.us/j/123",
            round_number=1,
            prep_notes="Review system design",
        )

        assert interview.id is not None
        assert interview.user_id == test_user.id
        assert interview.company_id == test_company.id
        assert interview.job_id == test_job.id
        assert interview.interview_type == "technical"
        assert interview.duration_minutes == 90
        assert interview.location == "https://zoom.us/j/123"
        assert interview.round_number == 1
        assert interview.status == "scheduled"
        assert interview.prep_notes == "Review system design"

    @pytest.mark.asyncio
    async def test_create_interview_without_job(self, test_user, test_company):
        """Test creating an informational interview without a job."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=1)
        interview = await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="informational",
        )

        assert interview.job_id is None
        assert interview.interview_type == "informational"
        assert interview.duration_minutes == 60  # default


class TestInterviewGet:
    """Tests for retrieving interviews."""

    @pytest.mark.asyncio
    async def test_get_interview(self, test_user, test_company):
        """Test getting a single interview by ID."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=2)
        created = await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="phone_screen",
        )

        interview = await interview_dao.get(test_user.id, created.id)
        assert interview is not None
        assert interview.id == created.id
        assert interview.interview_type == "phone_screen"

    @pytest.mark.asyncio
    async def test_get_interview_not_found(self, test_user):
        """Test getting a non-existent interview returns None."""
        interview = await interview_dao.get(
            test_user.id, "00000000-0000-0000-0000-000000000000"
        )
        assert interview is None

    @pytest.mark.asyncio
    async def test_get_interview_wrong_user(self, test_user, second_user, test_company):
        """Test user can only get their own interviews."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=2)
        created = await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        interview = await interview_dao.get(second_user.id, created.id)
        assert interview is None


class TestInterviewUpdate:
    """Tests for updating interviews."""

    @pytest.mark.asyncio
    async def test_update_interview(self, test_user, test_company):
        """Test updating interview fields."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=2)
        created = await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        new_time = datetime.now(timezone.utc) + timedelta(days=5)
        updated = await interview_dao.update(
            user_id=test_user.id,
            interview_id=created.id,
            scheduled_at=new_time,
            status="rescheduled",
            notes="Moved to Friday",
        )

        assert updated is not None
        assert updated.status == "rescheduled"
        assert updated.notes == "Moved to Friday"

    @pytest.mark.asyncio
    async def test_update_interview_not_found(self, test_user):
        """Test updating non-existent interview returns None."""
        result = await interview_dao.update(
            user_id=test_user.id,
            interview_id="00000000-0000-0000-0000-000000000000",
            status="cancelled",
        )
        assert result is None


class TestInterviewDelete:
    """Tests for deleting interviews."""

    @pytest.mark.asyncio
    async def test_delete_interview(self, test_user, test_company):
        """Test deleting an interview."""
        scheduled = datetime.now(timezone.utc) + timedelta(days=2)
        created = await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=scheduled,
            interview_type="technical",
        )

        result = await interview_dao.delete(test_user.id, created.id)
        assert result is True

        interview = await interview_dao.get(test_user.id, created.id)
        assert interview is None

    @pytest.mark.asyncio
    async def test_delete_interview_not_found(self, test_user):
        """Test deleting non-existent interview returns False."""
        result = await interview_dao.delete(
            test_user.id, "00000000-0000-0000-0000-000000000000"
        )
        assert result is False


class TestInterviewQueries:
    """Tests for interview query methods."""

    @pytest.mark.asyncio
    async def test_get_by_job(self, test_user, test_company, test_job):
        """Test getting all interviews for a job."""
        base_time = datetime.now(timezone.utc) + timedelta(days=1)
        for i in range(3):
            await interview_dao.create(
                user_id=test_user.id,
                company_id=test_company.id,
                job_id=test_job.id,
                scheduled_at=base_time + timedelta(days=i * 7),
                interview_type="technical",
                round_number=i + 1,
            )

        interviews = await interview_dao.get_by_job(test_user.id, test_job.id)
        assert len(interviews) == 3

    @pytest.mark.asyncio
    async def test_get_by_company(self, test_user, test_company):
        """Test getting all interviews for a company."""
        base_time = datetime.now(timezone.utc) + timedelta(days=1)
        for i in range(2):
            await interview_dao.create(
                user_id=test_user.id,
                company_id=test_company.id,
                scheduled_at=base_time + timedelta(days=i),
                interview_type="informational",
            )

        interviews = await interview_dao.get_by_company(test_user.id, test_company.id)
        assert len(interviews) == 2

    @pytest.mark.asyncio
    async def test_get_upcoming(self, test_user, test_company):
        """Test getting upcoming interviews within N days."""
        now = datetime.now(timezone.utc)

        # Future interview (3 days out)
        await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=now + timedelta(days=3),
            interview_type="technical",
        )
        # Future interview (10 days out)
        await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=now + timedelta(days=10),
            interview_type="onsite",
        )
        # Past interview (should not appear)
        await interview_dao.create(
            user_id=test_user.id,
            company_id=test_company.id,
            scheduled_at=now - timedelta(days=1),
            interview_type="phone_screen",
            status="completed",
        )

        upcoming_7 = await interview_dao.get_upcoming(test_user.id, days=7)
        assert len(upcoming_7) == 1
        assert upcoming_7[0].interview_type == "technical"

        upcoming_14 = await interview_dao.get_upcoming(test_user.id, days=14)
        assert len(upcoming_14) == 2

    @pytest.mark.asyncio
    async def test_get_by_user(self, test_user, test_company):
        """Test getting all interviews for a user with pagination."""
        base_time = datetime.now(timezone.utc) + timedelta(days=1)
        for i in range(5):
            await interview_dao.create(
                user_id=test_user.id,
                company_id=test_company.id,
                scheduled_at=base_time + timedelta(days=i),
                interview_type="technical",
            )

        interviews, total = await interview_dao.get_by_user(
            test_user.id, limit=3, offset=0
        )
        assert len(interviews) == 3
        assert total == 5

        interviews_page2, total2 = await interview_dao.get_by_user(
            test_user.id, limit=3, offset=3
        )
        assert len(interviews_page2) == 2
        assert total2 == 5
