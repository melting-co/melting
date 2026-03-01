"""MCP response models for cleaner tool outputs."""

from melting.mcp_server.models.company_responses import (
    CompanyDetail,
    CompanySummary,
    CompanyTrackingResult,
    PursuitSummary,
    TrackedCompanySummary,
)
from melting.mcp_server.models.contact_responses import (
    ContactDetail,
    ContactSummary,
    ContactTrackingResult,
)
from melting.mcp_server.models.job_responses import (
    JobDetail,
    JobSummary,
    JobTrackingResult,
)
from melting.mcp_server.models.outreach_responses import (
    PendingDraftSummary,
    TemplateSummary,
    ThreadSummary,
)
from melting.mcp_server.models.sequence_responses import (
    EnrollmentResult,
    EnrollmentSummary,
    SequenceDetail,
)
from melting.mcp_server.models.user_responses import UserProfile

__all__ = [
    "ContactSummary",
    "ContactDetail",
    "ContactTrackingResult",
    "CompanySummary",
    "CompanyDetail",
    "TrackedCompanySummary",
    "CompanyTrackingResult",
    "PursuitSummary",
    "JobSummary",
    "JobDetail",
    "JobTrackingResult",
    "TemplateSummary",
    "PendingDraftSummary",
    "ThreadSummary",
    "SequenceDetail",
    "EnrollmentSummary",
    "EnrollmentResult",
    "UserProfile",
]
