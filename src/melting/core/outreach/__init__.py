# outreach/ - Communication workflows
#
# Purpose: Handle all communication-related workflows.
#
# Contains:
# - MessageManager: Message CRUD, sending via Gmail, drafts
# - ContactLifecycleManager: Basic contact tracking (track/untrack, last_response_at)
# - TemplateManager: Template CRUD operations
# - TemplateRenderer: Template rendering (templates + variables -> rendered message)
# - SequenceManager: Sequence CRUD, enrollment management, and notification counts
#   Import directly: from melting.core.outreach.sequence_manager import sequence_manager
# - SequenceExecutor: Automated draft generation for sequences
#   Import directly: from melting.core.outreach.sequence_executor import sequence_executor
# - InboxMonitoringService: Gmail inbox scanning for replies
#   Import directly: from melting.core.outreach.inbox_monitoring import inbox_monitoring

from melting.core.outreach.contact_lifecycle_manager import (
    ContactLifecycleManager,
    contact_lifecycle_manager,
    get_contact_lifecycle_manager,
)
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
    # Contact Lifecycle (outreach status tracking)
    "ContactLifecycleManager",
    "contact_lifecycle_manager",
    "get_contact_lifecycle_manager",
    # Template Manager (template CRUD)
    "TemplateManager",
    "template_manager",
    "get_template_manager",
    # Template Renderer
    "TemplateRenderer",
    "template_renderer",
    "get_template_renderer",
]
