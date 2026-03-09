"""
OutreachManager

Owns the entire outreach lifecycle: sequence CRUD, enrollment state machine,
template preferences, sending, drafts, inbox scanning, conversations.

Absorbs logic from:
- sequence_manager.py (sequence CRUD, template preferences)
- email_operations.py (gmail plumbing, inbox scanning)
- contact_relationship_manager.py (enrollment, messaging, inbox monitoring)
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from melting.connectors.gcs_client import gcs_client
from melting.connectors.gmail_client import gmail_client
from melting.core.company_manager import company_manager
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.outreach_messages_dao import outreach_messages_dao
from melting.core.dao.outreach_templates_dao import outreach_templates_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.contacts import ContactTrackingResponse
from melting.core.models.outreach import (
    ContactThread,
    DraftResult,
    InboxProcessingResult,
    OutreachMessageResponse,
    OutreachTemplateResponse,
    PendingDraft,
    SendResult,
)
from melting.core.models.sequences import SequenceResponse
from melting.core.task_manager import task_manager
from melting.core.template_manager import template_manager
from melting.infra.logging import app_logger

DEFAULT_STEP_DELAY_DAYS = 3

DEFAULT_SEQUENCE_TEMPLATES = [
    {
        "step": 1,
        "name": "Initial Outreach",
        "category": "initial",
        "subject": "Interested in {{company.name}}",
        "body": """Hi {{contact.first_name}},

I came across {{company.name}} and was really impressed by what you're building. I'm exploring opportunities in the space and would love to connect.

Would you have 15 minutes for a quick chat?

Best,
{{user.first_name}}""",
        "attach_resume": True,
    },
    {
        "step": 2,
        "name": "Follow-up 1",
        "category": "follow_up",
        "subject": None,
        "body": """Hi {{contact.first_name}},

Just following up on my previous email. I'd love to learn more about what you're working on at {{company.name}}.

Let me know if you have a few minutes to connect.

Best,
{{user.first_name}}""",
        "attach_resume": False,
    },
    {
        "step": 3,
        "name": "Follow-up 2",
        "category": "follow_up",
        "subject": None,
        "body": """Hi {{contact.first_name}},

Wanted to bump this one more time regarding {{company.name}}. Would love to connect when you have a moment.

