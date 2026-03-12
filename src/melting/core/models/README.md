# Domain Models

Domain models organized by entity type. These replace the old monolithic `dao/models.py`.

## File Structure

| File | Entity Models | Response/Enum Models |
|------|---------------|---------------------|
| `users.py` | `User` | - |
| `companies.py` | `Company`, `CompanyTracking` | `CompanyInterestLevel`, `CompanySearchResult`, `CompanyTrackingResponse`, `TrackedCompaniesResponse`, `TrackedCompanyWithDetails`, `TrackedCompanyWithStats`, `PursuitStatus`, `JobStats`, `ContactStats`, `TimelineActivity`, `NewsArticle`, `ResearchReport` |
| `jobs.py` | `Job`, `JobTracking`, `JobActivity` | `JobTrackingStatus` |
| `contacts.py` | `Contact`, `ContactTracking`, `ContactActivity` | `ContactTemperature` |
| `sequences.py` | `Sequence` | `SequenceStatus`, `EnrollmentStatus` |
| `outreach.py` | `OutreachMessage`, `OutreachTemplate` | `MessageStatus`, `MessageDirection`, `MessageChannel` |
| `admin.py` | `Application` | - |
| `common.py` | - | `AsyncOperationStatus`, `WebhookProcessingResult` |

## Model Categories

### Entity Models
Database row representations. Used by DAOs to return typed results.

```python
from melting.core.models.companies import Company
from melting.core.models.jobs import Job, JobTracking
from melting.core.models.contacts import Contact
```

### Response Models
API response structures that may join/aggregate data from multiple tables.

```python
from melting.core.models.companies import (
    CompanySearchResult,      # Search results from local DB or Apollo
    TrackedCompanyWithStats,  # Company + tracking + activity counts
    PursuitStatus,            # Aggregated job/contact stats
)
```

### Enums
Status and type enumerations.

```python
from melting.core.models.jobs import JobTrackingStatus
from melting.core.models.contacts import ContactTemperature
from melting.core.models.sequences import EnrollmentStatus
```

## Common Patterns

### UUID Conversion
Each file defines a local `convert_uuid()` helper used in field validators:

```python
@field_validator('id', 'company_id', mode='before')
@classmethod
def convert_uuids(cls, v):
    return convert_uuid(v)
```

### Factory Methods
Response models provide factory methods for construction:

```python
# From a DAO model
CompanyTrackingResponse.from_tracking(tracking)

# From a joined query row dict
TrackedCompanyWithStats.from_row(row)

# From external API response
CompanySearchResult.from_apollo_dict(data)
```

### JSONB Parsing
Models with JSONB fields use `jsonb_to_dict` from utils:

```python
from melting.core.utils.jsonb_utils import jsonb_to_dict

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
from melting.core.models.companies import Company, CompanyTracking
from melting.core.models.jobs import Job, JobTracking, JobActivity

# Managers import both entity and response models
from melting.core.models.companies import (
    Company,
    CompanySearchResult,
    TrackedCompanyWithStats,
)

# Routes typically use response models
from melting.core.models.companies import CompanyTrackingResponse
from melting.core.models.common import AsyncOperationStatus
```
