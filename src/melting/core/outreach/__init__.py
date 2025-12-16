# outreach/ - Communication workflows
#
# Purpose: Handle all communication-related workflows.
#
# Contains:
# - Email sending with side effects
# - Template rendering (templates + variables -> rendered message)
# - Draft management
# - Message personalization
# - Follow-up scheduling logic

from melting.core.outreach.email_service import (
    EmailService,
    email_service,
    get_email_service,
)
from melting.core.outreach.template_renderer import (
    TemplateRenderer,
    template_renderer,
    get_template_renderer,
)

__all__ = [
    # Email Service
    "EmailService",
    "email_service",
    "get_email_service",
    # Template Renderer
    "TemplateRenderer",
    "template_renderer",
    "get_template_renderer",
]
