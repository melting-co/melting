# Domain Models

Consolidated model architecture organized by purpose.

## File Structure

| File | Purpose |
|------|---------|
| `entities.py` | Database entity models (User, Company, Job, Contact, etc.) + composite joined models |
| `enums.py` | All enums (JobTrackingStatus, TaskType, etc.) and validation sets |
| `schemas.py` | JSONB structures, nested helpers, manager response schemas |
| `mcp_responses.py` | MCP tool response models (slim views for agent visibility) |
| `api_requests.py` | REST API request models (LoginRequest, TrackJobRequest, etc.) |
| `utils.py` | Shared utilities (convert_uuid, jsonb_to_dict) |
| `common.py` | AsyncOperationStatus, WebhookProcessingResult |

## Model Categories

### Entity Models (`entities.py`)
Database row representations. Used by DAOs and returned by managers.

```python
from melting.core.models.entities import (
    User, Company, Job, Contact,
    JobTracking, ContactTracking, CompanyTracking,
    Sequence, OutreachMessage, Interview, Task,
    # Composite models (joined data)
    FullTrackedJob, TrackedContactWithDetails, TrackedCompanyWithStats,
)
```

### Enums (`enums.py`)
Status and type enumerations, plus validation sets.

```python
from melting.core.models.enums import (
    JobTrackingStatus, ContactTemperature, CompanyInterestLevel,
    TaskType, TaskStatus, TaskPriority,
    INTERVIEW_TYPES, VALID_SENIORITY_LEVELS,
)
```

### Schema Models (`schemas.py`)
JSONB field structures, nested helpers, and manager response types.

```python
from melting.core.models.schemas import (
    # JSONB schemas
    ApplicationDraft, JobDetailsExtraction, SalaryInfo,
    # Nested helpers
    JobTrackingDetails, JobCompanyInfo, ContactTrackingInfo,
    # Manager responses
    TrackedJobsResponse, TrackedContactsResponse, PursuitStatus,
    Conversation, OutreachInbox, InterviewResponse,
)
```

### MCP Response Models (`mcp_responses.py`)
Slim response models for MCP tools. Hide internal fields from the agent.

```python
from melting.core.models.mcp_responses import (
    # Job responses
    JobSummary, JobDetail, JobTrackingResult, JobListResult,
    # Contact responses
    ContactSummary, ContactDetail, ContactTrackingResult,
    # Company responses
    CompanySummary, CompanyDetail, CompanyTrackingResult, PursuitSummary,
)
```

### API Request Models (`api_requests.py`)
REST API request bodies. Routes become pure routing logic.

```python
from melting.core.models.api_requests import (
    LoginRequest, RegisterRequest, ChangePasswordRequest,
    TrackJobRequest, UpdateJobStatusRequest,
    TrackContactRequest, EnrollContactRequest,
)
```

## Architecture

```
DAOs          → return entities (Job, JobTracking, etc.)
Managers      → return entities (not response wrappers)
MCP Tools     → transform entities to MCP responses via from_* methods
Routes        → use api_requests for input, return JSON dicts
```

## Common Patterns

### UUID Conversion
Entity models use field validators to convert UUIDs:

```python
@field_validator('id', 'company_id', mode='before')
@classmethod
def convert_uuids(cls, v):
    return convert_uuid(v)
```

### Factory Methods
Response models provide factory methods:

```python
# From entity
JobTrackingResult.from_tracking(tracking, message="Job tracked")

# From joined query row
TrackedCompanyWithStats.from_row(row)

# From external API
CompanySearchResult.from_apollo_dict(data)
```

### JSONB Parsing
Models with JSONB fields parse automatically:

```python
@field_validator('enrichment', mode='before')
@classmethod
def parse_enrichment(cls, v):
    if v is None:
        return None
    return jsonb_to_dict(v) if v else None
```

## Import Examples

```python
# DAOs import entity models
from melting.core.models.entities import Job, JobTracking, Company

# Managers import entities + schemas
from melting.core.models.entities import JobTracking, FullTrackedJob
from melting.core.models.schemas import TrackedJobsResponse

# MCP tools import mcp_responses
from melting.core.models.mcp_responses import JobSummary, JobTrackingResult

# Routes import api_requests
from melting.core.models.api_requests import TrackJobRequest, UpdateJobStatusRequest
```
