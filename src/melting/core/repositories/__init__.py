# repositories/ - Entity CRUD + validation layer
#
# Purpose: Validated CRUD access to domain entities. No business logic beyond
# validation and deduplication.
#
# Contains:
# - Create/read/update/delete operations
# - Input validation (required fields, formats)
# - Deduplication checks
# - Search/filter operations
#
# Does NOT contain:
# - External API calls
# - User-specific tracking state
# - Workflow orchestration

from melting.core.repositories.companies import company_repository
from melting.core.repositories.contacts import contact_repository
from melting.core.repositories.jobs import job_repository
from melting.core.repositories.messages import message_repository
from melting.core.repositories.templates import template_repository

__all__ = [
    "job_repository",
    "company_repository",
    "contact_repository",
    "message_repository",
    "template_repository",
]
