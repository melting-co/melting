# outreach/ - Communication workflows
#
# Purpose: Handle all communication-related workflows.
#
# Contains:
# - MessageManager: Message CRUD, sending via Gmail, drafts
# - TemplateManager: Template CRUD operations
# - TemplateRenderer: Template rendering (templates + variables -> rendered message)
# - SequenceManager: Sequence CRUD, enrollment management, draft generation, default templates
#   Import directly: from melting.core.outreach.sequence_manager import sequence_manager
# - InboxMonitoringService: Gmail inbox scanning for replies
#   Import directly: from melting.core.outreach.inbox_monitoring import inbox_monitoring
#
# Scheduling:
# - run_sequence_processing() is in tasks/scheduler.py (inbox scan + enrollment processing)
#   Runs every 3 hours

from melting.core.outreach.message_manager import (
    MessageManager,
    get_message_manager,
    message_manager,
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
    # Message Manager (message CRUD, sending via Gmail, drafts)
    "MessageManager",
    "message_manager",
    "get_message_manager",
    # Template Manager (template CRUD)
    "TemplateManager",
    "template_manager",
    "get_template_manager",
    # Template Renderer
    "TemplateRenderer",
    "template_renderer",
    "get_template_renderer",
]