Best,
{{user.first_name}}""",
        "attach_resume": False,
    },
]


class OutreachManager:
    """
    Outreach lifecycle: sequences, enrollment, sending, drafts, inbox, conversations.
    """

    async def create_sequence(
        self,
        user_id: str,
        company_id: str,
        name: str,
        steps: List[Dict[str, Any]],
        status: str = "draft",
    ) -> SequenceResponse:
        """Create an outreach sequence, auto-linking templates to each step."""
        if not name or not name.strip():
            raise ValidationException("Sequence name is required")

        if not steps:
            raise ValidationException("Sequence must have at least one step")

        for i, step in enumerate(steps):
            tmpl = await self.get_step_template(user_id, i + 1)
            step["template_id"] = tmpl.id

        sequence = await contact_tracking_dao.create_sequence(
            user_id=user_id,
            company_id=company_id,
            name=name.strip(),
            steps=steps,
            status=status,
        )

        app_logger.info(f"Sequence created: {sequence.id} for company {company_id}")
        return SequenceResponse.from_sequence(sequence)

    async def get_sequence(
        self,
        user_id: str,
        company_id: str,
    ) -> Optional[SequenceResponse]:
        """Get sequence for a user+company."""
        sequence = await contact_tracking_dao.get_sequence(user_id, company_id)
        if not sequence:
            return None
        return SequenceResponse.from_sequence(sequence)

    async def get_sequence_by_id(
        self,
        sequence_id: str,
        user_id: str,
    ) -> Optional[SequenceResponse]:
        """Get sequence by its ID, validating user ownership."""
        sequence = await contact_tracking_dao.get_sequence_by_id(sequence_id, user_id)
        if not sequence:
            return None
        return SequenceResponse.from_sequence(sequence)

    async def update_sequence(
        self,
        sequence_id: str,
        user_id: str,
        name: Optional[str] = None,
        steps: Optional[List[Dict[str, Any]]] = None,
        status: Optional[str] = None,
    ) -> SequenceResponse:
        """Update sequence fields, validating user ownership."""
        sequence = await contact_tracking_dao.update_sequence(
            sequence_id=sequence_id,
            user_id=user_id,
            name=name,
            steps=steps,
            status=status,
        )

        if not sequence:
            raise ResourceNotFoundException("Sequence not found")

        app_logger.info(f"Sequence updated: {sequence_id}")
        return SequenceResponse.from_sequence(sequence)

    async def delete_sequence(
        self,
        sequence_id: str,
        user_id: str,
    ) -> bool:
        """Delete a sequence, validating user ownership."""
        result = await contact_tracking_dao.delete_sequence(sequence_id, user_id)
        if result:
            app_logger.info(f"Sequence deleted: {sequence_id}")
        return result

    async def get_enrolled_contacts(
        self,
        sequence_id: str,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """Get all contacts enrolled in a sequence, validating user ownership."""
        return await contact_tracking_dao.get_enrolled_contacts(sequence_id, user_id)

    async def get_sequence_template_preferences(self, user_id: str) -> Dict[str, str]:
        """Get user's sequence template preferences from profile."""
        profile = await users_dao.get_profile(user_id)
        if not profile:
            return {}
        if "sequence_templates" not in profile:
            return {}
        return profile["sequence_templates"]

    async def set_sequence_template_preference(
        self, user_id: str, step_number: int, template_id: str
    ) -> None:
        """Set user's preferred template for a sequence step."""
        profile = await users_dao.get_profile(user_id)
        if not profile:
            profile = {}
        if "sequence_templates" not in profile:
            profile["sequence_templates"] = {}
        profile["sequence_templates"][str(step_number)] = template_id
        await users_dao.update_profile(user_id, profile)

    async def get_step_template(self, user_id: str, step_number: int) -> OutreachTemplateResponse:
        """Get template for a sequence step - user's preference or create from default."""
        prefs = await self.get_sequence_template_preferences(user_id)
        template_id = prefs.get(str(step_number))

        if template_id:
            try:
                return await template_manager.get_template(user_id, template_id)
            except ResourceNotFoundException:
                app_logger.info(f"Saved template {template_id} was deleted, creating new template for step {step_number}")

        default_idx = min(step_number - 1, len(DEFAULT_SEQUENCE_TEMPLATES) - 1)
        default = DEFAULT_SEQUENCE_TEMPLATES[default_idx]
        template_name = f"Sequence Step {step_number} - {default['name']}"

        existing = await outreach_templates_dao.get_by_name(user_id, template_name)
        if existing:
            tmpl = OutreachTemplateResponse.from_template(existing)
        else:
            tmpl = await template_manager.create_template(
                user_id=user_id,
                name=template_name,
                subject=default["subject"],
                body=default["body"],
                channel="email",
                category=default["category"],
                attach_resume=default["attach_resume"],
            )

        await self.set_sequence_template_preference(user_id, step_number, tmpl.id)
        return tmpl

    async def reset_step_template(
        self, user_id: str, sequence_id: str, step_number: int
    ) -> SequenceResponse:
        """Reset a sequence step's template to user preference or default."""
        tmpl = await self.get_step_template(user_id, step_number)

        sequence = await contact_tracking_dao.get_sequence_by_id(sequence_id, user_id)
        if not sequence:
            raise ResourceNotFoundException("Sequence not found")

        steps = sequence.steps
        if step_number < 1 or step_number > len(steps):
            raise ValidationException(f"Invalid step number: {step_number}")

        steps[step_number - 1]["template_id"] = tmpl.id

        updated = await contact_tracking_dao.update_sequence(
            sequence_id=sequence_id,
            user_id=user_id,
            steps=steps,
        )

        if not updated:
            raise ResourceNotFoundException("Sequence not found")

        return SequenceResponse.from_sequence(updated)

    async def enroll_contact(
        self,
        user_id: str,
        contact_id: str,
        sequence_id: str,
    ) -> ContactTrackingResponse:
        """Enroll contact in a sequence. Auto-generates draft from step 1 template."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        contact = await companies_dao.get_contact(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if not contact.email:
            contact = await company_manager.enrich_contact(contact_id, user_id)
            if not contact.email:
                raise ValidationException(
                    "Could not find email for this contact. "
                    "Try connecting with them on LinkedIn first."
                )

        seq = await self.get_sequence_by_id(sequence_id, user_id)
        if not seq:
            raise ResourceNotFoundException("Sequence not found")
        if not seq.steps:
            raise ValidationException("Sequence has no steps")

        template_id = seq.steps[0].get("template_id")
        if not template_id:
            raise ValidationException("Step 1 has no template")

        rendered = await template_manager.render_template(
            user_id=user_id,
            template_id=template_id,
            contact_id=contact_id,
        )

        draft = await self._create_draft_record(
            user_id=user_id,
            contact_id=contact_id,
            subject=rendered["subject"],
            body=rendered["body"],
            template_id=template_id,
        )

        updated = await contact_tracking_dao.enroll_contact(
            user_id=user_id,
            contact_id=contact_id,
            sequence_id=sequence_id,
            draft_message_id=draft.id,
        )

        app_logger.info(f"Contact enrolled: {contact_id} in sequence {sequence_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def unenroll_contact(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        """Unenroll contact from sequence."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.is_enrolled:
            raise ValidationException("Contact is not enrolled in a sequence")

        if tracking.draft_message_id:
            await outreach_messages_dao.delete(tracking.draft_message_id, user_id)

        updated = await contact_tracking_dao.unenroll_contact(user_id, contact_id)

        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="unenrolled",
            title="Removed from sequence",
        )

        app_logger.info(f"Contact unenrolled: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def pause_enrollment(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        """Pause contact's sequence enrollment."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.is_enrolled:
            raise ValidationException("Contact is not enrolled in a sequence")

        if tracking.enrollment_status == "paused":
            raise ValidationException("Contact is already paused")

        updated = await contact_tracking_dao.pause_enrollment(user_id, contact_id)

        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="sequence_paused",
            title="Sequence paused",
        )

        app_logger.info(f"Contact enrollment paused: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def resume_enrollment(
        self,
        user_id: str,
        contact_id: str,
    ) -> ContactTrackingResponse:
        """Resume contact's paused sequence enrollment."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or tracking.enrollment_status != "paused":
            raise ValidationException("Contact is not paused")

        updated = await contact_tracking_dao.resume_enrollment(user_id, contact_id)

        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="sequence_resumed",
            title="Sequence resumed",
        )

        app_logger.info(f"Contact enrollment resumed: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def advance_step(
        self,
        user_id: str,
        contact_id: str,
        next_step: int,
    ) -> ContactTrackingResponse:
        """Advance contact to next sequence step. Auto-generates draft from step template."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        seq = await self.get_sequence_by_id(tracking.sequence_id, user_id)
        if not seq:
            raise ValidationException("Contact not enrolled in a sequence")

        total_steps = len(seq.steps)

        if next_step > total_steps:
            updated = await contact_tracking_dao.mark_exhausted(user_id, contact_id)
            app_logger.info(f"Sequence exhausted for contact: {contact_id}")
            return ContactTrackingResponse.from_tracking(updated)

        step_config = seq.steps[next_step - 1]
        template_id = step_config.get("template_id")
        if not template_id:
            raise ValidationException(f"Step {next_step} has no template")

        rendered = await template_manager.render_template(
            user_id=user_id,
            template_id=template_id,
            contact_id=contact_id,
        )

        last_thread_id = tracking.gmail_thread_ids[-1] if tracking.gmail_thread_ids else None

        draft = await self._create_draft_record(
            user_id=user_id,
            contact_id=contact_id,
            subject=rendered["subject"],
            body=rendered["body"],
            template_id=template_id,
            gmail_thread_id=last_thread_id,
        )

        updated = await contact_tracking_dao.advance_step(
            user_id=user_id,
            contact_id=contact_id,
            new_step=next_step,
            draft_message_id=draft.id,
        )

        app_logger.info(f"Advanced to step {next_step} for contact: {contact_id}")
        return ContactTrackingResponse.from_tracking(updated)

    async def send_message(
        self,
        user_id: str,
        contact_id: str,
        subject: Optional[str] = None,
        body: Optional[str] = None,
        *,
        template_id: Optional[str] = None,
        attach_resume: bool = False,
        gmail_thread_id: Optional[str] = None,
        links: Optional[List[Dict]] = None,
    ) -> SendResult:
        """
        Send an email to a contact.

        Inspects contact state and routes:
        1. Enrolled with draft_pending -> sends sequence draft
        2. Has one-off draft -> sends that draft
        3. No draft -> creates one from subject+body (required), sends it
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        # Path 1: enrolled with pending sequence draft
        if tracking.enrollment_status == "draft_pending" and tracking.draft_message_id:
            return await self._send_sequence_draft(
                user_id=user_id,
                contact_id=contact_id,
                tracking=tracking,
                subject=subject,
                body=body,
                attach_resume=attach_resume,
            )

        # Detect sequence context for Paths 2/3
        # Contact may be enrolled but not in draft_pending (e.g. awaiting_reply)
        is_enrolled = tracking.sequence_id and tracking.enrollment_status not in (None, "unenrolled")
        seq_kwargs: Dict[str, Any] = {}
        if is_enrolled:
            seq = await self.get_sequence_by_id(tracking.sequence_id, user_id)
            current_step = tracking.current_step
            next_step_at = None
            if seq and current_step < len(seq.steps):
                next_step_config = seq.steps[current_step]
                delay_days = next_step_config["delay_days"]
                next_step_at = datetime.now(timezone.utc) + timedelta(days=delay_days)
            seq_kwargs = {
                "sequence_id": tracking.sequence_id,
                "sequence_step": current_step,
                "next_step_at": next_step_at,
            }
            # Use existing thread if caller didn't provide one
            if not gmail_thread_id and tracking.gmail_thread_ids:
                gmail_thread_id = tracking.gmail_thread_ids[-1]

        message_type = "sequence" if is_enrolled else "one_off"

        # Path 2: has one-off draft
        drafts = await outreach_messages_dao.get_user_messages(
            user_id=user_id,
            contact_id=contact_id,
            status="draft",
            limit=1,
        )

        if drafts:
            draft = drafts[0]
            final_subject = subject if subject is not None else draft.subject
            final_body = body if body is not None else draft.body

            if final_subject != draft.subject or final_body != draft.body:
                await self._update_draft_record(
                    user_id=user_id,
                    message_id=draft.id,
                    subject=final_subject,
                    body=final_body,
                )

            result = await self._send_and_record(
                user_id=user_id,
                contact_id=contact_id,
                draft_id=draft.id,
                attach_resume=attach_resume,
                gmail_thread_id=gmail_thread_id,
                links=links,
                **seq_kwargs,
            )

            return SendResult(
                message_id=result.id,
                gmail_message_id=result.gmail_message_id,
                sent_at=result.sent_at,
                message_type=message_type,
            )

        # Path 3: no draft - create and send
        if not subject or not body:
            raise ValidationException("subject and body required when no pending draft exists")

        draft_msg = await self._create_draft_record(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            template_id=template_id,
        )

        result = await self._send_and_record(
            user_id=user_id,
            contact_id=contact_id,
            draft_id=draft_msg.id,
            attach_resume=attach_resume,
            gmail_thread_id=gmail_thread_id,
            links=links,
            **seq_kwargs,
        )

        return SendResult(
            message_id=result.id,
            gmail_message_id=result.gmail_message_id,
            sent_at=result.sent_at,
            message_type=message_type,
        )

    async def save_draft(
        self,
        user_id: str,
        contact_id: str,
        subject: str,
        body: str,
        *,
        template_id: Optional[str] = None,
        gmail_thread_id: Optional[str] = None,
    ) -> DraftResult:
        """
        Save a draft for a contact.

        Routes:
        - Enrolled with draft_pending -> updates the sequence draft
        - Not enrolled -> creates/updates one-off draft
        """
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking:
            raise ResourceNotFoundException("Contact not tracked")

        if tracking.enrollment_status == "draft_pending" and tracking.draft_message_id:
            draft = await self._update_draft_record(
                user_id=user_id,
                message_id=tracking.draft_message_id,
                subject=subject,
                body=body,
            )

            await contact_tracking_dao.create_activity(
                user_id=user_id,
                contact_id=contact_id,
                activity_type="draft_updated",
                title="Sequence draft updated",
                message_id=draft.id,
            )

            app_logger.info(f"Sequence draft updated for contact: {contact_id}")
            draft_type = "sequence"
        else:
            # Check for existing one-off draft to update
            existing_drafts = await outreach_messages_dao.get_user_messages(
                user_id=user_id,
                contact_id=contact_id,
                status="draft",
                limit=1,
            )

            if existing_drafts:
                draft = await self._update_draft_record(
                    user_id=user_id,
                    message_id=existing_drafts[0].id,
                    subject=subject,
                    body=body,
                )

                await contact_tracking_dao.create_activity(
                    user_id=user_id,
                    contact_id=contact_id,
                    activity_type="draft_updated",
                    title="One-off email draft updated",
                    message_id=draft.id,
                )

                app_logger.info(f"One-off draft updated for contact: {contact_id}")
            else:
                draft = await self._create_draft_record(
                    user_id=user_id,
                    contact_id=contact_id,
                    subject=subject,
                    body=body,
                    template_id=template_id,
                    gmail_thread_id=gmail_thread_id,
                )

                await contact_tracking_dao.create_activity(
                    user_id=user_id,
                    contact_id=contact_id,
                    activity_type="draft_created",
                    title="One-off email draft created",
                    message_id=draft.id,
                )

                app_logger.info(f"One-off draft created for contact: {contact_id}")
            draft_type = "one_off"

        contact = await companies_dao.get_contact(contact_id)
        contact_name = f"{contact.first_name} {contact.last_name}".strip() if contact else "Unknown"

        # Task hook: create email task
        try:
            await task_manager.create_system_task(
                user_id=user_id,
                title=f"Send email to {contact_name}",
                type="email",
                company_id=contact.company_id if contact else None,
                contact_id=contact_id,
                source_id=draft.id,
            )
        except Exception as e:
            app_logger.error(f"Task hook failed (save_draft): {e}")

        return DraftResult(
            draft_id=draft.id,
            draft_type=draft_type,
            contact_id=contact_id,
            contact_name=contact_name,
            subject=draft.subject,
        )

    async def get_outreach_inbox(self, user_id: str) -> Dict[str, Any]:
        """Get outreach inbox - pending drafts and contacts who replied."""
        sequence_drafts = await contact_tracking_dao.get_pending_drafts(user_id)
        for draft in sequence_drafts:
            draft["draft_type"] = "sequence"

        one_off_rows = await outreach_messages_dao.get_one_off_drafts_with_contacts(user_id)

        one_off_drafts = []
        for row in one_off_rows:
            one_off_drafts.append({
                "id": str(row["id"]),
                "contact_id": str(row["contact_id"]),
                "contact": {
                    "first_name": row["first_name"] or "",
                    "last_name": row["last_name"] or "",
                    "email": row["email"] or "",
                    "title": row["title"],
                    "company_name": row["company_name"] or "",
                },
                "sequence": None,
                "subject": row["subject"] or "",
                "body": row["body"] or "",
                "created_at": row["created_at"],
                "draft_type": "one_off",
            })

        contacts_needing_followup = await contact_tracking_dao.get_contacts_needing_followup(user_id)

        new_replies = []
        for contact in contacts_needing_followup:
            new_replies.append({
                "contact_id": contact["contact_id"],
                "contact_name": f"{contact['first_name']} {contact['last_name']}".strip(),
                "company_name": contact.get("company_name") or "",
                "email": contact["email"],
                "last_response_at": contact["last_response_at"],
            })

        all_drafts = sequence_drafts + one_off_drafts

        return {
            "pending_drafts": all_drafts,
            "new_replies": new_replies,
            "draft_count": len(all_drafts),
            "reply_count": len(new_replies),
        }

    async def get_conversation(
        self,
        user_id: str,
        contact_id: str,
    ) -> Dict[str, Any]:
        """Get conversation history grouped by Gmail thread.

        Returns dict with threads (each containing messages) and total_messages.
        """
        messages = await outreach_messages_dao.get_conversation_with_contact(user_id, contact_id)

        # Group by gmail_thread_id
        threads_map: Dict[str, Dict[str, Any]] = {}

        for msg in messages:
            thread_id = msg.gmail_thread_id or f"no_thread_{msg.id}"

            if thread_id not in threads_map:
                threads_map[thread_id] = {
                    "gmail_thread_id": msg.gmail_thread_id,
                    "subject": msg.subject or "(No subject)",
                    "last_activity": msg.sent_at or msg.created_at,
                    "messages": [],
                }

            threads_map[thread_id]["messages"].append({
                "id": str(msg.id),
                "direction": msg.direction,
                "subject": msg.subject,
                "body": msg.body,
                "status": msg.status,
                "sequence_id": str(msg.sequence_id) if msg.sequence_id else None,
                "sequence_step": msg.sequence_step,
                "sent_at": msg.sent_at.isoformat() if msg.sent_at else None,
                "created_at": msg.created_at.isoformat() if msg.created_at else None,
            })

            # Update last_activity if this message is newer
            msg_time = msg.sent_at or msg.created_at
            if msg_time and msg_time > threads_map[thread_id]["last_activity"]:
                threads_map[thread_id]["last_activity"] = msg_time

        # Convert to list and sort by last_activity (newest first)
        threads = list(threads_map.values())
        threads.sort(key=lambda t: t["last_activity"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

        # Format last_activity as ISO string
        for thread in threads:
            if thread["last_activity"]:
                thread["last_activity"] = thread["last_activity"].isoformat()

        total_messages = sum(len(t["messages"]) for t in threads)

        return {
            "threads": threads,
            "total_messages": total_messages,
        }

    async def get_pending_drafts(
        self,
        user_id: str,
        company_id: Optional[str] = None,
    ) -> List[PendingDraft]:
        """Get contacts with pending drafts for approval."""
        rows = await contact_tracking_dao.get_pending_drafts(user_id, company_id)
        return [PendingDraft.from_row(row) for row in rows]

    async def get_contact_draft(self, user_id: str, contact_id: str) -> Optional[PendingDraft]:
        """Get pending draft for a specific contact, if any."""
        tracking = await contact_tracking_dao.get_tracked_contact(user_id, contact_id)
        if not tracking or not tracking.draft_message_id:
            return None
        rows = await contact_tracking_dao.get_pending_drafts(user_id, contact_id=contact_id)
        if not rows:
            return None
        return PendingDraft.from_row(rows[0])

    async def get_contact_threads(
        self,
        user_id: str,
        contact_id: str,
    ) -> List[ContactThread]:
        """Get Gmail threads for a contact (for thread picker UI)."""
        rows = await outreach_messages_dao.get_contact_threads(user_id, contact_id)
        return [ContactThread(**row) for row in rows]

    async def process_inbox_responses(self, user_id: str) -> InboxProcessingResult:
        """Scan user's inbox for responses and process them."""
        enrolled_contacts = await contact_tracking_dao.get_tracked_contacts(
            user_id=user_id,
            is_enrolled=True,
            limit=500,
        )

        if not enrolled_contacts:
            app_logger.info(f"User {user_id}: no enrolled contacts to monitor")
            return InboxProcessingResult()

        contact_ids = [c["contact_id"] for c in enrolled_contacts]

        sent_messages = await outreach_messages_dao.get_sent_messages_with_thread_ids(
            user_id=user_id,
            contact_ids=contact_ids,
        )

        if not sent_messages:
            app_logger.info(f"User {user_id}: no sent messages with thread IDs")
            return InboxProcessingResult()

        thread_lookup: Dict[str, Dict[str, Any]] = {}
        for msg in sent_messages:
            thread_id = msg["gmail_thread_id"]
            if thread_id and thread_id not in thread_lookup:
                thread_lookup[thread_id] = {
                    "contact_id": msg["contact_id"],
                    "company_id": msg["company_id"],
                    "first_name": msg["first_name"],
                    "last_name": msg["last_name"],
                    "company_name": msg["company_name"],
                }

        responses = await self._scan_gmail_inbox(
            user_id=user_id,
            thread_lookup=thread_lookup,
        )

        contacts_processed = []
        for response in responses:
            await self._handle_contact_response(user_id, response, thread_lookup)
            contacts_processed.append(response["contact_id"])

        app_logger.info(
            f"User {user_id}: inbox scan complete, "
            f"{len(responses)} responses detected"
        )

        return InboxProcessingResult(
            responses_detected=len(responses),
            contacts_processed=contacts_processed,
        )

    async def get_message(self, user_id: str, message_id: str) -> OutreachMessageResponse:
        """Get a single message by ID."""
        message = await outreach_messages_dao.get_by_id_and_user(message_id, user_id)
        if not message:
            raise ResourceNotFoundException("Message not found")
        return OutreachMessageResponse.from_message(message)

    async def get_all_drafts(self, user_id: str) -> List[OutreachMessageResponse]:
        """Get all draft messages for a user."""
        drafts = await outreach_messages_dao.get_drafts_for_user(user_id)
        return [OutreachMessageResponse.from_message(d) for d in drafts]

    async def update_draft(
        self,
        user_id: str,
        message_id: str,
        subject: Optional[str] = None,
        body: Optional[str] = None,
    ) -> OutreachMessageResponse:
        """Update an existing draft."""
        message = await outreach_messages_dao.update_content(
            message_id=message_id,
            user_id=user_id,
            subject=subject,
            body=body,
        )
        if not message:
            raise ResourceNotFoundException("Draft not found")
        return OutreachMessageResponse.from_message(message)

    async def delete_draft(self, user_id: str, message_id: str) -> bool:
        """Delete a draft message.

        If this is a sequence draft (linked via contact_tracking.draft_message_id),
        also clears the enrollment state so the contact is no longer in draft_pending.
        """
        # Get the draft first to find the contact_id
        draft = await outreach_messages_dao.get_by_id_and_user(message_id, user_id)
        if not draft or draft.status != "draft":
            return False

        # Delete the draft
        deleted = await outreach_messages_dao.delete(message_id, user_id)
        if not deleted:
            return False

        # Clear the enrollment state if this was the sequence draft
        # (Only clears if message_id matches contact_tracking.draft_message_id)
        await contact_tracking_dao.clear_draft_pending_state(user_id, draft.contact_id, message_id)

        # Delete any associated task (one-off drafts have tasks created via save_draft)
        try:
            await task_manager.delete_tasks_by_source(user_id=user_id, source_id=message_id)
        except Exception as e:
            app_logger.error(f"Task hook failed (delete_draft): {e}")

        return True

    async def get_conversation_messages(
        self,
        user_id: str,
        contact_id: str,
    ) -> List[OutreachMessageResponse]:
        """Get all messages with a contact, sorted by date."""
        messages = await outreach_messages_dao.get_conversation_with_contact(user_id, contact_id)
        return [OutreachMessageResponse.from_message(m) for m in messages]

    async def mark_delivered(self, message_id: str) -> OutreachMessageResponse:
        """Mark message as delivered."""
        message = await outreach_messages_dao.mark_delivered(message_id)
        if not message:
            raise ResourceNotFoundException("Message not found or invalid status transition")
        return OutreachMessageResponse.from_message(message)

    async def mark_opened(self, message_id: str) -> OutreachMessageResponse:
        """Mark message as opened."""
        message = await outreach_messages_dao.mark_opened(message_id)
        if not message:
            raise ResourceNotFoundException("Message not found or invalid status transition")
        return OutreachMessageResponse.from_message(message)

    async def mark_replied(self, message_id: str) -> OutreachMessageResponse:
        """Mark message as replied."""
        message = await outreach_messages_dao.mark_replied(message_id)
        if not message:
            raise ResourceNotFoundException("Message not found")
        return OutreachMessageResponse.from_message(message)

    async def mark_bounced(
        self,
        message_id: str,
        bounce_type: str,
        error_message: Optional[str] = None,
    ) -> OutreachMessageResponse:
        """Mark message as bounced."""
        message = await outreach_messages_dao.mark_bounced(
            message_id=message_id,
            bounce_type=bounce_type,
            error_message=error_message,
        )
        if not message:
            raise ResourceNotFoundException("Message not found")
        return OutreachMessageResponse.from_message(message)

    async def get_contacts_ready_for_next_step(self) -> List[Dict[str, Any]]:
        """Get contacts due for step advancement (next_step_at <= NOW)."""
        return await contact_tracking_dao.get_contacts_ready_for_next_step()

    async def get_users_with_gmail_connected(self) -> List[Dict[str, Any]]:
        """Get all users with Gmail connected (for scheduled inbox scanning)."""
        return await users_dao.get_users_with_gmail_connected()

    async def _send_and_record(
        self,
        user_id: str,
        contact_id: str,
        draft_id: str,
        *,
        attach_resume: bool = False,
        gmail_thread_id: Optional[str] = None,
        links: Optional[List[Dict]] = None,
        sequence_id: Optional[str] = None,
        sequence_step: Optional[int] = None,
        next_step_at: Optional[datetime] = None,
    ) -> OutreachMessageResponse:
        """Send via Gmail, update tracking, log activity. Single path for ALL sends."""
        result = await self._send_via_gmail(
            user_id=user_id,
            draft_id=draft_id,
            attach_resume=attach_resume,
            gmail_thread_id=gmail_thread_id,
            links=links,
        )

        if sequence_id:
            await contact_tracking_dao.mark_sent(
                user_id=user_id,
                contact_id=contact_id,
                next_step_at=next_step_at or datetime.now(timezone.utc) + timedelta(days=DEFAULT_STEP_DELAY_DAYS),
                gmail_thread_id=result.gmail_thread_id,
            )
        else:
            await contact_tracking_dao.increment_times_contacted(
                user_id=user_id,
                contact_id=contact_id,
                gmail_thread_id=result.gmail_thread_id,
            )

        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="email_sent",
            title=f"Step {sequence_step} email sent" if sequence_step else "Email sent",
            message_id=draft_id,
        )

        # Task hooks: complete email task by source_id, and respond task by contact_id
        try:
            await task_manager.complete_task_by_entity(
                user_id=user_id, type="email", source_id=draft_id,
            )
            await task_manager.complete_task_by_entity(
                user_id=user_id, type="respond", contact_id=contact_id,
            )
        except Exception as e:
            app_logger.error(f"Task hook failed (send_message): {e}")

        return result

    async def _send_sequence_draft(
        self,
        user_id: str,
        contact_id: str,
        tracking: ContactTrackingResponse,
        subject: Optional[str],
        body: Optional[str],
        attach_resume: bool,
    ) -> SendResult:
        """Send a pending sequence draft."""
        seq = await self.get_sequence_by_id(tracking.sequence_id, user_id)
        current_step = tracking.current_step

        next_step_at = None
        if seq and current_step < len(seq.steps):
            next_step_config = seq.steps[current_step]
            delay_days = next_step_config["delay_days"]
            next_step_at = datetime.now(timezone.utc) + timedelta(days=delay_days)

        existing_thread_id = tracking.gmail_thread_ids[-1] if tracking.gmail_thread_ids else None

        if subject is not None or body is not None:
            # User-provided overrides are already final content (not templates),
            # so update the draft directly without re-rendering
            draft = await outreach_messages_dao.get_by_id(tracking.draft_message_id)
            await self._update_draft_record(
                user_id=user_id,
                message_id=tracking.draft_message_id,
                subject=subject if subject is not None else draft.subject,
                body=body if body is not None else draft.body,
            )

        result = await self._send_and_record(
            user_id=user_id,
            contact_id=contact_id,
            draft_id=tracking.draft_message_id,
            attach_resume=attach_resume,
            gmail_thread_id=existing_thread_id,
            sequence_id=tracking.sequence_id,
            sequence_step=current_step,
            next_step_at=next_step_at,
        )

        app_logger.info(f"Draft approved and sent: {contact_id} step {current_step}")

        return SendResult(
            message_id=result.id,
            gmail_message_id=result.gmail_message_id,
            sent_at=result.sent_at,
            message_type="sequence",
        )

    async def _send_via_gmail(
        self,
        user_id: str,
        draft_id: str,
        *,
        subject: Optional[str] = None,
        body: Optional[str] = None,
        attach_resume: bool = False,
        gmail_thread_id: Optional[str] = None,
        links: Optional[List[Dict]] = None,
    ) -> OutreachMessageResponse:
        """Send a draft via Gmail and mark as sent in DB."""
        from melting.core.user_manager import user_manager

        access_token, from_email = await user_manager.get_valid_gmail_credentials(user_id)

        draft = await outreach_messages_dao.get_by_id_and_user(draft_id, user_id)
        if not draft or draft.status != "draft":
            raise ResourceNotFoundException("Draft not found")

        contact_id = draft.contact_id
        final_subject = subject if subject is not None else (draft.subject or "")
        final_body = body if body is not None else draft.body
        gmail_thread_id = gmail_thread_id or draft.gmail_thread_id

        if final_subject != draft.subject or final_body != draft.body:
            await outreach_messages_dao.update_content(
                message_id=draft_id,
                user_id=user_id,
                subject=final_subject,
                body=final_body,
            )

        contact = await companies_dao.get_contact(contact_id)
        if not contact or not contact.email:
            raise ValidationException("Contact does not have an email address")

        send_body = final_body
        gmail_attachments = None

        if links:
            send_body = final_body + _format_links_for_body(links)

        if attach_resume:
            resume_attachment = await _fetch_resume_for_attachment(user_id)
            gmail_attachments = [resume_attachment]

        gmail_result = await gmail_client.send_email(
            access_token=access_token,
            to_email=contact.email,
            subject=final_subject,
            body=send_body,
            from_email=from_email,
            thread_id=gmail_thread_id,
            attachments=gmail_attachments,
        )

        updated = await outreach_messages_dao.mark_sent(
            message_id=draft.id,
            user_id=user_id,
            gmail_message_id=gmail_result["gmail_message_id"],
            gmail_thread_id=gmail_result.get("gmail_thread_id"),
        )

        app_logger.info(f"Email sent: {draft.id} to {contact.email}")
        return OutreachMessageResponse.from_message(updated)

    async def _scan_gmail_inbox(
        self,
        user_id: str,
        thread_lookup: Dict[str, Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Scan Gmail inbox for responses in tracked threads."""
        from melting.core.user_manager import user_manager

        if not thread_lookup:
            return []

        access_token, user_email = await user_manager.get_valid_gmail_credentials(user_id)

        inbox_messages = await gmail_client.list_messages(
            access_token=access_token,
            query="in:inbox newer_than:4h",
            max_results=200,
        )

        our_thread_ids = set(thread_lookup.keys())
        matching_messages = [
            msg for msg in inbox_messages
            if msg.get("threadId") in our_thread_ids
        ]

        responses = []
        seen_contacts = set()

        for msg_meta in matching_messages:
            thread_id = msg_meta["threadId"]
            thread_info = thread_lookup[thread_id]
            contact_id = thread_info["contact_id"]

            if contact_id in seen_contacts:
                continue

            full_msg = await gmail_client.get_message(access_token, msg_meta["id"])
            headers = gmail_client.parse_message_headers(full_msg)
            msg_body = gmail_client.parse_message_body(full_msg)

            from_addr = headers["from"]

            if user_email.lower() in from_addr.lower():
                continue

            responses.append({
                "gmail_message_id": msg_meta["id"],
                "gmail_thread_id": thread_id,
                "contact_id": contact_id,
                "company_id": thread_info["company_id"],
                "from_email": from_addr,
                "subject": headers["subject"],
                "body": msg_body[:5000] if msg_body else "",
            })

            seen_contacts.add(contact_id)

        app_logger.info(f"Inbox scan for user {user_id}: {len(responses)} responses detected")
        return responses

    async def _handle_contact_response(
        self,
        user_id: str,
        response: Dict[str, Any],
        thread_lookup: Dict[str, Dict[str, Any]],
    ) -> None:
        """Handle a single contact response: record message, mark responded, log activity."""
        contact_id = response["contact_id"]
        contact_info = thread_lookup[response["gmail_thread_id"]]

        message = await self._record_inbound(
            user_id=user_id,
            contact_id=contact_id,
            gmail_message_id=response["gmail_message_id"],
            gmail_thread_id=response["gmail_thread_id"],
            from_email=response["from_email"],
            subject=response["subject"],
            body=response["body"],
        )

        if message is None:
            return

        from melting.core.contact_relationship_manager import (
            contact_relationship_manager,
        )
        await contact_relationship_manager.mark_responded(
            user_id=user_id,
            contact_id=contact_id,
            temperature="warm",
        )

        contact_name = f"{contact_info['first_name']} {contact_info['last_name']}".strip()
        await contact_tracking_dao.create_activity(
            user_id=user_id,
            contact_id=contact_id,
            activity_type="email_replied",
            title=f"Response received from {contact_name}",
            message_id=message.id,
            metadata={"from_email": response["from_email"]},
        )

        app_logger.info(f"Contact {contact_id} responded, temperature set to warm")

    async def _create_draft_record(
        self,
        user_id: str,
        contact_id: str,
        subject: str,
        body: str,
        template_id: Optional[str] = None,
        gmail_thread_id: Optional[str] = None,
        sequence_id: Optional[str] = None,
        sequence_step: Optional[int] = None,
    ) -> OutreachMessageResponse:
        """Create a draft message record. Verifies Gmail is connected."""
        gmail_creds = await users_dao.get_gmail_credentials(user_id)
        if not gmail_creds:
            raise ValidationException("Gmail not connected. Please connect Gmail to create drafts.")

        message = await outreach_messages_dao.create(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            channel="email",
            direction="outbound",
            template_id=template_id,
            status="draft",
            gmail_thread_id=gmail_thread_id,
            sequence_id=sequence_id,
            sequence_step=sequence_step,
        )

        app_logger.info(f"Draft saved: {message.id}")
        return OutreachMessageResponse.from_message(message)

    async def _update_draft_record(
        self,
        user_id: str,
        message_id: str,
        subject: Optional[str] = None,
        body: Optional[str] = None,
    ) -> OutreachMessageResponse:
        """Update an existing draft record."""
        message = await outreach_messages_dao.update_content(
            message_id=message_id,
            user_id=user_id,
            subject=subject,
            body=body,
        )
        if not message:
            raise ResourceNotFoundException("Draft not found")
        return OutreachMessageResponse.from_message(message)

    async def _record_inbound(
        self,
        user_id: str,
        contact_id: str,
        gmail_message_id: str,
        gmail_thread_id: str,
        from_email: str,
        subject: str,
        body: str,
    ) -> Optional[OutreachMessageResponse]:
        """Record an inbound message. Returns None if duplicate."""
        exists = await outreach_messages_dao.has_message_by_gmail_id(user_id, gmail_message_id)
        if exists:
            app_logger.debug(f"Inbound message already recorded: {gmail_message_id}")
            return None

        message = await outreach_messages_dao.create_inbound(
            user_id=user_id,
            contact_id=contact_id,
            subject=subject,
            body=body,
            gmail_message_id=gmail_message_id,
            gmail_thread_id=gmail_thread_id,
        )

        app_logger.info(f"Inbound message recorded: {message.id} from {from_email}")
        return OutreachMessageResponse.from_message(message)


def _format_links_for_body(links: List[Dict[str, str]]) -> str:
    """Format links as text to append to email body."""
    if not links:
        return ""
    lines = ["\n\n---"]
    for link in links:
        lines.append(f"{link['label']}: {link['url']}")
    return "\n".join(lines)


async def _fetch_resume_for_attachment(user_id: str) -> Dict[str, Any]:
    """Fetch user's resume from GCS for email attachment."""
    resume_meta = await users_dao.get_resume(user_id)
    if not resume_meta or not resume_meta.get("gcs_key"):
        raise ValidationException(
            "Cannot attach resume - no resume has been uploaded. "
            "Please upload your resume in Settings first."
        )

    gcs_key = resume_meta["gcs_key"]
    filename = resume_meta["file_name"]

    resume_bytes = await gcs_client.download_blob(gcs_key)

    if filename.lower().endswith(".pdf"):
        content_type = "application/pdf"
    elif filename.lower().endswith(".docx"):
        content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif filename.lower().endswith(".doc"):
        content_type = "application/msword"
    else:
        content_type = "application/octet-stream"

    return {
        "filename": filename,
        "data": resume_bytes,
        "content_type": content_type,
    }


outreach_manager = OutreachManager()
