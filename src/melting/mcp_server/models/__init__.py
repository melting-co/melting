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
    DraftResult,
    MessageSummary,
    PendingDraftSummary,
    SendResult,
    TemplateDetail,
    TemplateSummary,
    ThreadSummary,
)
from melting.mcp_server.models.sequence_responses import (
    EnrollmentResult,
    EnrollmentSummary,
    SequenceDetail,
)
from melting.mcp_server.models.user_responses import (
    ContactActivitySummary,
    JobActivitySummary,
    PipelineStats,
    ProfileStatusResult,
    UserProfile,
)

__all__ = [
    # Contact models
    "ContactSummary",
    "ContactDetail",
    "ContactTrackingResult",
    # Company models
    "CompanySummary",
    "CompanyDetail",
    "TrackedCompanySummary",
    "CompanyTrackingResult",
    "PursuitSummary",
    # Job models
    "JobSummary",
    "JobDetail",
    "JobTrackingResult",
    # Outreach models
    "TemplateSummary",
    "TemplateDetail",
    "MessageSummary",
    "DraftResult",
    "SendResult",
    "PendingDraftSummary",
    "ThreadSummary",
    # Sequence models
    "SequenceDetail",
    "EnrollmentSummary",
    "EnrollmentResult",
    # User models
    "UserProfile",
    "ProfileStatusResult",
    "PipelineStats",
    "JobActivitySummary",
    "ContactActivitySummary",
]
