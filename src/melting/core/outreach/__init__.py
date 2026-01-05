# outreach/ - Communication workflows
#
# Purpose: Handle all communication-related workflows.
#
# Contains:
# - OutreachManager: Contact tracking, enrichment, inbox monitoring
# - TemplateManager: Template CRUD operations
# - EmailService: Email sending with side effects
# - TemplateRenderer: Template rendering (templates + variables -> rendered message)
# - SequenceManager: Sequence CRUD and enrollment management
#   Import directly: from melting.core.outreach.sequence_manager import sequence_manager

from melting.core.outreach.email_service import (
    EmailService,
    email_service,
    get_email_service,
)
from melting.core.outreach.outreach_manager import (
    OutreachManager,
    get_outreach_manager,
    outreach_manager,
)
from melting.core.outreach.template_manager import (
    TemplateManager,
    get_template_manager,
    template_manager,
)
from melting.core.outreach.template_renderer import (
    TemplateRenderer,
    get_template_renderer,
    template_renderer,
)

__all__ = [
    # Outreach Manager (contact tracking, enrichment, inbox monitoring)
    "OutreachManager",
    "outreach_manager",
    "get_outreach_manager",
    # Template Manager (template CRUD)
    "TemplateManager",
    "template_manager",
    "get_template_manager",
    # Email Service
    "EmailService",
    "email_service",
    "get_email_service",
    # Template Renderer
    "TemplateRenderer",
    "template_renderer",
    "get_template_renderer",
]
