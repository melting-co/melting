"""
Event handler wiring — called once at app startup.

Separate file keeps events.py free of manager imports and avoids
circular dependency between events and the managers that handle them.
"""

from melting.core.events import (
    ApplicationDraftSaved,
    CompanyUntracked,
    ContactResponded,
    ContactUntracked,
    DraftCreated,
    DraftDeleted,
    InterviewCancelled,
    InterviewCompleted,
    InterviewScheduled,
    JobStatusChanged,
    JobTracked,
    JobUntracked,
    MessageSent,
    event_bus,
)
from melting.core.outreach.sequence_manager import sequence_manager
from melting.core.task_manager import task_manager
from melting.infra.logging import app_logger


async def _on_job_tracked(event: JobTracked):
    await task_manager.create_system_task(
        user_id=event.user_id,
        title=f"Apply to {event.job_title} at {event.company_name}",
        type="application",
        company_id=event.company_id,
        job_id=event.job_id,
    )


async def _on_job_untracked(event: JobUntracked):
    await task_manager.delete_tasks_by_entity(
        user_id=event.user_id, job_id=event.job_id,
    )


async def _on_job_status_changed(event: JobStatusChanged):
    if event.new_status == "applied":
        await task_manager.complete_task_by_entity(
            user_id=event.user_id, type="application", job_id=event.job_id,
        )
    if event.new_status in ("rejected", "withdrawn", "saved", "applied"):
        await task_manager.delete_tasks_by_entity(
            user_id=event.user_id, type="interview", job_id=event.job_id,
        )


async def _on_company_untracked(event: CompanyUntracked):
    await task_manager.delete_tasks_by_entity(
        user_id=event.user_id, company_id=event.company_id,
    )


async def _on_contact_untracked(event: ContactUntracked):
    if event.was_enrolled:
        await sequence_manager.unenroll_contact(event.user_id, event.contact_id)
    await task_manager.delete_tasks_by_entity(
        user_id=event.user_id, contact_id=event.contact_id,
    )


async def _on_interview_scheduled(event: InterviewScheduled):
    await task_manager.create_system_task(
        user_id=event.user_id,
        title=f"Prepare for interview at {event.company_name}",
        type="interview",
        priority=event.priority,
        due_date=event.scheduled_at,
        company_id=event.company_id,
        job_id=event.job_id,
    )


async def _on_interview_completed(event: InterviewCompleted):
    if event.job_id:
        await task_manager.complete_task_by_entity(
            user_id=event.user_id, type="interview", job_id=event.job_id,
        )


async def _on_interview_cancelled(event: InterviewCancelled):
    if event.job_id:
        await task_manager.delete_tasks_by_entity(
            user_id=event.user_id, type="interview", job_id=event.job_id,
        )


async def _on_draft_created(event: DraftCreated):
    await task_manager.create_system_task(
        user_id=event.user_id,
        title=f"Send email to {event.contact_name}",
        type="email",
        company_id=event.company_id,
        contact_id=event.contact_id,
        source_id=event.draft_id,
    )


async def _on_draft_deleted(event: DraftDeleted):
    await task_manager.delete_tasks_by_source(
        user_id=event.user_id, source_id=event.draft_id,
    )


async def _on_message_sent(event: MessageSent):
    await task_manager.complete_task_by_entity(
        user_id=event.user_id, type="email", source_id=event.draft_id,
    )
    await task_manager.complete_task_by_entity(
        user_id=event.user_id, type="respond", contact_id=event.contact_id,
    )


async def _on_contact_responded(event: ContactResponded):
    await task_manager.create_system_task(
        user_id=event.user_id,
        title=f"Reply to {event.contact_name}",
        type="respond",
        priority="high",
        company_id=event.company_id,
        contact_id=event.contact_id,
    )


async def _on_application_draft_saved(event: ApplicationDraftSaved):
    await task_manager.update_task_title_by_entity(
        user_id=event.user_id,
        type="application",
        job_id=event.job_id,
        new_title=f"Review application for {event.job_title}",
    )


def register_event_handlers():
    """Wire all event handlers. Call once at app startup."""
    event_bus.subscribe(JobTracked, _on_job_tracked)
    event_bus.subscribe(JobUntracked, _on_job_untracked)
    event_bus.subscribe(JobStatusChanged, _on_job_status_changed)
    event_bus.subscribe(CompanyUntracked, _on_company_untracked)
    event_bus.subscribe(ContactUntracked, _on_contact_untracked)
    event_bus.subscribe(InterviewScheduled, _on_interview_scheduled)
    event_bus.subscribe(InterviewCompleted, _on_interview_completed)
    event_bus.subscribe(InterviewCancelled, _on_interview_cancelled)
    event_bus.subscribe(DraftCreated, _on_draft_created)
    event_bus.subscribe(DraftDeleted, _on_draft_deleted)
    event_bus.subscribe(MessageSent, _on_message_sent)
    event_bus.subscribe(ContactResponded, _on_contact_responded)
    event_bus.subscribe(ApplicationDraftSaved, _on_application_draft_saved)

    app_logger.info(f"Event bus: {event_bus.handler_count} handlers registered")
