"""Template rendering - variable substitution, validation, preview"""

import re
from typing import Any, Dict, List, Optional

from melting.core.exceptions import ResourceNotFoundException


class TemplateRenderer:
    """Handles template rendering with variable substitution.

    Contains:
    - Template rendering with variable substitution
    - Preview with sample or real data
    - Placeholder validation

    Does NOT contain:
    - Template CRUD (see repositories/templates.py)
    - Email sending (see outreach/email_service.py)
    """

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
        subject = self._substitute_variables(template.subject_template, variables)
        body = self._substitute_variables(template.body_template, variables)

        return {
            "subject": subject,
            "body": body,
            "template_id": template_id
        }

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

    def build_variables_from_data(
        self,
        user: Optional[Any] = None,
        user_context: Optional[Dict[str, Any]] = None,
        contact: Optional[Dict[str, Any]] = None,
        company: Optional[Any] = None,
        job: Optional[Dict[str, Any]] = None,
        include_underscore_notation: bool = False,
    ) -> Dict[str, Any]:
        """
        Build template variables from pre-fetched data. No I/O.

        Args:
            user: User object with username, email
            user_context: Dict with first_name, last_name, gmail_email
            contact: Contact dict
            company: Company object
            job: Job dict
            include_underscore_notation: If True, also include underscore-style
                keys (e.g., contact_first_name) for sequence templates

        Returns:
            Dict of variable name -> value
        """
        variables: Dict[str, Any] = {}

        # User variables
        if user:
            user_first = user_context.get("first_name") if user_context else None
            user_last = user_context.get("last_name") if user_context else None

            if user_first or user_last:
                full_name = f"{user_first or ''} {user_last or ''}".strip()
            else:
                full_name = None

            variables["user.name"] = full_name if full_name else user.username
            variables["user.email"] = user.email

            if user_context:
                if user_context.get("gmail_email"):
                    variables["user.gmail_email"] = user_context["gmail_email"]

            # Underscore notation for sequences
            if include_underscore_notation:
                variables["user_first_name"] = user_first if user_first else user.username
                variables["user_last_name"] = user_last if user_last else ""

        # Contact variables
        if contact:
            first_name = contact.get("first_name") or ""
            last_name = contact.get("last_name") or ""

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

            # Underscore notation for sequences
            if include_underscore_notation:
                variables["contact_first_name"] = first_name
                variables["contact_last_name"] = last_name
                variables["contact_title"] = contact.get("title") or ""
                variables["contact_email"] = contact.get("email") or ""

        # Company variables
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
                desc = company.description
                if len(desc) > 200:
                    desc = desc[:197] + "..."
                variables["company.description"] = desc

            # Underscore notation for sequences
            if include_underscore_notation:
                variables["company_name"] = company.name

        # Job variables
        if job:
            variables["job.title"] = job.get("title") or ""
            if job.get("location"):
                variables["job.location"] = job["location"]
            if job.get("seniority_level"):
                variables["job.seniority"] = job["seniority_level"]
            if job.get("employment_type"):
                variables["job.type"] = job["employment_type"]

        return variables

    async def _build_template_variables(
        self,
        user_id: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None
    ) -> Dict[str, str]:
        """
        Fetch data and build variables dict.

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

        # Fetch user (required)
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException(f"User not found: {user_id}")
        user_context = await users_dao.get_user_context(user_id)

        # Fetch contact if provided
        contact = None
        if contact_id:
            contact = await contacts_dao.get_by_id(contact_id)
            # Derive company_id from contact if not provided
            if not company_id and contact and contact.get("company_id"):
                company_id = contact["company_id"]

        # Fetch company if provided
        company = None
        if company_id:
            company = await companies_dao.get_by_id(company_id)

        # Fetch job if provided
        job = None
        if job_id:
            job = await jobs_dao.get_by_id(job_id)

        return self.build_variables_from_data(
            user=user,
            user_context=user_context,
            contact=contact,
            company=company,
            job=job,
        )

    async def render(self, template: str, variables: Dict[str, Any]) -> str:
        """
        Render a template string with variable substitution.

        This is a simple async wrapper for template rendering used by
        sequence executor and other components that need to render
        template strings with variables.

        Supports both {{variable.name}} and {{variable_name}} patterns.

        Args:
            template: Template string with {{variable}} placeholders
            variables: Dict of variable name -> value

        Returns:
            Rendered string with variables substituted
        """
        if not template:
            return ""

        result = template

        # First handle dot notation (e.g., {{contact.first_name}})
        result = self._substitute_variables(result, variables)

        # Also handle underscore notation (e.g., {{contact_first_name}})
        for key, value in variables.items():
            placeholder = "{{" + key + "}}"
            if value is not None:
                result = result.replace(placeholder, str(value))

        return result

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
        invalid = self.find_invalid_placeholders(content)
        return {
            "valid": len(invalid) == 0,
            "invalid_placeholders": invalid
        }

    def find_invalid_placeholders(self, text: str) -> List[str]:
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


# Singleton instance
template_renderer = TemplateRenderer()


def get_template_renderer() -> TemplateRenderer:
    """Get the template renderer singleton"""
    return template_renderer
