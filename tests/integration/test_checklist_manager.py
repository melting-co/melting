"""
Tests for ChecklistManager - aggregates actionable items for dashboard.
"""
import pytest
from datetime import datetime, timezone, timedelta


class TestChecklistManager:
    """Tests for ChecklistManager."""

    @pytest.mark.asyncio
    async def test_returns_empty_items_when_no_data(self, test_user):
        """Returns empty items list and zero counts when no data exists."""
        from melting.core.checklist_manager import checklist_manager

        result = await checklist_manager.get_checklist(test_user.id)

        assert result["items"] == []
        assert result["summary"]["total"] == 0

    @pytest.mark.asyncio
    async def test_aggregates_respond_items_from_contacts_needing_followup(
        self, test_user, test_company
    ):
        """Aggregates respond items from contacts who replied."""
        from melting.core.checklist_manager import checklist_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao

        contact = await companies_dao.create_contact({
            "company_id": test_company.id,
            "first_name": "Sarah",
            "last_name": "Chen",
            "email": "sarah@example.com",
        })

        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=contact.id,
        )
        await contact_tracking_dao.update_response_timestamp(
            user_id=test_user.id,
            contact_id=contact.id,
        )

        result = await checklist_manager.get_checklist(test_user.id)

        respond_items = [i for i in result["items"] if i["type"] == "respond"]
        assert len(respond_items) == 1
        assert respond_items[0]["action"] == "Reply to Sarah Chen"
        assert respond_items[0]["company"] == test_company.name
        assert respond_items[0]["tag"] == "Reply"
        assert respond_items[0]["id"] == f"checklist_respond_{contact.id}"

    @pytest.mark.asyncio
    async def test_aggregates_interview_items_from_upcoming_interviews(
        self, test_user, test_company
    ):
        """Aggregates interview items from jobs with upcoming interviews."""
        from melting.core.checklist_manager import checklist_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.job_tracking_dao import job_tracking_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Software Engineer",
            "application_url": "https://example.com/apply",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="interviewing",
        )
        await job_tracking_dao.update_tracking(
            user_id=test_user.id,
            job_id=job.id,
            interview_date=datetime.now(timezone.utc) + timedelta(days=2),
        )

        result = await checklist_manager.get_checklist(test_user.id)

        interview_items = [i for i in result["items"] if i["type"] == "interview"]
        assert len(interview_items) == 1
        assert interview_items[0]["action"] == "Prepare for interview"
        assert interview_items[0]["company"] == test_company.name
        assert interview_items[0]["tag"] == "Interview"
        assert interview_items[0]["id"] == f"checklist_interview_{job.id}"

    @pytest.mark.asyncio
    async def test_aggregates_review_items_from_draft_applications(
        self, test_user, test_company
    ):
        """Aggregates review items from jobs with draft application state."""
        from melting.core.checklist_manager import checklist_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.job_tracking_dao import job_tracking_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Backend Engineer",
            "application_url": "https://example.com/apply",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="saved",
        )
        await job_tracking_dao.save_application_draft(
            job_id=job.id,
            user_id=test_user.id,
            draft_data={"fill_values": {"name": "Test"}},
            form_url="https://example.com/form",
        )

        result = await checklist_manager.get_checklist(test_user.id)

        review_items = [i for i in result["items"] if i["type"] == "review"]
        assert len(review_items) == 1
        assert review_items[0]["action"] == "Review filled application"
        assert review_items[0]["company"] == test_company.name
        assert review_items[0]["tag"] == "Review"
        assert review_items[0]["id"] == f"checklist_review_{job.id}"

    @pytest.mark.asyncio
    async def test_aggregates_apply_items_from_saved_jobs(
        self, test_user, test_company
    ):
        """Aggregates apply items from saved jobs without application state."""
        from melting.core.checklist_manager import checklist_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.job_tracking_dao import job_tracking_dao

        job = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Frontend Engineer",
            "application_url": "https://example.com/apply",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id,
            job_id=job.id,
            status="saved",
        )

        result = await checklist_manager.get_checklist(test_user.id)

        apply_items = [i for i in result["items"] if i["type"] == "apply"]
        assert len(apply_items) == 1
        assert apply_items[0]["action"] == "Fill & submit application"
        assert apply_items[0]["company"] == test_company.name
        assert apply_items[0]["tag"] == "Apply"
        assert apply_items[0]["id"] == f"checklist_apply_{job.id}"

    @pytest.mark.asyncio
    async def test_aggregates_email_items_from_pending_drafts(
        self, test_user, test_contact, test_sequence
    ):
        """Aggregates email items from pending sequence drafts."""
        from melting.core.checklist_manager import checklist_manager
        from melting.core.dao.contact_tracking_dao import contact_tracking_dao
        from melting.core.dao.outreach_messages_dao import outreach_messages_dao

        await contact_tracking_dao.track_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
        )

        draft = await outreach_messages_dao.create(
            user_id=test_user.id,
            contact_id=test_contact.id,
            body="Test draft",
            subject="Test subject",
            status="draft",
        )

        await contact_tracking_dao.enroll_contact(
            user_id=test_user.id,
            contact_id=test_contact.id,
            sequence_id=test_sequence.id,
            draft_message_id=draft.id,
        )

        result = await checklist_manager.get_checklist(test_user.id)

        email_items = [i for i in result["items"] if i["type"] == "email"]
        assert len(email_items) == 1
        assert "Send email to" in email_items[0]["action"]
        assert email_items[0]["id"] == f"checklist_email_{test_contact.id}"

    @pytest.mark.asyncio
    async def test_summary_contains_counts_by_type(self, test_user, test_company):
        """Summary contains correct total and counts by type."""
        from melting.core.checklist_manager import checklist_manager
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.job_tracking_dao import job_tracking_dao

        job1 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 1",
            "application_url": "https://example.com/apply1",
        })
        job2 = await companies_dao.create_job({
            "company_id": test_company.id,
            "title": "Job 2",
            "application_url": "https://example.com/apply2",
        })

        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job1.id, status="saved"
        )
        await job_tracking_dao.track_job(
            user_id=test_user.id, job_id=job2.id, status="saved"
        )

        result = await checklist_manager.get_checklist(test_user.id)

        assert result["summary"]["total"] == 2
        assert result["summary"]["by_type"]["apply"] == 2
