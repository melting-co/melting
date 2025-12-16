# pipeline/ - User relationship state (CRM)
#
# Purpose: Manage the user's personal relationship with entities. This is the
# CRM core - tracking status, priorities, and progression through the job
# search funnel.
#
# Contains:
# - Pipeline status management (state machine)
# - Priority and notes
# - Status timestamps
# - Auto-advancement rules
# - Follow-up scheduling
#
# Key insight: An entity (Company, Job, Contact) exists independently.
# A user's *tracking* of that entity is their personal state.

from melting.core.pipeline.company_pipeline import company_pipeline
from melting.core.pipeline.contact_pipeline import contact_pipeline
from melting.core.pipeline.job_pipeline import job_pipeline

__all__ = [
    "job_pipeline",
    "company_pipeline",
    "contact_pipeline",
]
