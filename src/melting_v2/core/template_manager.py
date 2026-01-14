"""
TemplateManager - V2

Manages outreach templates for email/LinkedIn messaging.

V2 Design:
- All templates are user-owned (no system templates)
- Auto-extracts variables from {{variable}} pattern
- No favorites/hidden - just usage-based sorting
"""

from typing import Any, Dict, List, Optional

from melting_v2.core.dao.outreach_templates_dao import outreach_templates_dao
from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException
from melting_v2.infra.logging import app_logger


class TemplateManager:
    """
    Business logic for template operations.

    Handles:
    - Template CRUD with validation
    - Variable extraction from {{var}} pattern
    - Template duplication
    - Usage tracking
    """

    # =========================================================================
    # CREATE
    # =========================================================================

    async def create_template(
        self,
        user_id: str,
        name: str,
        body: str,
        subject: Optional[str] = None,
        channel: str = "email",
        category: Optional[str] = None,
        attach_resume: bool = False,
    ) -> Dict[str, Any]:
        """
        Create a new template.

        Args:
            user_id: User UUID
            name: Template name (must be unique per user)
            body: Template body with {{variable}} placeholders
            subject: Optional subject line
            channel: email/linkedin/sms
            category: initial/follow_up/final/custom
            attach_resume: Whether to attach user's resume when sending

        Returns:
            Template dict with auto-extracted variables

        Raises:
            ValidationException: Missing name/body or duplicate name
        """
        # Validate required fields
        if not name or not name.strip():
            raise ValidationException("Template name is required")

        if not body or not body.strip():
            raise ValidationException("Template body is required")

        # Check for duplicate name
        name_exists = await outreach_templates_dao.check_name_exists(user_id, name)
        if name_exists:
            raise ValidationException(f"Template '{name}' already exists")

        # Create template (DAO handles variable extraction)
        template = await outreach_templates_dao.create(
            user_id=user_id,
            name=name.strip(),
            body=body,
            subject=subject,
            channel=channel,
            category=category,
            attach_resume=attach_resume,
        )

        app_logger.info(f"Template created: {template.id} for user {user_id}")

        return self._to_dict(template)

    # =========================================================================
    # READ
    # =========================================================================

    async def get_template(
        self,
        user_id: str,
        template_id: str,
    ) -> Dict[str, Any]:
        """
        Get a template by ID.

        Args:
            user_id: User UUID (for ownership check)
            template_id: Template UUID

        Returns:
            Template dict

        Raises:
            ResourceNotFoundException: Template not found or not owned by user
        """
        template = await outreach_templates_dao.get_by_id(template_id)

        if not template or template.user_id != user_id:
            raise ResourceNotFoundException("Template not found")

        return self._to_dict(template)

    async def list_templates(
        self,
        user_id: str,
        channel: Optional[str] = None,
        category: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        List user's templates with optional filters.

        Results are sorted by times_used DESC, updated_at DESC.

        Args:
            user_id: User UUID
            channel: Filter by channel (email/linkedin/sms)
            category: Filter by category
            search: Search by name (case-insensitive)
            limit: Max results
            offset: Pagination offset

        Returns:
            List of template dicts
        """
        templates = await outreach_templates_dao.get_user_templates(
            user_id=user_id,
            channel=channel,
            category=category,
            search=search,
            limit=limit,
            offset=offset,
        )

        return [self._to_dict(t) for t in templates]

    # =========================================================================
    # UPDATE
    # =========================================================================

    async def update_template(
        self,
        user_id: str,
        template_id: str,
        name: Optional[str] = None,
        body: Optional[str] = None,
        subject: Optional[str] = None,
        channel: Optional[str] = None,
        category: Optional[str] = None,
        attach_resume: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Update template fields.

        Variables are re-extracted if body or subject changes.

        Args:
            user_id: User UUID (for ownership check)
            template_id: Template UUID
            name: New name
            body: New body
            subject: New subject
            channel: New channel
            category: New category
            attach_resume: Whether to attach user's resume when sending

        Returns:
            Updated template dict

        Raises:
            ResourceNotFoundException: Template not found or not owned by user
        """
        template = await outreach_templates_dao.update(
            template_id=template_id,
            user_id=user_id,
            name=name,
            body=body,
            subject=subject,
            channel=channel,
            category=category,
            attach_resume=attach_resume,
        )

        if not template:
            raise ResourceNotFoundException("Template not found")

        app_logger.info(f"Template updated: {template_id}")

        return self._to_dict(template)

    # =========================================================================
    # DELETE
    # =========================================================================

    async def delete_template(
        self,
        user_id: str,
        template_id: str,
    ) -> bool:
        """
        Delete a template.

        Args:
            user_id: User UUID (for ownership check)
            template_id: Template UUID

        Returns:
            True if deleted, False if not found or not owned
        """
        deleted = await outreach_templates_dao.delete(template_id, user_id)

        if deleted:
            app_logger.info(f"Template deleted: {template_id}")

        return deleted

    # =========================================================================
    # DUPLICATE
    # =========================================================================

    async def duplicate_template(
        self,
        user_id: str,
        template_id: str,
        new_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Duplicate a template.

        Args:
            user_id: User UUID
            template_id: Source template ID
            new_name: Optional name for copy (auto-generates if not provided)

        Returns:
            New template dict

        Raises:
            ResourceNotFoundException: Source template not found
        """
        template = await outreach_templates_dao.duplicate(
            template_id=template_id,
            user_id=user_id,
            new_name=new_name,
        )

        if not template:
            raise ResourceNotFoundException("Template not found")

        app_logger.info(f"Template duplicated: {template_id} -> {template.id}")

        return self._to_dict(template)

    # =========================================================================
    # RENDER
    # =========================================================================

    async def render_template(
        self,
        user_id: str,
        template_id: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        Render a template with variable substitution.

        Fetches the template and substitutes {{variable}} placeholders
        with real data from contact/company/job.

        Args:
            user_id: User UUID
            template_id: Template UUID
            contact_id: Optional contact for variable substitution
            company_id: Optional company for variable substitution
            job_id: Optional job for variable substitution

        Returns:
            {"subject": "...", "body": "...", "template_id": "..."}

        Raises:
            ResourceNotFoundException: Template not found
        """
        from melting_v2.core.template_renderer import template_renderer

        template = await outreach_templates_dao.get_by_id(template_id)
        if not template or template.user_id != user_id:
            raise ResourceNotFoundException("Template not found")

        # Render with real data
        rendered = await template_renderer.preview_template_content(
            user_id=user_id,
            subject_template=template.subject or "",
            body_template=template.body,
            contact_id=contact_id,
            company_id=company_id,
            job_id=job_id,
            use_sample_data=False,
        )

        # Increment usage counter
        await outreach_templates_dao.increment_usage(template_id)

        return {
            "subject": rendered["subject"],
            "body": rendered["body"],
            "template_id": template_id,
        }

    async def preview_template(
        self,
        user_id: str,
        subject_template: str,
        body_template: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        use_sample_data: bool = False,
    ) -> Dict[str, str]:
        """
        Preview template content without saving.

        Args:
            user_id: User UUID
            subject_template: Subject with {{variable}} placeholders
            body_template: Body with {{variable}} placeholders
            contact_id: Optional contact for real data
            company_id: Optional company for real data
            job_id: Optional job for real data
            use_sample_data: Use sample values instead of real data

        Returns:
            {"subject": "...", "body": "..."}
        """
        from melting_v2.core.template_renderer import template_renderer

        return await template_renderer.preview_template_content(
            user_id=user_id,
            subject_template=subject_template,
            body_template=body_template,
            contact_id=contact_id,
            company_id=company_id,
            job_id=job_id,
            use_sample_data=use_sample_data,
        )

    def validate_placeholders(
        self,
        subject_template: str,
        body_template: str,
    ) -> Dict[str, Any]:
        """
        Validate placeholders in template content.

        Args:
            subject_template: Subject to validate
            body_template: Body to validate

        Returns:
            {"valid": bool, "invalid_placeholders": [...]}
        """
        from melting_v2.core.template_renderer import template_renderer

        return template_renderer.validate_template_placeholders(
            subject_template=subject_template,
            body_template=body_template,
        )

    def get_available_placeholders(self) -> List[Dict[str, str]]:
        """
        Get list of available placeholders for UI.

        Returns:
            List of {"key": "...", "description": "...", "sample_value": "...", "category": "..."}
        """
        from melting_v2.core.template_renderer import template_renderer

        return template_renderer.get_available_placeholders()

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _to_dict(self, template) -> Dict[str, Any]:
        """Convert template model to dict."""
        return {
            "id": template.id,
            "user_id": template.user_id,
            "name": template.name,
            "channel": template.channel,
            "category": template.category,
            "subject": template.subject,
            "body": template.body,
            "variables": template.variables or [],
            "attach_resume": template.attach_resume,
            "times_used": template.times_used,
            "last_used_at": template.last_used_at,
            "created_at": template.created_at,
            "updated_at": template.updated_at,
        }


# Singleton instance
template_manager = TemplateManager()
