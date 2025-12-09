"""Business logic for email messaging"""

import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from melting.core.utils.encryption import decrypt_token, encrypt_token
from melting.core.infrastructure.logging import app_logger
from melting.core.exceptions import (
    ResourceNotFoundException,
    ValidationException,
)
from melting.core.usage_tracking.gmail_usage_tracker import gmail_usage_tracker


class MessageManager:
    """Manager for email messaging business logic"""

    # ============================================
    # TOKEN MANAGEMENT
    # ============================================

    async def _get_valid_access_token(self, user_id: str) -> str:
        """
        Get a valid Gmail access token, refreshing if needed.

        Args:
            user_id: User UUID

        Returns:
            Valid access token string

        Raises:
            ValidationException: If Gmail not connected
            SystemOperationException: If refresh fails
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.users_dao import users_dao

        credentials = await users_dao.get_gmail_credentials(user_id)
        if not credentials:
            raise ValidationException("Gmail not connected. Please connect your Gmail account first.")

        expires_at = credentials["expires_at"]
        now = datetime.now()

        # Check if token is expired or expiring within 5 minutes
        if expires_at and expires_at > now + timedelta(minutes=5):
            # Token is still valid
            return decrypt_token(credentials["access_token_encrypted"])

        # Token needs refresh
        app_logger.info(f"Refreshing Gmail access token for user: {user_id}")

        refresh_token = decrypt_token(credentials["refresh_token_encrypted"])
        new_tokens = await gmail_client.refresh_access_token(refresh_token)

        # Store refreshed token
        new_access_token_encrypted = encrypt_token(new_tokens["access_token"])
        await users_dao.update_gmail_access_token(
            user_id=user_id,
            access_token_encrypted=new_access_token_encrypted,
            expires_at=new_tokens["expires_at"]
        )

        return new_tokens["access_token"]

    async def get_gmail_email(self, user_id: str) -> Optional[str]:
        """
        Get the connected Gmail email address for a user.

        Args:
            user_id: User UUID

        Returns:
            Gmail email or None if not connected
        """
        from melting.core.dao.users_dao import users_dao

        credentials = await users_dao.get_gmail_credentials(user_id)
        return credentials["gmail_email"] if credentials else None

    # ============================================
    # TEMPLATE METHODS
    # ============================================

    async def get_templates(
        self,
        category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get available email templates.

        Args:
            category: Optional category filter ('outreach', 'followup', 'thank_you')

        Returns:
            List of template dicts
        """
        from melting.core.dao.templates_dao import templates_dao

        return await templates_dao.get_all_templates(category)

    async def get_template(self, template_id: str) -> Dict[str, Any]:
        """
        Get a specific template by ID.

        Args:
            template_id: Template ID (e.g., 'cold_outreach')

        Returns:
            Template dict

        Raises:
            ResourceNotFoundException: If template not found
        """
        from melting.core.dao.templates_dao import templates_dao

        if not template_id or not template_id.strip():
            raise ValidationException("Template ID is required")

        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException(f"Template '{template_id}' not found")

        return template

    async def render_template(
        self,
        template_id: str,
        user_id: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Render a template with variable substitution.

        Variables supported:
        - {{user.name}}: Current user's username
        - {{contact.first_name}}: Contact's first name
        - {{contact.last_name}}: Contact's last name
        - {{contact.name}}: Contact's full name
        - {{company.name}}: Company name

        Args:
            template_id: Template ID
            user_id: User UUID
            contact_id: Optional contact UUID for contact variables
            company_id: Optional company UUID for company variables

        Returns:
            {"subject": "...", "body": "..."}

        Raises:
            ValidationException: If required variables missing
            ResourceNotFoundException: If template/contact/company not found
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.templates_dao import templates_dao
        from melting.core.dao.users_dao import users_dao

        # Get template
        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException(f"Template '{template_id}' not found")

        # Build variables dict
        variables = {}

        # Get user info
        user = await users_dao.get_by_id(user_id)
        if user:
            variables["user.name"] = user.username

        # Get contact info if provided
        if contact_id:
            contact = await contacts_dao.get_by_id(contact_id)
            if contact:
                variables["contact.first_name"] = contact["first_name"]  # DB NOT NULL
                variables["contact.last_name"] = contact["last_name"]  # DB NOT NULL
                variables["contact.name"] = f"{contact['first_name']} {contact['last_name']}".strip()

                # If no company_id provided, try to get from contact
                if not company_id and contact.get("company_id"):
                    company_id = contact["company_id"]

        # Get company info if provided or derived from contact
        if company_id:
            company = await companies_dao.get_by_id(company_id)
            if company:
                variables["company.name"] = company.name

        # Render subject and body
        subject = self._substitute_variables(template["subject_template"], variables)
        body = self._substitute_variables(template["body_template"], variables)

        return {
            "subject": subject,
            "body": body,
            "template_id": template_id
        }

    def _substitute_variables(self, text: str, variables: Dict[str, str]) -> str:
        """
        Substitute {{variable}} placeholders in text.

        Args:
            text: Template text with {{variable}} placeholders
            variables: Dict of variable name -> value

        Returns:
            Text with variables substituted
        """
        def replace(match):
            var_name = match.group(1)
            value = variables.get(var_name)
            if value is None:
                return match.group(0)  # Keep placeholder if variable missing
            # Sanitize value to prevent injection
            return self._sanitize_placeholder_value(str(value))

        # Match {{variable.name}} pattern
        return re.sub(r'\{\{(\w+\.\w+)\}\}', replace, text)

    def _sanitize_placeholder_value(self, value: str) -> str:
        """
        Sanitize a placeholder value before inserting into template.

        Args:
            value: Raw value to sanitize

        Returns:
            Sanitized value safe for insertion
        """
        import html
        # HTML escape to prevent XSS (for future HTML support)
        sanitized = html.escape(value)
        # Strip control characters except newlines and tabs
        sanitized = "".join(
            char for char in sanitized
            if char in "\n\t" or (ord(char) >= 32 and ord(char) != 127)
        )
        return sanitized

    # ============================================
    # USER TEMPLATE MANAGEMENT
    # ============================================

    # Allowed template categories
    ALLOWED_CATEGORIES = ["outreach", "followup", "thank_you", "general"]

    # Valid placeholder definitions with sample values
    PLACEHOLDER_DEFINITIONS = {
        "user.name": {"description": "User's username", "sample": "Alex Johnson", "category": "user"},
        "user.email": {"description": "User's email address", "sample": "alex@example.com", "category": "user"},
        "user.gmail_email": {"description": "User's connected Gmail", "sample": "alex.johnson@gmail.com", "category": "user"},
        "contact.first_name": {"description": "Contact's first name", "sample": "Jane", "category": "contact"},
        "contact.last_name": {"description": "Contact's last name", "sample": "Smith", "category": "contact"},
        "contact.name": {"description": "Contact's full name", "sample": "Jane Smith", "category": "contact"},
        "contact.email": {"description": "Contact's email", "sample": "jane@company.com", "category": "contact"},
        "contact.title": {"description": "Contact's job title", "sample": "Engineering Manager", "category": "contact"},
        "contact.phone": {"description": "Contact's phone number", "sample": "+1 (555) 123-4567", "category": "contact"},
        "contact.location": {"description": "Contact's location", "sample": "San Francisco, CA", "category": "contact"},
        "contact.linkedin": {"description": "Contact's LinkedIn URL", "sample": "https://linkedin.com/in/janesmith", "category": "contact"},
        "company.name": {"description": "Company name", "sample": "Acme Corp", "category": "company"},
        "company.website": {"description": "Company website URL", "sample": "https://acme.com", "category": "company"},
        "company.industry": {"description": "Company industry", "sample": "Technology", "category": "company"},
        "company.size": {"description": "Company size", "sample": "500-1000 employees", "category": "company"},
        "company.location": {"description": "Company HQ location", "sample": "San Francisco, CA", "category": "company"},
        "company.description": {"description": "Company description (truncated)", "sample": "A leading technology company...", "category": "company"},
        "job.title": {"description": "Job title", "sample": "Senior Software Engineer", "category": "job"},
        "job.location": {"description": "Job location", "sample": "San Francisco, CA", "category": "job"},
        "job.seniority": {"description": "Seniority level", "sample": "Senior", "category": "job"},
        "job.type": {"description": "Employment type", "sample": "Full-time", "category": "job"},
    }

    async def list_all_templates(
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

    async def create_user_template(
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
            create_as_system: If True and user is admin, create as system/platform template

        Returns:
            Created template dict

        Raises:
            ValidationException: If validation fails
        """
        from melting.core.dao.templates_dao import templates_dao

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
        if category not in self.ALLOWED_CATEGORIES:
            raise ValidationException(
                f"Invalid category. Allowed: {', '.join(self.ALLOWED_CATEGORIES)}"
            )

        # Validate placeholders in subject and body
        invalid_placeholders = self._find_invalid_placeholders(subject_template + " " + body_template)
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

    async def update_user_template(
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

        Raises:
            ValidationException: If validation fails
            ResourceNotFoundException: If template not found or unauthorized
        """
        from melting.core.dao.templates_dao import templates_dao

        # Get template first to check ownership
        template = await templates_dao.get_by_id(template_id)
        if not template:
            raise ResourceNotFoundException("Template not found")

        # Check authorization - is_system is a computed field from DAO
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
        if category is not None and category not in self.ALLOWED_CATEGORIES:
            raise ValidationException(
                f"Invalid category. Allowed: {', '.join(self.ALLOWED_CATEGORIES)}"
            )

        # Validate placeholders if subject or body provided
        content_to_validate = ""
        if subject_template:
            content_to_validate += subject_template + " "
        if body_template:
            content_to_validate += body_template

        if content_to_validate:
            invalid_placeholders = self._find_invalid_placeholders(content_to_validate)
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

    async def delete_or_hide_template(
        self,
        user_id: str,
        template_id: str
    ) -> Dict[str, Any]:
        """
        Delete a user template or hide a system template.

        Args:
            user_id: User UUID
            template_id: Template ID

        Returns:
            {"action": "deleted" | "hidden", "template_id": "..."}

        Raises:
            ResourceNotFoundException: If template not found or unauthorized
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

    async def duplicate_template(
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

        Raises:
            ResourceNotFoundException: If source template not found
            ValidationException: If name collision cannot be resolved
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

    async def toggle_template_favorite(
        self,
        user_id: str,
        template_id: str
    ) -> Dict[str, Any]:
        """
        Toggle favorite status for a template.

        Args:
            user_id: User UUID
            template_id: Template ID

        Returns:
            {"is_favorite": bool}

        Raises:
            ResourceNotFoundException: If template not found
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

    async def preview_template_content(
        self,
        user_id: str,
        subject_template: str,
        body_template: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        use_sample_data: bool = False
    ) -> Dict[str, str]:
        """
        Preview template content with substituted placeholders.

        Args:
            user_id: User UUID
            subject_template: Subject with placeholders
            body_template: Body with placeholders
            contact_id: Optional contact for real data
            company_id: Optional company for real data
            job_id: Optional job for real data
            use_sample_data: Use sample placeholder values

        Returns:
            {"subject": "...", "body": "..."}
        """
        variables = {}

        if use_sample_data:
            # Use sample values from placeholder definitions
            for key, info in self.PLACEHOLDER_DEFINITIONS.items():
                variables[key] = info["sample"]
        else:
            # Build variables from real data
            variables = await self._build_template_variables(
                user_id=user_id,
                contact_id=contact_id,
                company_id=company_id,
                job_id=job_id
            )

        subject = self._substitute_variables(subject_template, variables)
        body = self._substitute_variables(body_template, variables)

        return {"subject": subject, "body": body}

    async def _build_template_variables(
        self,
        user_id: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Build variables dict from real data.

        Args:
            user_id: User UUID
            contact_id: Optional contact UUID
            company_id: Optional company UUID
            job_id: Optional job UUID

        Returns:
            Dict of variable name -> value
        """
        from melting.core.dao.companies_dao import companies_dao
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.jobs_dao import jobs_dao
        from melting.core.dao.users_dao import users_dao

        variables = {}

        # Get user info - user must exist since they're authenticated
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException(f"User not found: {user_id}")

        # Try to get full_name from user details (profile), fall back to username
        user_context = await users_dao.get_user_context(user_id)
        details = user_context["details"] if user_context["details"] else {}
        profile = details["profile"] if details and "profile" in details else {}
        full_name = profile["full_name"] if profile and "full_name" in profile else None
        variables["user.name"] = full_name if full_name else user.username
        variables["user.email"] = user.email
        gmail_email = user_context["gmail_email"] if "gmail_email" in user_context else None
        if gmail_email:
            variables["user.gmail_email"] = gmail_email

        # Get contact info
        if contact_id:
            contact = await contacts_dao.get_by_id(contact_id)
            if contact:
                first_name = contact["first_name"] or ""
                last_name = contact["last_name"] or ""
                variables["contact.first_name"] = first_name
                variables["contact.last_name"] = last_name
                variables["contact.name"] = f"{first_name} {last_name}".strip()
                if contact.get("email"):
                    variables["contact.email"] = contact["email"]
                if contact.get("title"):
                    variables["contact.title"] = contact["title"]
                if contact.get("phone"):
                    variables["contact.phone"] = contact["phone"]
                if contact.get("location"):
                    variables["contact.location"] = contact["location"]
                if contact.get("linkedin_url"):
                    variables["contact.linkedin"] = contact["linkedin_url"]

                # Derive company_id from contact if not provided
                if not company_id and contact.get("company_id"):
                    company_id = contact["company_id"]

        # Get company info
        if company_id:
            company = await companies_dao.get_by_id(company_id)
            if company:
                variables["company.name"] = company.name
                if company.website:
                    variables["company.website"] = company.website
                if company.industry:
                    variables["company.industry"] = company.industry
                if company.company_size:
                    variables["company.size"] = company.company_size
                if company.location:
                    variables["company.location"] = company.location
                if company.description:
                    # Truncate description
                    desc = company.description
                    if len(desc) > 200:
                        desc = desc[:197] + "..."
                    variables["company.description"] = desc

        # Get job info
        if job_id:
            job = await jobs_dao.get_by_id(job_id)
            if job:
                variables["job.title"] = job["title"] or ""
                if job.get("location"):
                    variables["job.location"] = job["location"]
                if job.get("seniority_level"):
                    variables["job.seniority"] = job["seniority_level"]
                if job.get("employment_type"):
                    variables["job.type"] = job["employment_type"]

        return variables

    def get_available_placeholders(self) -> List[Dict[str, str]]:
        """
        Get list of available placeholders with descriptions and sample values.

        Returns:
            List of placeholder info dicts
        """
        return [
            {
                "key": key,  # Return without braces - frontend adds them for display
                "description": info["description"],
                "sample_value": info["sample"],
                "category": info["category"]
            }
            for key, info in self.PLACEHOLDER_DEFINITIONS.items()
        ]

    def get_template_categories(self) -> List[str]:
        """
        Get list of allowed template categories.

        Returns:
            List of category strings
        """
        return list(self.ALLOWED_CATEGORIES)

    def _find_invalid_placeholders(self, text: str) -> List[str]:
        """
        Find invalid placeholders in text.

        Args:
            text: Template text to validate

        Returns:
            List of invalid placeholder strings
        """
        # Find all {{...}} patterns
        pattern = r'\{\{([^}]+)\}\}'
        matches = re.findall(pattern, text)

        invalid = []
        for match in matches:
            # Check if it matches the expected object.field pattern
            if not re.match(r'^\w+\.\w+$', match):
                invalid.append("{{" + match + "}}")
            elif match not in self.PLACEHOLDER_DEFINITIONS:
                invalid.append("{{" + match + "}}")

        return invalid

    def validate_template_placeholders(
        self,
        subject_template: str,
        body_template: str
    ) -> Dict[str, Any]:
        """
        Validate placeholders in template content.

        Args:
            subject_template: Subject to validate
            body_template: Body to validate

        Returns:
            {"valid": bool, "invalid_placeholders": [...]}
        """
        content = subject_template + " " + body_template
        invalid = self._find_invalid_placeholders(content)
        return {
            "valid": len(invalid) == 0,
            "invalid_placeholders": invalid
        }

    # ============================================
    # SENDING METHODS
    # ============================================

    async def send_email(
        self,
        user_id: str,
        to_email: str,
        subject: str,
        body: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        template_id: Optional[str] = None,
        draft_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send an email via Gmail.

        Args:
            user_id: User UUID
            to_email: Recipient email address
            subject: Email subject
            body: Email body (plain text)
            contact_id: Optional associated contact
            company_id: Optional associated company
            template_id: Optional template ID used
            draft_id: Optional draft message ID - if provided, updates draft to sent
                      instead of creating new record

        Returns:
            Message record (created or updated from draft)

        Raises:
            ValidationException: If Gmail not connected or invalid input
            SystemOperationException: If sending fails
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.messages_dao import messages_dao

        # Validate inputs
        if not to_email or not to_email.strip():
            raise ValidationException("Recipient email is required")

        if not subject or not subject.strip():
            raise ValidationException("Subject is required")

        if not body or not body.strip():
            raise ValidationException("Email body is required")

        # If draft_id provided, validate it exists and is a draft
        if draft_id:
            draft = await messages_dao.get_by_id_and_user(draft_id, user_id)
            if not draft:
                raise ResourceNotFoundException("Draft not found")
            if draft["status"] != "draft":
                raise ValidationException("Message is not a draft")

        # Get valid access token (handles refresh)
        access_token = await self._get_valid_access_token(user_id)

        # Get sender email
        from_email = await self.get_gmail_email(user_id)
        if not from_email:
            raise ValidationException("Gmail not connected")

        # Send via Gmail API
        gmail_result = await gmail_client.send_email(
            access_token=access_token,
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=from_email
        )

        # Track Gmail API usage (fire-and-forget, non-blocking)
        await gmail_usage_tracker.track_usage(
            operation_type="send_email",
            units_used=1,
            user_id=user_id,
            resource_type="email",
            resource_id=gmail_result.get("gmail_message_id"),
            metadata={"to_email": to_email, "contact_id": contact_id}
        )

        if draft_id:
            # Update existing draft to sent status
            message = await messages_dao.mark_as_sent(
                message_id=draft_id,
                user_id=user_id,
                gmail_message_id=gmail_result["gmail_message_id"],
                gmail_thread_id=gmail_result["gmail_thread_id"]
            )
        else:
            # Create new message record
            message_data = {
                "user_id": user_id,
                "contact_id": contact_id,
                "company_id": company_id,
                "from_email": from_email,
                "to_email": to_email,
                "subject": subject,
                "body_text": body,
                "gmail_message_id": gmail_result["gmail_message_id"],
                "gmail_thread_id": gmail_result["gmail_thread_id"],
                "direction": "sent",
                "status": "sent",
                "template_id": template_id,
                "sent_at": datetime.now()
            }
            message = await messages_dao.create_message(message_data)

        app_logger.info(
            f"Email sent - user: {user_id}, to: {to_email}, "
            f"message_id: {message['id']}"
        )

        # Update contact status and trigger company tracking auto-update
        if contact_id:
            from melting.core.dao.user_relations_dao import user_relations_dao
            from melting.core.tracking_manager import tracking_manager

            await user_relations_dao.update_contact_tracking(
                user_id=user_id,
                contact_id=contact_id,
                status="outreach_sent"
            )

            if company_id:
                await tracking_manager.maybe_advance_company_status(user_id, company_id)

        return message

    async def send_draft(
        self,
        user_id: str,
        message_id: str
    ) -> Dict[str, Any]:
        """
        Send a draft message via Gmail.

        Args:
            user_id: User UUID
            message_id: Draft message UUID

        Returns:
            Sent message record

        Raises:
            ResourceNotFoundException: If draft not found
            ValidationException: If message is not a draft or Gmail not connected
        """
        from melting.core.dao.messages_dao import messages_dao

        if not message_id or not message_id.strip():
            raise ValidationException("Message ID is required")

        draft = await messages_dao.get_by_id_and_user(message_id, user_id)
        if not draft:
            raise ResourceNotFoundException("Draft not found")

        if draft["status"] != "draft":
            raise ValidationException("Message is not a draft")

        return await self.send_email(
            user_id=user_id,
            to_email=draft["to_email"],
            subject=draft["subject"],
            body=draft["body_text"],
            contact_id=draft.get("contact_id"),
            company_id=draft.get("company_id"),
            template_id=draft.get("template_id"),
            draft_id=message_id
        )

    async def send_template_email(
        self,
        user_id: str,
        contact_id: str,
        template_id: str,
        company_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send an email using a template.

        Args:
            user_id: User UUID
            contact_id: Contact UUID (required for template variables)
            template_id: Template ID to use
            company_id: Optional company UUID (will use contact's company if not provided)

        Returns:
            Created message record

        Raises:
            ValidationException: If contact has no email or Gmail not connected
            ResourceNotFoundException: If template/contact not found
        """
        from melting.core.dao.contacts_dao import contacts_dao

        # Validate contact_id
        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        # Get contact
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if not contact.get("email"):
            raise ValidationException("Contact does not have an email address")

        # Get company_id from contact if not provided
        if not company_id:
            company_id = contact.get("company_id")

        # Render template
        rendered = await self.render_template(
            template_id=template_id,
            user_id=user_id,
            contact_id=contact_id,
            company_id=company_id
        )

        # Send email
        return await self.send_email(
            user_id=user_id,
            to_email=contact["email"],
            subject=rendered["subject"],
            body=rendered["body"],
            contact_id=contact_id,
            company_id=company_id,
            template_id=template_id
        )

    # ============================================
    # MESSAGE RETRIEVAL
    # ============================================

    async def get_message(
        self,
        user_id: str,
        message_id: str
    ) -> Dict[str, Any]:
        """
        Get a message by ID.

        Args:
            user_id: User UUID (for authorization)
            message_id: Message UUID

        Returns:
            Message dict

        Raises:
            ValidationException: If message doesn't belong to user
            ResourceNotFoundException: If message not found
        """
        from melting.core.dao.messages_dao import messages_dao

        if not message_id or not message_id.strip():
            raise ValidationException("Message ID is required")

        message = await messages_dao.get_by_id(message_id)
        if not message:
            raise ResourceNotFoundException("Message not found")

        # Verify ownership
        if message["user_id"] != user_id:
            raise ResourceNotFoundException("Message not found")

        return message

    async def get_messages(
        self,
        user_id: str,
        direction: Optional[str] = None,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Get messages for a user with filters.

        Args:
            user_id: User UUID
            direction: Filter by 'sent' or 'received'
            contact_id: Filter by contact
            company_id: Filter by company
            limit: Maximum results
            offset: Pagination offset

        Returns:
            {"messages": [...], "count": N, "limit": N, "offset": N}
        """
        from melting.core.dao.messages_dao import messages_dao

        messages = await messages_dao.get_user_messages(
            user_id=user_id,
            direction=direction,
            contact_id=contact_id,
            company_id=company_id,
            limit=limit,
            offset=offset
        )

        return {
            "messages": messages,
            "count": len(messages),
            "limit": limit,
            "offset": offset
        }

    async def get_conversation(
        self,
        user_id: str,
        contact_id: str
    ) -> List[Dict[str, Any]]:
        """
        Get all messages exchanged with a contact.

        Args:
            user_id: User UUID
            contact_id: Contact UUID

        Returns:
            List of messages ordered by time
        """
        from melting.core.dao.messages_dao import messages_dao

        if not contact_id or not contact_id.strip():
            raise ValidationException("Contact ID is required")

        return await messages_dao.get_conversation_with_contact(
            user_id=user_id,
            contact_id=contact_id
        )

    # ============================================
    # REPLY DETECTION
    # ============================================

    async def check_for_replies(self, user_id: str) -> Dict[str, Any]:
        """
        Check Gmail for replies from contacts.

        Queries Gmail for incoming messages from contacts the user has
        emailed, and creates message records for any new replies.

        Args:
            user_id: User UUID

        Returns:
            {
                "new_replies": N,
                "contacts_responded": N,
                "messages": [...]
            }

        Raises:
            ValidationException: If Gmail not connected
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao

        # Get valid access token
        access_token = await self._get_valid_access_token(user_id)
        user_email = await self.get_gmail_email(user_id)

        # Get all contacts the user has emailed
        sent_messages = await messages_dao.get_user_messages(
            user_id=user_id,
            direction="sent"
        )

        # Build set of contact emails we've emailed
        contact_emails = set()
        contact_email_to_id = {}

        for msg in sent_messages:
            to_email = msg.get("to_email")
            contact_id = msg.get("contact_id")
            if to_email and contact_id:
                contact_emails.add(to_email.lower())
                contact_email_to_id[to_email.lower()] = contact_id

        if not contact_emails:
            app_logger.info(f"No outbound emails found for user {user_id}")
            return {
                "new_replies": 0,
                "contacts_responded": 0,
                "messages": []
            }

        # Build Gmail query: from any of these contacts, to me
        # Gmail query format: from:(email1 OR email2) to:me
        email_list = " OR ".join(contact_emails)
        query = f"from:({email_list}) to:{user_email}"

        app_logger.info(f"Checking for replies - user: {user_id}, contacts: {len(contact_emails)}")

        # Query Gmail for messages
        gmail_messages = await gmail_client.list_messages(
            access_token=access_token,
            query=query,
            max_results=100
        )

        # Track list_messages API call
        await gmail_usage_tracker.track_usage(
            operation_type="list_messages",
            units_used=1,
            user_id=user_id,
            resource_type="email",
            metadata={"query": query, "max_results": 100, "results_count": len(gmail_messages)}
        )

        new_replies = []
        contacts_responded = set()

        for gmail_msg_meta in gmail_messages:
            gmail_message_id = gmail_msg_meta["id"]

            # Check if we already have this message
            existing = await messages_dao.get_by_gmail_message_id(gmail_message_id)
            if existing:
                continue

            # Fetch full message content
            gmail_message = await gmail_client.get_message(
                access_token=access_token,
                message_id=gmail_message_id
            )

            # Track get_message API call
            await gmail_usage_tracker.track_usage(
                operation_type="get_message",
                units_used=1,
                user_id=user_id,
                resource_type="email",
                resource_id=gmail_message_id
            )

            # Process the incoming message
            message = await self._process_incoming_message(
                user_id=user_id,
                user_email=user_email,
                gmail_message=gmail_message,
                contact_email_to_id=contact_email_to_id
            )

            if message:
                new_replies.append(message)
                if message.get("contact_id"):
                    contacts_responded.add(message["contact_id"])

        # Update contact statuses to 'responded' and trigger company tracking
        if contacts_responded:
            from melting.core.dao.contacts_dao import contacts_dao
            from melting.core.dao.user_relations_dao import user_relations_dao
            from melting.core.tracking_manager import tracking_manager

            for contact_id in contacts_responded:
                await user_relations_dao.update_contact_tracking(
                    user_id=user_id,
                    contact_id=contact_id,
                    status="responded"
                )

                # Trigger company status auto-update
                contact = await contacts_dao.get_by_id(contact_id)
                if contact and contact.get("company_id"):
                    await tracking_manager.maybe_advance_company_status(
                        user_id, contact["company_id"]
                    )

        app_logger.info(
            f"Reply check complete - user: {user_id}, "
            f"new_replies: {len(new_replies)}, contacts_responded: {len(contacts_responded)}"
        )

        return {
            "new_replies": len(new_replies),
            "contacts_responded": len(contacts_responded),
            "messages": new_replies
        }

    async def _process_incoming_message(
        self,
        user_id: str,
        user_email: str,
        gmail_message: Dict[str, Any],
        contact_email_to_id: Dict[str, str]
    ) -> Optional[Dict[str, Any]]:
        """
        Process an incoming Gmail message and create a message record.

        Args:
            user_id: User UUID
            user_email: User's Gmail address
            gmail_message: Full Gmail message response
            contact_email_to_id: Mapping of email -> contact_id

        Returns:
            Created message record or None if processing failed
        """
        from melting.connectors.gmail_client import gmail_client
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao

        try:
            # Parse message headers
            headers = gmail_client.parse_message_headers(gmail_message)
            body = gmail_client.parse_message_body(gmail_message)

            from_email = headers["from"] if "from" in headers else ""
            # Extract email from "Name <email@example.com>" format
            if "<" in from_email and ">" in from_email:
                from_email = from_email.split("<")[1].split(">")[0]
            from_email = from_email.lower().strip()

            # Find matching contact
            contact_id = contact_email_to_id.get(from_email)

            # Get company_id from contact if available
            company_id = None
            if contact_id:
                contact = await contacts_dao.get_by_id(contact_id)
                if contact:
                    company_id = contact.get("company_id")

            # Parse received timestamp from Gmail internal date (milliseconds)
            received_at = None
            internal_date = gmail_message.get("internalDate")
            if internal_date:
                received_at = datetime.fromtimestamp(int(internal_date) / 1000)

            # Create message record
            message_data = {
                "user_id": user_id,
                "contact_id": contact_id,
                "company_id": company_id,
                "from_email": from_email,
                "to_email": user_email,
                "subject": headers["subject"] if "subject" in headers else "",
                "body_text": body,
                "gmail_message_id": gmail_message.get("id"),
                "gmail_thread_id": gmail_message.get("threadId"),
                "direction": "received",
                "status": "received",
                "received_at": received_at
            }

            message = await messages_dao.create_message(message_data)

            app_logger.info(
                f"Processed incoming message - from: {from_email}, "
                f"contact_id: {contact_id}, message_id: {message['id']}"
            )

            return message

        except Exception as e:
            app_logger.error(f"Failed to process incoming message: {e}")
            return None

    # ============================================
    # DRAFT MANAGEMENT
    # ============================================

    async def create_or_update_draft(
        self,
        user_id: str,
        company_id: str,
        contact_id: str,
        subject: str,
        body: str,
        message_type: str,
        create_new: bool = False
    ) -> Dict[str, Any]:
        """
        Create a new draft or update existing draft for a contact.

        The LLM/agent generates the email content - this method just persists it.

        Upsert logic:
        - If create_new=False and existing draft exists: update it
        - If create_new=True or no existing draft: create new

        Args:
            user_id: User UUID
            company_id: Company UUID
            contact_id: Contact UUID
            subject: Email subject (generated by LLM)
            body: Email body text (generated by LLM)
            message_type: 'cold_outreach', 'followup', or 'thank_you'
            create_new: Force create new draft even if one exists

        Returns:
            {"draft": {...}, "action": "created" | "updated"}

        Raises:
            ValidationException: If contact has no email or Gmail not connected
            ResourceNotFoundException: If contact not found
        """
        from melting.core.dao.contacts_dao import contacts_dao
        from melting.core.dao.messages_dao import messages_dao

        # Get contact to get email and to_name
        contact = await contacts_dao.get_by_id(contact_id)
        if not contact:
            raise ResourceNotFoundException("Contact not found")

        if not contact.get("email"):
            raise ValidationException("Contact does not have an email address")

        to_email = contact["email"]
        to_name = f"{contact['first_name']} {contact['last_name']}".strip()  # DB NOT NULL

        # Get sender email
        from_email = await self.get_gmail_email(user_id)
        if not from_email:
            raise ValidationException("Gmail not connected. Please connect your Gmail account first.")

        # Check for existing draft (unless create_new is True)
        existing_draft = None
        if not create_new:
            existing_draft = await messages_dao.get_draft_for_contact(
                user_id=user_id,
                company_id=company_id,
                contact_id=contact_id
            )

        if existing_draft:
            # Update existing draft
            updated = await messages_dao.update_message_with_user_check(
                message_id=existing_draft["id"],
                user_id=user_id,
                data={
                    "subject": subject,
                    "body_text": body,
                    "message_type": message_type,
                    "to_name": to_name,
                    "to_email": to_email
                }
            )

            app_logger.info(
                f"Updated draft - user: {user_id}, draft_id: {existing_draft['id']}, "
                f"contact: {contact_id}"
            )

            return {
                "draft": updated,
                "action": "updated"
            }
        else:
            # Create new draft
            draft_data = {
                "user_id": user_id,
                "company_id": company_id,
                "contact_id": contact_id,
                "from_email": from_email,
                "to_email": to_email,
                "to_name": to_name,
                "subject": subject,
                "body_text": body,
                "direction": "sent",
                "status": "draft",
                "message_type": message_type
            }

            draft = await messages_dao.create_message(draft_data)

            app_logger.info(
                f"Created draft - user: {user_id}, draft_id: {draft['id']}, "
                f"contact: {contact_id}, type: {message_type}"
            )

            return {
                "draft": draft,
                "action": "created"
            }

    async def list_messages_for_company(
        self,
        user_id: str,
        company_id: str,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        List messages for a company (for Messages tab).

        Args:
            user_id: User UUID
            company_id: Company UUID
            status: Optional filter ('draft', 'sent', 'failed')
            limit: Maximum results
            offset: Pagination offset

        Returns:
            {"messages": [...], "count": N, "limit": N, "offset": N}
        """
        from melting.core.dao.messages_dao import messages_dao

        messages = await messages_dao.list_messages_for_company(
            user_id=user_id,
            company_id=company_id,
            status=status,
            limit=limit,
            offset=offset
        )

        return {
            "messages": messages,
            "count": len(messages),
            "limit": limit,
            "offset": offset
        }

    async def update_draft(
        self,
        user_id: str,
        message_id: str,
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update a draft message.

        Args:
            user_id: User UUID
            message_id: Message UUID
            data: Fields to update (subject, body_text, to_name, etc.)

        Returns:
            Updated message dict

        Raises:
            ResourceNotFoundException: If message not found or not owned by user
            ValidationException: If message is not a draft
        """
        from melting.core.dao.messages_dao import messages_dao

        # Get message with user check
        message = await messages_dao.get_by_id_and_user(message_id, user_id)
        if not message:
            raise ResourceNotFoundException("Message not found")

        if message["status"] != "draft":
            raise ValidationException("Only draft messages can be edited")

        # Update the draft
        updated = await messages_dao.update_message_with_user_check(
            message_id=message_id,
            user_id=user_id,
            data=data
        )

        if not updated:
            raise ResourceNotFoundException("Message not found")

        app_logger.info(f"Updated draft - user: {user_id}, message_id: {message_id}")

        return updated

    async def delete_draft(
        self,
        user_id: str,
        message_id: str
    ) -> bool:
        """
        Delete a draft message.

        Args:
            user_id: User UUID
            message_id: Message UUID

        Returns:
            True if deleted

        Raises:
            ResourceNotFoundException: If message not found
            ValidationException: If message is not a draft
        """
        from melting.core.dao.messages_dao import messages_dao

        # Get message with user check
        message = await messages_dao.get_by_id_and_user(message_id, user_id)
        if not message:
            raise ResourceNotFoundException("Message not found")

        if message["status"] != "draft":
            raise ValidationException("Only draft messages can be deleted")

        deleted = await messages_dao.delete_message_with_user_check(
            message_id=message_id,
            user_id=user_id
        )

        if not deleted:
            raise ResourceNotFoundException("Message not found")

        app_logger.info(f"Deleted draft - user: {user_id}, message_id: {message_id}")

        return True


# Singleton instance
message_manager = MessageManager()
