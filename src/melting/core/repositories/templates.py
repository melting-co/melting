"""Templates repository - CRUD operations for email templates"""

from typing import Any, Dict, List, Optional

from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)


# Allowed template categories
ALLOWED_CATEGORIES = ["outreach", "followup", "thank_you", "general"]


class TemplateRepository:
    """Repository for template entity CRUD operations.

    Contains:
    - Create/read/update/delete operations
    - User preferences (favorites, hidden)
    - Category management

    Does NOT contain:
    - Template rendering (variable substitution)
    - Email sending
    """

    async def get(self, template_id: str) -> Dict[str, Any]:
        """
        Get template by ID.

        Args:
            template_id: Template UUID

        Returns:
            Template dict
        """
        from melting.core.dao.templates_dao import templates_dao

        if not template_id or not template_id.strip():
            raise ValidationException("Template ID is required")

        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException(f"Template '{template_id}' not found")

        return template

    async def list_by_category(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get available templates, optionally filtered by category.

        Args:
            category: Optional category filter

        Returns:
            List of template dicts
        """
        from melting.core.dao.templates_dao import templates_dao
        return await templates_dao.get_all_templates(category)

    async def list_all_for_user(
        self,
        user_id: str,
        category: Optional[str] = None,
        favorites_only: bool = False,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        List all templates for a user (user's own + system templates).

        Args:
            user_id: User UUID
            category: Optional category filter
            favorites_only: Only return favorited templates
            search: Optional search term
            limit: Maximum results per group
            offset: Pagination offset

        Returns:
            {
                "user_templates": [...],
                "system_templates": [...],
                "total_user": N,
                "total_system": N
            }
        """
        from melting.core.dao.templates_dao import templates_dao

        # Get user templates
        user_templates = await templates_dao.get_user_templates(
            user_id=user_id,
            category=category,
            search=search,
            limit=limit,
            offset=offset
        )

        # Get system templates (excluding hidden)
        system_templates = await templates_dao.get_system_templates(
            user_id=user_id,
            category=category,
            search=search,
            limit=limit,
            offset=offset
        )

        # Filter to favorites only if requested
        if favorites_only:
            user_templates = [t for t in user_templates if t.get("is_favorite")]
            system_templates = [t for t in system_templates if t.get("is_favorite")]

        return {
            "user_templates": user_templates,
            "system_templates": system_templates,
            "total_user": len(user_templates),
            "total_system": len(system_templates)
        }

    async def create(
        self,
        user_id: str,
        name: str,
        subject_template: str,
        body_template: str,
        description: Optional[str] = None,
        category: str = "general",
        is_admin: bool = False,
        create_as_system: bool = False
    ) -> Dict[str, Any]:
        """
        Create a new template.

        Args:
            user_id: User UUID
            name: Template name
            subject_template: Subject with placeholders
            body_template: Body with placeholders
            description: Optional description
            category: Category (defaults to 'general')
            is_admin: Whether user is admin
            create_as_system: If True and user is admin, create as system template

        Returns:
            Created template dict
        """
        from melting.core.dao.templates_dao import templates_dao
        from melting.core.outreach.template_renderer import template_renderer

        # Only admins can create system templates
        if create_as_system and not is_admin:
            raise ValidationException("Only admins can create platform templates")

        # Validate inputs
        if not name or not name.strip():
            raise ValidationException("Template name is required")

        if not subject_template or not subject_template.strip():
            raise ValidationException("Subject template is required")

        if not body_template or not body_template.strip():
            raise ValidationException("Body template is required")

        # Validate category
        if category not in ALLOWED_CATEGORIES:
            raise ValidationException(
                f"Invalid category. Allowed: {', '.join(ALLOWED_CATEGORIES)}"
            )

        # Validate placeholders in subject and body
        invalid_placeholders = template_renderer.find_invalid_placeholders(
            subject_template + " " + body_template
        )
        if invalid_placeholders:
            raise ValidationException(
                f"Invalid placeholders found: {', '.join(invalid_placeholders)}"
            )

        # Determine effective user_id (None for system templates)
        effective_user_id = None if (create_as_system and is_admin) else user_id

        # Check for duplicate name
        name_exists = await templates_dao.check_name_exists(effective_user_id, name.strip())
        if name_exists:
            raise ValidationException("A template with this name already exists")

        # Create template
        return await templates_dao.create_template(
            user_id=effective_user_id,
            name=name.strip(),
            subject_template=subject_template.strip(),
            body_template=body_template.strip(),
            description=description.strip() if description else None,
            category=category
        )

    async def update(
        self,
        user_id: str,
        template_id: str,
        is_admin: bool = False,
        name: Optional[str] = None,
        description: Optional[str] = None,
        subject_template: Optional[str] = None,
        body_template: Optional[str] = None,
        category: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update a template.

        Args:
            user_id: User UUID
            template_id: Template ID
            is_admin: Whether user is admin (can edit system templates)
            name: Optional new name
            description: Optional new description
            subject_template: Optional new subject
            body_template: Optional new body
            category: Optional new category

        Returns:
            Updated template dict
        """
        from melting.core.dao.templates_dao import templates_dao
        from melting.core.outreach.template_renderer import template_renderer

        # Get template first to check ownership
        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException("Template not found")

        # Check authorization
        is_system = template["is_system"]
        if is_system:
            if not is_admin:
                raise ValidationException("Only admins can edit system templates")
            effective_user_id = None  # Signal admin editing system template
        else:
            if template.get("user_id") != user_id:
                raise ResourceNotFoundException("Template not found")
            effective_user_id = user_id

        # Validate category if provided
        if category is not None and category not in ALLOWED_CATEGORIES:
            raise ValidationException(
                f"Invalid category. Allowed: {', '.join(ALLOWED_CATEGORIES)}"
            )

        # Validate placeholders if subject or body provided
        content_to_validate = ""
        if subject_template:
            content_to_validate += subject_template + " "
        if body_template:
            content_to_validate += body_template

        if content_to_validate:
            invalid_placeholders = template_renderer.find_invalid_placeholders(content_to_validate)
            if invalid_placeholders:
                raise ValidationException(
                    f"Invalid placeholders found: {', '.join(invalid_placeholders)}"
                )

        # Update template
        updated = await templates_dao.update_template(
            template_id=template_id,
            user_id=effective_user_id,
            name=name.strip() if name else None,
            description=description.strip() if description else None,
            subject_template=subject_template.strip() if subject_template else None,
            body_template=body_template.strip() if body_template else None,
            category=category
        )

        if not updated:
            raise ResourceNotFoundException("Template not found or update failed")

        return updated

    async def delete_or_hide(self, user_id: str, template_id: str) -> Dict[str, Any]:
        """
        Delete a user template or hide a system template.

        Args:
            user_id: User UUID
            template_id: Template ID

        Returns:
            {"action": "deleted" | "hidden", "template_id": "..."}
        """
        from melting.core.dao.templates_dao import templates_dao
        from melting.core.dao.user_template_preferences_dao import (
            user_template_preferences_dao,
        )

        # Get template to check type
        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException("Template not found")

        is_system = template["is_system"]

        if is_system:
            # Hide system template for this user
            await user_template_preferences_dao.set_hidden(user_id, template_id, is_hidden=True)
            return {"action": "hidden", "template_id": template_id}
        else:
            # Check ownership
            if template.get("user_id") != user_id:
                raise ResourceNotFoundException("Template not found")

            # Delete user template
            deleted = await templates_dao.delete_template(template_id, user_id)
            if not deleted:
                raise ResourceNotFoundException("Template not found or already deleted")
            return {"action": "deleted", "template_id": template_id}

    async def duplicate(
        self,
        user_id: str,
        template_id: str,
        new_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Duplicate a template into user's own templates.

        Args:
            user_id: User UUID
            template_id: Source template ID
            new_name: Optional custom name

        Returns:
            New template dict
        """
        from melting.core.dao.templates_dao import templates_dao

        # Verify source template exists
        source = await templates_dao.get_by_id(template_id)
        if not source:
            raise ResourceNotFoundException("Source template not found")

        # Duplicate
        result = await templates_dao.duplicate_template(
            template_id=template_id,
            user_id=user_id,
            new_name=new_name.strip() if new_name else None
        )

        if result == "NAME_COLLISION_ERROR":
            raise ValidationException(
                "Could not generate unique template name after 99 attempts. Please provide a custom name."
            )

        if not result:
            raise ResourceNotFoundException("Source template not found")

        return result

    async def toggle_favorite(self, user_id: str, template_id: str) -> Dict[str, Any]:
        """
        Toggle favorite status for a template.

        Args:
            user_id: User UUID
            template_id: Template ID

        Returns:
            {"is_favorite": bool}
        """
        from melting.core.dao.templates_dao import templates_dao
        from melting.core.dao.user_template_preferences_dao import (
            user_template_preferences_dao,
        )

        # Verify template exists
        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException("Template not found")

        # Toggle favorite
        pref = await user_template_preferences_dao.toggle_favorite(user_id, template_id)
        return {"is_favorite": pref["is_favorite"]}

    def get_categories(self) -> List[str]:
        """
        Get list of allowed template categories.

        Returns:
            List of category strings
        """
        return list(ALLOWED_CATEGORIES)


# Singleton instance
template_repository = TemplateRepository()


def get_template_repository() -> TemplateRepository:
    """Get the template repository singleton"""
    return template_repository
