"""
SequenceManager - V2

Manages outreach sequence entities (CRUD operations).

Sequences are company-scoped (one sequence per user+company). They define the steps
and timing for automated outreach campaigns.

Enrollment operations (enroll, unenroll, approve, advance) remain in
ContactRelationshipManager since they modify contact_tracking state.
"""

from typing import Any, Dict, List, Optional

from melting.core.dao.contact_tracking_dao import contact_tracking_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.sequences import SequenceResponse
from melting.infra.logging import app_logger

# Default templates for sequence steps - used when user hasn't customized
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
        "subject": None,  # No subject - continues same Gmail thread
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
        "subject": None,  # No subject - continues same Gmail thread
        "body": """Hi {{contact.first_name}},

Wanted to bump this one more time regarding {{company.name}}. Would love to connect when you have a moment.

Best,
{{user.first_name}}""",
        "attach_resume": False,
    },
]


class SequenceManager:
    """
    Business logic for outreach sequence entities.

    Handles:
    - Sequence CRUD (create, get, update, delete)
    - Sequence retrieval by ID
    - Enrolled contacts listing
    """

    async def create_sequence(
        self,
        user_id: str,
        company_id: str,
        name: str,
        steps: List[Dict[str, Any]],
        status: str = "draft",
    ) -> SequenceResponse:
        """
        Create an outreach sequence.

        Auto-links templates to each step from user preferences (or creates from defaults).
        """
        if not name or not name.strip():
            raise ValidationException("Sequence name is required")

        if not steps:
            raise ValidationException("Sequence must have at least one step")

        # Auto-link templates to each step from user preferences
        for i, step in enumerate(steps):
            template = await self.get_step_template(user_id, i + 1)
            step["template_id"] = template.id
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

    # =========================================================================
    # SEQUENCE TEMPLATE PREFERENCES
    # =========================================================================

    async def get_sequence_template_preferences(self, user_id: str) -> Dict[str, str]:
        """Get user's sequence template preferences from profile."""
        profile = await users_dao.get_profile(user_id)
        if not profile:
            return {}
        return profile.get("sequence_templates", {})

    async def set_sequence_template_preference(
        self, user_id: str, step_number: int, template_id: str
    ) -> None:
        """Set user's preferred template for a sequence step."""
        profile = await users_dao.get_profile(user_id) or {}
        if "sequence_templates" not in profile:
            profile["sequence_templates"] = {}
        profile["sequence_templates"][str(step_number)] = template_id
        await users_dao.update_profile(user_id, profile)

    async def get_step_template(self, user_id: str, step_number: int) -> Dict[str, Any]:
        """
        Get template for a sequence step - user's preference or create from default.

        If user has a saved preference and the template still exists, returns it.
        Otherwise, creates a new template from the default and saves the preference.
        """
        from melting.core.template_manager import template_manager

        prefs = await self.get_sequence_template_preferences(user_id)
        template_id = prefs.get(str(step_number))

        if template_id:
            try:
                return await template_manager.get_template(user_id, template_id)
            except ResourceNotFoundException:
                app_logger.info(f"Saved template {template_id} was deleted, creating new template for step {step_number}")

        # Create template from default (or find existing one by name)
        default_idx = min(step_number - 1, len(DEFAULT_SEQUENCE_TEMPLATES) - 1)
        default = DEFAULT_SEQUENCE_TEMPLATES[default_idx]
        template_name = f"Sequence Step {step_number} - {default['name']}"

        # Check if template with this name already exists
        from melting.core.dao.outreach_templates_dao import outreach_templates_dao
        from melting.core.models.outreach import OutreachTemplateResponse

        existing = await outreach_templates_dao.get_by_name(user_id, template_name)
        if existing:
            template = OutreachTemplateResponse.from_template(existing)
        else:
            template = await template_manager.create_template(
                user_id=user_id,
                name=template_name,
                subject=default["subject"],
                body=default["body"],
                channel="email",
                category=default["category"],
                attach_resume=default["attach_resume"],
            )

        # Save as preference
        await self.set_sequence_template_preference(user_id, step_number, template.id)

        return template

    async def reset_step_template(
        self, user_id: str, sequence_id: str, step_number: int
    ) -> SequenceResponse:
        """
        Reset a sequence step's template to user preference or default.

        This is sequence-scoped - does NOT affect user's global preferences.
        """
        # Get template from user's preferences (or create from default)
        template = await self.get_step_template(user_id, step_number)

        # Get sequence (validates user ownership)
        sequence = await contact_tracking_dao.get_sequence_by_id(sequence_id, user_id)
        if not sequence:
            raise ResourceNotFoundException("Sequence not found")

        # Validate step number
        steps = sequence.steps
        if step_number < 1 or step_number > len(steps):
            raise ValidationException(f"Invalid step number: {step_number}")

        # Update step's template_id
        steps[step_number - 1]["template_id"] = template.id

        # Save updated sequence (validates user ownership)
        updated = await contact_tracking_dao.update_sequence(
            sequence_id=sequence_id,
            user_id=user_id,
            steps=steps,
        )

        if not updated:
            raise ResourceNotFoundException("Sequence not found")

        return SequenceResponse.from_sequence(updated)


sequence_manager = SequenceManager()
