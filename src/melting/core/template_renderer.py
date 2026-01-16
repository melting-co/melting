"""
Template Renderer - Variable substitution, validation, preview

Handles rendering templates with {{variable.name}} placeholders.

Usage:
    from melting.core.template_renderer import template_renderer

    # Render with real data
    result = await template_renderer.preview_template_content(
        user_id=user_id,
        subject_template="Hi {{contact.first_name}}",
        body_template="About {{company.name}}...",
        contact_id=contact_id,
        company_id=company_id,
    )

    # Get available placeholders for UI
    placeholders = template_renderer.get_available_placeholders()

    # Validate template
    result = template_renderer.validate_template_placeholders(subject, body)
"""

import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional

if TYPE_CHECKING:
    from melting.core.models.companies import Company
    from melting.core.models.contacts import Contact
    from melting.core.models.jobs import Job
    from melting.core.models.users import User


class TemplateRenderer:
    """
    Handles template rendering with variable substitution.

    Responsibilities:
    - Variable substitution ({{contact.first_name}} -> "Jane")
    - Preview with sample or real data
    - Placeholder validation
    """

    # Valid placeholder definitions with sample values
    PLACEHOLDER_DEFINITIONS = {
        # User variables
        "user.name": {
            "description": "User's full name",
            "sample": "Alex Johnson",
            "category": "user",
        },
        "user.first_name": {
            "description": "User's first name",
            "sample": "Alex",
            "category": "user",
        },
        "user.last_name": {
            "description": "User's last name",
            "sample": "Johnson",
            "category": "user",
        },
        "user.email": {
            "description": "User's email address",
            "sample": "alex@example.com",
            "category": "user",
        },
        "user.gmail_email": {
            "description": "User's connected Gmail",
            "sample": "alex.johnson@gmail.com",
            "category": "user",
        },
        "user.linkedin_url": {
            "description": "User's LinkedIn profile URL",
            "sample": "https://linkedin.com/in/alexjohnson",
            "category": "user",
        },
        # Contact variables
        "contact.first_name": {
            "description": "Contact's first name",
            "sample": "Jane",
            "category": "contact",
        },
        "contact.last_name": {
            "description": "Contact's last name",
            "sample": "Smith",
            "category": "contact",
        },
        "contact.name": {
            "description": "Contact's full name",
            "sample": "Jane Smith",
            "category": "contact",
        },
        "contact.email": {
            "description": "Contact's email",
            "sample": "jane@company.com",
            "category": "contact",
        },
        "contact.title": {
            "description": "Contact's job title",
            "sample": "Engineering Manager",
            "category": "contact",
        },
        "contact.phone": {
            "description": "Contact's phone number",
            "sample": "+1 (555) 123-4567",
            "category": "contact",
        },
        "contact.location": {
            "description": "Contact's location",
            "sample": "San Francisco, CA",
            "category": "contact",
        },
        "contact.linkedin": {
            "description": "Contact's LinkedIn URL",
            "sample": "https://linkedin.com/in/janesmith",
            "category": "contact",
        },
        # Company variables
        "company.name": {
            "description": "Company name",
            "sample": "Acme Corp",
            "category": "company",
        },
        "company.website": {
            "description": "Company website URL",
            "sample": "https://acme.com",
            "category": "company",
        },
        "company.industry": {
            "description": "Company industry",
            "sample": "Technology",
            "category": "company",
        },
        "company.size": {
            "description": "Company size",
            "sample": "500-1000 employees",
            "category": "company",
        },
        "company.location": {
            "description": "Company HQ location",
            "sample": "San Francisco, CA",
            "category": "company",
        },
        "company.description": {
            "description": "Company description (truncated)",
            "sample": "A leading technology company...",
            "category": "company",
        },
        # Job variables
        "job.title": {
            "description": "Job title",
            "sample": "Senior Software Engineer",
            "category": "job",
        },
        "job.location": {
            "description": "Job location",
            "sample": "San Francisco, CA",
            "category": "job",
        },
        "job.seniority": {
            "description": "Seniority level",
            "sample": "Senior",
            "category": "job",
        },
        "job.type": {
            "description": "Employment type",
            "sample": "Full-time",
            "category": "job",
        },
    }

    # =========================================================================
    # RENDER
    # =========================================================================

    async def render(self, template: str, variables: Dict[str, Any]) -> str:
        """
        Render a template string with variable substitution.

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

        # Handle dot notation (e.g., {{contact.first_name}})
        result = self._substitute_variables(result, variables)

        # Handle underscore notation (e.g., {{contact_first_name}})
        for key, value in variables.items():
            placeholder = "{{" + key + "}}"
            if value is not None:
                result = result.replace(placeholder, str(value))

        return result

    # =========================================================================
    # PREVIEW
    # =========================================================================

    async def preview_template_content(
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
                job_id=job_id,
            )

        subject = self._substitute_variables(subject_template, variables)
        body = self._substitute_variables(body_template, variables)

        return {"subject": subject, "body": body}

    # =========================================================================
    # BUILD VARIABLES
    # =========================================================================

    def build_variables_from_data(
        self,
        user: Optional["User"] = None,
        user_context: Optional[Dict[str, Any]] = None,
        contact: Optional["Contact"] = None,
        company: Optional["Company"] = None,
        job: Optional["Job"] = None,
        include_underscore_notation: bool = False,
    ) -> Dict[str, Any]:
        """
        Build template variables from pre-fetched data. No I/O.

        Args:
            user: User model from users_dao
            user_context: Dict with gmail_email (from users_dao.get_user_context)
            contact: Contact model from companies_dao
            company: Company model from companies_dao
            job: Job model from companies_dao
            include_underscore_notation: If True, also include underscore-style
                keys (e.g., contact_first_name) for sequence templates

        Returns:
            Dict of variable name -> value
        """
        variables: Dict[str, Any] = {}

        # User variables
        if user:
            # V2: Use first_name/last_name from User model directly
            user_first = user.first_name
            user_last = user.last_name

            if user_first or user_last:
                full_name = f"{user_first or ''} {user_last or ''}".strip()
                variables["user.name"] = full_name

            if user_first:
                variables["user.first_name"] = user_first
            if user_last:
                variables["user.last_name"] = user_last

            variables["user.email"] = user.email

            if user_context and user_context.get("gmail_email"):
                variables["user.gmail_email"] = user_context["gmail_email"]

            if user.linkedin_url:
                variables["user.linkedin_url"] = user.linkedin_url

            if include_underscore_notation:
                if user_first:
                    variables["user_first_name"] = user_first
                if user_last:
                    variables["user_last_name"] = user_last

        # Contact variables (expects Contact model from companies_dao)
        if contact:
            first_name = contact.first_name or ""
            last_name = contact.last_name or ""

            variables["contact.first_name"] = first_name
            variables["contact.last_name"] = last_name
            variables["contact.name"] = f"{first_name} {last_name}".strip()

            if contact.email:
                variables["contact.email"] = contact.email
            if contact.title:
                variables["contact.title"] = contact.title
            if contact.linkedin_url:
                variables["contact.linkedin"] = contact.linkedin_url

            if include_underscore_notation:
                variables["contact_first_name"] = first_name
                variables["contact_last_name"] = last_name
                variables["contact_title"] = contact.title or ""
                variables["contact_email"] = contact.email or ""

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

            if include_underscore_notation:
                variables["company_name"] = company.name

        # Job variables (expects Job model from companies_dao)
        if job:
            variables["job.title"] = job.title or ""
            if job.location:
                variables["job.location"] = job.location
            if job.seniority:
                variables["job.seniority"] = job.seniority
            if job.employment_type:
                variables["job.type"] = job.employment_type

        return variables

    async def _build_template_variables(
        self,
        user_id: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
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
        from melting.core.dao.users_dao import users_dao
        from melting.core.exceptions import ResourceNotFoundException

        # Fetch user (required)
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException(f"User not found: {user_id}")
        user_context = await users_dao.get_user_context(user_id)

        # Fetch contact if provided
        contact = None
        if contact_id:
            contact = await companies_dao.get_contact(contact_id)
            # Derive company_id from contact if not provided
            if not company_id and contact and contact.company_id:
                company_id = contact.company_id

        # Fetch company if provided
        company = None
        if company_id:
            company = await companies_dao.get_by_id(company_id)

        # Fetch job if provided
        job = None
        if job_id:
            job = await companies_dao.get_job(job_id)

        return self.build_variables_from_data(
            user=user,
            user_context=user_context,
            contact=contact,
            company=company,
            job=job,
        )

    # =========================================================================
    # VALIDATION
    # =========================================================================

    def get_available_placeholders(self) -> List[Dict[str, str]]:
        """
        Get list of available placeholders with descriptions and sample values.

        Returns:
            List of placeholder info dicts
        """
        return [
            {
                "key": key,
                "description": info["description"],
                "sample_value": info["sample"],
                "category": info["category"],
            }
            for key, info in self.PLACEHOLDER_DEFINITIONS.items()
        ]

    def validate_template_placeholders(
        self, subject_template: str, body_template: str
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
        return {"valid": len(invalid) == 0, "invalid_placeholders": invalid}

    def find_invalid_placeholders(self, text: str) -> List[str]:
        """
        Find invalid placeholders in text.

        Args:
            text: Template text to validate

        Returns:
            List of invalid placeholder strings
        """
        # Find all {{...}} patterns
        pattern = r"\{\{([^}]+)\}\}"
        matches = re.findall(pattern, text)

        invalid = []
        for match in matches:
            # Check if it matches the expected object.field pattern
            if not re.match(r"^\w+\.\w+$", match):
                invalid.append("{{" + match + "}}")
            elif match not in self.PLACEHOLDER_DEFINITIONS:
                invalid.append("{{" + match + "}}")

        return invalid

    # =========================================================================
    # PRIVATE HELPERS
    # =========================================================================

    def _substitute_variables(self, text: str, variables: Dict[str, str]) -> str:
        """
        Substitute {{variable.name}} placeholders in text.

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
            return self._sanitize_placeholder_value(str(value))

        # Match {{variable.name}} pattern
        return re.sub(r"\{\{(\w+\.\w+)\}\}", replace, text)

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
            char
            for char in sanitized
            if char in "\n\t" or (ord(char) >= 32 and ord(char) != 127)
        )
        return sanitized


# Singleton instance
template_renderer = TemplateRenderer()
