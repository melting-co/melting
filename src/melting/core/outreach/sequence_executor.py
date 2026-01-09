"""Executor for sequence draft generation.

This module handles automated draft generation for sequences.
A scheduler runs every 3 hours:
1. Scans Gmail inboxes to detect responses (marks as ENGAGED)
2. Auto-exhausts enrollments past their final response window (marks as EXHAUSTED)
3. Finds enrollments ready for their next step
4. Generates drafts for remaining active enrollments
"""

import json
from datetime import datetime
from typing import Any, Dict, Optional

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.contacts_dao import contacts_dao
from melting.core.dao.models import (
    CompanySequence,
    EnrollmentStatus,
    SequenceEnrollment,
    SequenceStep,
)
from melting.core.dao.sequences_dao import sequences_dao
from melting.core.dao.users_dao import users_dao
from melting.core.infrastructure.logging import app_logger
from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.outreach.message_manager import message_manager
from melting.core.outreach.template_renderer import template_renderer


class SequenceExecutor:
    """
    Handles draft generation for sequences.

    Called by scheduler to generate drafts for enrollments that are ready.
    """

    async def generate_pending_drafts(self, limit: int = 100) -> Dict[str, Any]:
        """
        Generate drafts for all enrollments ready for their next step.

        This is the main entry point called by the scheduler.
        Before generating drafts, scans all user inboxes to detect responses.

        Args:
            limit: Maximum number of enrollments to process

        Returns:
            Summary of generation results
        """
        app_logger.info("Starting draft generation run")

        # First, scan all user inboxes to detect responses
        inbox_stats = await self._scan_all_user_inboxes()
        app_logger.info(f"Inbox scan complete: {inbox_stats}")

        # Auto-exhaust enrollments past their final response window
        # This marks contacts who completed all steps with no reply as EXHAUSTED
        exhaust_stats = await self.auto_exhaust_expired_enrollments()
        app_logger.info(f"Auto-exhaust complete: {exhaust_stats}")

        # Find enrollments ready for draft
        enrollments = await sequences_dao.get_enrollments_ready_for_draft(limit)

        app_logger.info(f"Found {len(enrollments)} enrollments ready for draft")

        generated = 0
        errors = 0
        skipped = 0

        for enrollment in enrollments:
            try:
                result = await self._generate_draft_for_enrollment(enrollment)
                if result:
                    generated += 1
                else:
                    skipped += 1
            except Exception as e:
                app_logger.error(
                    f"Error generating draft for enrollment {enrollment.id}: {e}"
                )
                await self._handle_generation_error(enrollment, str(e))
                errors += 1

        app_logger.info(
            f"Draft generation complete: {generated} generated, "
            f"{skipped} skipped, {errors} errors"
        )

        return {
            "generated": generated,
            "skipped": skipped,
            "errors": errors,
            "total_processed": len(enrollments),
            "exhausted": exhaust_stats["exhausted"],
        }

    async def generate_draft_for_enrollment(
        self,
        enrollment_id: str,
    ) -> Optional[Dict[str, str]]:
        """
        Generate a draft for a specific enrollment.

        Can be called manually to regenerate a draft.

        Returns:
            Draft content (subject, body) or None
        """
        enrollment = await sequences_dao.get_enrollment_by_id(enrollment_id)
        if not enrollment:
            app_logger.warning(f"Enrollment not found: {enrollment_id}")
            return None

        return await self._generate_draft_for_enrollment(enrollment)

    async def _generate_draft_for_enrollment(
        self,
        enrollment: SequenceEnrollment,
    ) -> Optional[Dict[str, str]]:
        """
        Internal method to generate draft for an enrollment.

        Args:
            enrollment: The enrollment to generate draft for

        Returns:
            Draft content or None if skipped
        """
        # Get sequence
        sequence = await sequences_dao.get_sequence_by_id(enrollment.sequence_id)
        if not sequence:
            app_logger.warning(f"Sequence not found for enrollment {enrollment.id}")
            return None

        # Check sequence is active
        if sequence.status != "active":
            app_logger.debug(
                f"Sequence {sequence.id} is not active, skipping enrollment {enrollment.id}"
            )
            return None

        # Note: Response detection is handled by inbox monitoring, which sets
        # enrollment status to RESPONDED. Those enrollments won't be returned
        # by get_enrollments_ready_for_draft() since it only returns ACTIVE.

        # Check if enrollment is past last step
        # Note: These are handled by auto_exhaust_expired_enrollments() instead
        # They're in "Awaiting Response" state until response window expires
        if enrollment.current_step > len(sequence.steps):
            app_logger.debug(
                f"Enrollment {enrollment.id} past last step, "
                "waiting for response window to expire"
            )
            return None

        # Get current step
        step = sequence.steps[enrollment.current_step - 1]

        # Get context
        # contacts_dao.get_by_id returns Dict[str, Any]
        # companies_dao.get_by_id returns Company object
        # users_dao.get_by_id returns User object
        # users_dao.get_user_context returns {first_name, last_name, preferences, ai_profile, ...}
        contact = await contacts_dao.get_by_id(enrollment.contact_id)
        company = await companies_dao.get_by_id(sequence.company_id)
        user = await users_dao.get_by_id(sequence.user_id)
        user_context = await users_dao.get_user_context(sequence.user_id)

        if not contact or not company or not user:
            app_logger.warning(
                f"Missing context for enrollment {enrollment.id}: "
                f"contact={bool(contact)}, company={bool(company)}, user={bool(user)}"
            )
            return None

        # Generate draft
        if step.use_personalization:
            draft = await self._generate_personalized_draft(
                enrollment=enrollment,
                step=step,
                contact=contact,
                company=company,
                user=user,
                user_context=user_context,
            )
        else:
            draft = await self._generate_template_draft(
                enrollment=enrollment,
                step=step,
                contact=contact,
                company=company,
                user=user,
                user_context=user_context,
            )

        # Create message draft (upsert - one draft per user+company+contact)
        result = await message_manager.create_draft(
            user_id=sequence.user_id,
            company_id=sequence.company_id,
            contact_id=enrollment.contact_id,
            subject=draft["subject"],
            body=draft["body"],
            message_type="cold_outreach",
            create_new=False,  # Upsert - update existing draft if present
        )
        draft_message_id = result["draft"]["id"]

        # Link draft message to enrollment
        await sequences_dao.update_enrollment_draft(
            enrollment_id=enrollment.id,
            draft_message_id=draft_message_id,
            status=EnrollmentStatus.DRAFT_PENDING.value,
        )

        # Update pending draft count only if a new draft was created (not updated)
        if result["action"] == "created":
            await sequences_dao.increment_pending_draft_count(sequence.id, 1)

        app_logger.info(
            f"Generated draft for enrollment {enrollment.id}, step {step.step_number}, "
            f"message_id={draft_message_id}"
        )

        return draft

    async def _generate_personalized_draft(
        self,
        enrollment: SequenceEnrollment,
        step: SequenceStep,
        contact: Dict[str, Any],
        company: Any,  # Company object
        user: Any,  # User object
        user_context: Dict[str, Any],  # User context with first_name, last_name, etc.
    ) -> Dict[str, Any]:
        """
        Generate a personalized draft.

        For now, this uses template rendering with enhanced context.
        Full PersonalizationEngine integration will be added in Phase 6.
        """
        variables = template_renderer.build_variables_from_data(
            user=user,
            user_context=user_context,
            contact=contact,
            company=company,
            include_underscore_notation=True,
        )
        # Add sequence-specific variable
        original_subject = enrollment.original_subject if enrollment.original_subject else f"Interested in {company.name}"
        variables["original_subject"] = original_subject

        # Get user's first name from user_context
        user_first_name = user_context["first_name"] if user_context["first_name"] else user.username

        # Generate subject
        if step.step_number == 1:
            subject = f"Interested in {company.name}"
        else:
            original = enrollment.original_subject if enrollment.original_subject else f"Interested in {company.name}"
            subject = f"Re: {original}"

        # Generate body
        if step.step_number == 1:
            body = self._generate_initial_email_body(
                contact_first_name=contact["first_name"],
                company_name=company.name,
                user_first_name=user_first_name,
            )
        else:
            # Use template for follow-ups
            if step.body_template:
                body = await template_renderer.render(step.body_template, variables)
            else:
                body = self._generate_followup_body(
                    contact_first_name=contact["first_name"],
                    user_first_name=user_first_name,
                    step_number=step.step_number,
                )

        return {
            "subject": subject,
            "body": body,
            "context_used": ["contact", "company", "user"],
            "hooks_used": [],
        }

    async def _generate_template_draft(
        self,
        enrollment: SequenceEnrollment,
        step: SequenceStep,
        contact: Dict[str, Any],
        company: Any,  # Company object
        user: Any,  # User object
        user_context: Dict[str, Any],  # User context with first_name, last_name, etc.
    ) -> Dict[str, Any]:
        """Generate a draft using templates."""
        variables = template_renderer.build_variables_from_data(
            user=user,
            user_context=user_context,
            contact=contact,
            company=company,
            include_underscore_notation=True,
        )
        # Add sequence-specific variable
        original_subject = enrollment.original_subject if enrollment.original_subject else f"Interested in {company.name}"
        variables["original_subject"] = original_subject

        # Get user's first name from user_context
        user_first_name = user_context["first_name"] if user_context["first_name"] else user.username

        # Render subject
        if step.subject_template:
            subject = await template_renderer.render(step.subject_template, variables)
        else:
            original = enrollment.original_subject if enrollment.original_subject else f"Interested in {company.name}"
            subject = original

        # Render body
        if step.body_template:
            body = await template_renderer.render(step.body_template, variables)
        else:
            body = self._generate_initial_email_body(
                contact_first_name=contact["first_name"],
                company_name=company.name,
                user_first_name=user_first_name,
            )

        return {
            "subject": subject,
            "body": body,
            "context_used": ["template"],
            "hooks_used": [],
        }

    def _generate_initial_email_body(
        self,
        contact_first_name: str,
        company_name: str,
        user_first_name: str,
    ) -> str:
        """Generate a basic initial email body."""
        return f"""Hi {contact_first_name},

I came across {company_name} and was impressed by the work you're doing.

I'm currently exploring new opportunities and would love to learn more about the team and culture.

Would you have 15 minutes for a quick chat?

Thanks,
{user_first_name}"""

    def _generate_followup_body(
        self,
        contact_first_name: str,
        user_first_name: str,
        step_number: int,
    ) -> str:
        """Generate a follow-up email body."""
        if step_number == 2:
            return f"""Hi {contact_first_name},

Just wanted to follow up on my previous email. I'm still very interested in learning more about the team.

Would you have a few minutes to chat this week?

Best,
{user_first_name}"""
        else:
            return f"""Hi {contact_first_name},

I wanted to reach out one more time. I understand you're busy, but I'd really appreciate even a brief conversation.

If now isn't a good time, I'd be happy to reconnect in a few weeks.

Thanks,
{user_first_name}"""

    async def _complete_enrollment(
        self,
        enrollment: SequenceEnrollment,
        sequence: CompanySequence,
    ) -> None:
        """Mark enrollment as completed."""
        await sequences_dao.complete_enrollment(
            enrollment_id=enrollment.id,
            completed_at=datetime.utcnow(),
        )
        await sequences_dao.increment_completed_count(sequence.id, 1)

        app_logger.info(f"Completed enrollment {enrollment.id}")

    async def auto_exhaust_expired_enrollments(
        self, limit: int = 100
    ) -> Dict[str, Any]:
        """
        Mark enrollments as EXHAUSTED after their final response window expires.

        Called by scheduler after inbox scan but before draft generation.
        Finds AWAITING_RESPONSE enrollments that:
        - Are past their last step (current_step > total steps)
        - Have expired next_step_at (response window passed)
        - Contact has not engaged (is_engaged = FALSE)

        Returns:
            Stats dict: {"exhausted": N, "errors": N}
        """
        app_logger.info("Checking for enrollments past response window")

        # Get enrollments past their response window
        enrollments = await sequences_dao.get_enrollments_past_response_window(limit)

        exhausted = 0
        errors = 0

        for enrollment_data in enrollments:
            try:
                # Parse steps to get total count
                steps = enrollment_data["steps"]
                if isinstance(steps, str):
                    steps = json.loads(steps)
                total_steps = len(steps)
                current_step = enrollment_data["current_step"]

                # Only exhaust if past the last step
                # (On last step but not sent yet = waiting for draft, not exhausted)
                if current_step > total_steps:
                    enrollment_id = str(enrollment_data["enrollment_id"])
                    sequence_id = str(enrollment_data["sequence_id"])

                    await sequences_dao.complete_enrollment(
                        enrollment_id=enrollment_id,
                        completed_at=datetime.utcnow(),
                        status="exhausted",
                    )
                    await sequences_dao.increment_completed_count(sequence_id, 1)

                    app_logger.info(
                        f"Auto-exhausted enrollment {enrollment_id} "
                        f"(step {current_step}/{total_steps}, no response)"
                    )
                    exhausted += 1

            except Exception as e:
                app_logger.error(
                    f"Error exhausting enrollment {enrollment_data.get('enrollment_id')}: {e}"
                )
                errors += 1

        app_logger.info(
            f"Auto-exhaust complete: {exhausted} exhausted, {errors} errors"
        )

        return {
            "exhausted": exhausted,
            "errors": errors,
        }

    async def _scan_all_user_inboxes(self) -> Dict[str, Any]:
        """
        Scan Gmail inboxes for all users with active sequences.

        Called before generating drafts to ensure contact statuses are current.

        Returns:
            Stats dict: {"users_scanned": N, "total_responses": N, "users_failed": N}
        """
        # Get users with Gmail connected
        users = await users_dao.get_users_with_gmail_connected()
        app_logger.info(f"Scanning inboxes for {len(users)} users with Gmail")

        users_scanned = 0
        total_responses = 0
        users_failed = 0

        for user in users:
            user_id = str(user["id"])
            try:
                result = await inbox_monitoring.scan_user_inbox(user_id)
                total_responses += result.get("responses_detected")
                users_scanned += 1
            except Exception as e:
                # Log error but continue with other users
                app_logger.warning(f"Failed to scan inbox for user {user_id}: {e}")
                users_failed += 1
                continue

        return {
            "users_scanned": users_scanned,
            "total_responses": total_responses,
            "users_failed": users_failed,
        }

    async def _handle_generation_error(
        self,
        enrollment: SequenceEnrollment,
        error_message: str,
    ) -> None:
        """Handle error during draft generation."""
        new_count = enrollment.error_count + 1

        if new_count >= 3:
            # Mark as error after too many failures
            await sequences_dao.set_enrollment_error(enrollment.id, error_message)
            app_logger.warning(
                f"Enrollment {enrollment.id} marked as error after {new_count} failures"
            )
        else:
            # Just increment error count, will retry next run
            await sequences_dao.set_enrollment_error(enrollment.id, error_message)


# Singleton instance
sequence_executor = SequenceExecutor()


# =============================================================================
# Scheduler Entry Point
# =============================================================================


async def generate_pending_drafts() -> Dict[str, Any]:
    """
    Entry point for scheduler.

    Called every 3 hours to generate drafts for enrollments ready for next step.
    """
    try:
        result = await sequence_executor.generate_pending_drafts()
        app_logger.info(f"Scheduled draft generation complete: {result}")
        return result
    except Exception as e:
        app_logger.error(f"Scheduled draft generation failed: {e}")
        raise
