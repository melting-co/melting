# API Reference

## Router Prefixes

Defined in `src/melting/api/servers/main.py`:

| Router | Prefix | Description |
|--------|--------|-------------|
| auth | `/api/auth` | Login, logout, registration |
| users | `/api/users` | User profile, settings |
| admin | `/api/admin` | User management, platform stats |
| companies | `/api/companies` | Company search, enrichment |
| tracking_companies | `/api/tracking/companies` | User's tracked companies |
| tracking_jobs | `/api/tracking/jobs` | User's tracked jobs |
| tracking_contacts | `/api/tracking/contacts` | User's tracked contacts |
| tracking_interviews | `/api/tracking/interviews` | Interview scheduling |
| signals | `/api/signals` | Company signals (funding, hiring, news) |
| prompts | `/api/prompts` | Prompt retrieval |
| skills | `/api/skills` | Skills autocomplete |
| tasks | `/api/tasks` | User task management |
| sequences | `/api/sequences` | Outreach sequences, enrollments |
| outreach | `/api/outreach` | Templates, messages, drafts |
| gmail | `/api/gmail` | Gmail OAuth, sync |
| mcp_oauth (well-known) | `/.well-known` | OAuth discovery endpoints |
| mcp_oauth (oauth) | `/api/mcp` | MCP OAuth 2.1 flow |
| agents | `/api/agents` | Agent runs, SSE stream |
| chat | `/api/chat/sessions` | Chat sessions, messages |
| internal | `/api/internal` | Scraper webhooks |
| extension WebSocket | `/api/extension/ws` | Chrome extension real-time |
| frontend | `/` (catch-all) | Static file serving |

Full path = `main.py prefix` + `route path`

## Response Handler

All endpoints use the `@handle_exceptions` decorator for consistent error handling.

### Usage

```python
from melting.api.response_handler import handle_exceptions, ResponseHandler

@router.get("/{company_id}")
@handle_exceptions
async def get_company(company_id: str, user_id: str = Depends(get_current_user_id)):
    company = await company_manager.get_company(company_id)
    return ResponseHandler.success(company)
```

### Exception → HTTP Mapping

| Exception | HTTP Status | Response |
|-----------|-------------|----------|
| `ValidationException` | 400 | `{"error": "Validation Error", "message": "..."}` |
| `AuthenticationException` | 401 | `{"error": "Authentication Error", "message": "..."}` |
| `AuthorizationException` | 403 | `{"error": "Authorization Error", "message": "..."}` |
| `ResourceNotFoundException` | 404 | `{"error": "Resource Not Found", "message": "..."}` |
| `RateLimitException` | 429 | `{"error": "Rate Limit Exceeded", "message": "...", "retry_after": N}` |
| `ExternalServiceAuthException` | 400 | `{"error_code": "gmail_reauth_required", ...}` |
| `SystemOperationException` | 500 | `{"error": "Internal server error", "message": "..."}` |
| `SystemConfigurationException` | 500 | `{"error": "Internal server error", "message": "..."}` |
| `DataIntegrityException` | 500 | `{"error": "Internal server error", "message": "..."}` |
| Other exceptions | 500 | `{"error": "...", "message": "Internal server error"}` |

### Response Format

```python
# Success response
return ResponseHandler.success(data, "Optional message")
# → {"status": "success", "message": "...", "data": {...}}

# Error (raised automatically via @handle_exceptions)
raise ValidationException("Invalid company ID")
# → HTTP 400: {"error": "Validation Error", "message": "Invalid company ID"}
```

### Key Rule

**Let exceptions bubble up.** Don't catch and convert them manually - the decorator handles it:

```python
# WRONG - don't catch exceptions
@handle_exceptions
async def get_company(company_id: str):
    try:
        return await company_manager.get_company(company_id)
    except ResourceNotFoundException:
        return {"status": "error", "message": "Not found"}  # DON'T DO THIS

# CORRECT - let decorator handle it
@handle_exceptions
async def get_company(company_id: str):
    return ResponseHandler.success(await company_manager.get_company(company_id))
```

## Rate Limiting

Global rate limiting via `GlobalRateLimitMiddleware` in `infra/rate_limiter.py`.

### How It Works

- **In-memory** per-minute sliding window
- **Path-based rules** - different limits for different endpoints
- **User tracking** - authenticated users get 2x the limit
- **IP fallback** - unauthenticated requests tracked by IP

### Rate Limit Rules (per minute)

| Endpoint Pattern | Unauth | Auth | Reason |
|------------------|--------|------|--------|
| `/api/auth/login` | 3 | 5 | Prevent brute force |
| `/api/auth/register` | 3 | 5 | Prevent spam |
| `/api/auth/forgot-password` | 3 | 5 | Prevent email enumeration |
| `/api/auth/reset-password` | 3 | 5 | Prevent token brute-force |
| `/api/auth/logout` | 10 | 20 | Standard |
| `/api/auth/session` | 120 | 240 | High for UI polling |
| `/api/admin/applications` | 3 | 60 | Spam prevention (unauth) |
| `/api/contacts/search` | 5 | 10 | Apollo API credits |
| `/api/contacts/enrich` | 3 | 5 | Apollo API credits |
| `/api/companies/.*/scrape` | 3 | 5 | Expensive scraping |
| `/api/companies/discover` | 5 | 10 | Expensive discovery |
| `/api/companies/.*/find-jobs` | 5 | 10 | External API calls |
| `/api/companies/.*/find-contacts` | 5 | 10 | External API calls |
| `/api/jobs/search` | 30 | 60 | Moderate usage |
| `/api/jobs/.*` | 60 | 120 | General job ops |
| `/api/companies/.*` | 60 | 120 | General company ops |
| `/api/.*` (default) | 100 | 200 | Default catch-all |

### Response Headers

All responses include rate limit headers:

```
X-RateLimit-Limit: 60        # Max requests per minute
X-RateLimit-Remaining: 45    # Requests remaining
X-RateLimit-Reset: 1707980400  # Unix timestamp when limit resets
```

### Rate Limit Exceeded (429)

```json
{
  "detail": {
    "error": "Rate limit exceeded: 60 requests per minute allowed",
    "code": "RATE_LIMIT_EXCEEDED",
    "retry_after": 35
  }
}
```

With header: `Retry-After: 35`

### Exempt Paths

No rate limiting on:
- `/health`
- `/assets/*`, `/static/*`
- `/docs`, `/openapi.json`

### Disable for Tests

Set `DISABLE_RATE_LIMIT=true` in environment.

## Authentication

All authenticated endpoints require JWT token:

```
Authorization: Bearer <jwt_token>
```

Use `Depends(get_current_user_id)` in routes.

## Key Endpoints

### Auth

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/login` | Login, returns JWT |
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/logout` | Logout |
| GET | `/api/auth/session` | Validate session |

### Companies

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/companies/search` | Search companies |
| GET | `/api/companies/{id}` | Get company details |
| POST | `/api/companies` | Create company (by domain) |
| GET | `/api/companies/{id}/jobs` | Get company jobs |
| GET | `/api/companies/{id}/contacts` | Get company contacts |

### Tracking - Jobs

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/tracking/jobs` | List tracked jobs |
| GET | `/api/tracking/jobs/cover-letters` | List all cover letters (paginated) |
| GET | `/api/tracking/jobs/tailored-resumes` | List all tailored resumes (paginated) |
| GET | `/api/tracking/jobs/{id}` | Get tracked job |
| GET | `/api/tracking/jobs/{id}/snapshot` | Application snapshot (fields, documents) |
| GET | `/api/tracking/jobs/{id}/documents/resume` | Download tailored resume PDF |
| GET | `/api/tracking/jobs/{id}/documents/cover-letter` | Download cover letter PDF |
| POST | `/api/tracking/jobs` | Track a job |
| PATCH | `/api/tracking/jobs/{id}` | Update status/notes |
| DELETE | `/api/tracking/jobs/{id}` | Untrack job |

### Tracking - Companies

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/tracking/companies` | List tracked companies |
| POST | `/api/tracking/companies` | Track company |
| PATCH | `/api/tracking/companies/{id}` | Update interest/notes |
| DELETE | `/api/tracking/companies/{id}` | Untrack company |

### Tracking - Contacts

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/tracking/contacts` | List tracked contacts (filterable) |
| POST | `/api/tracking/contacts` | Track contact |
| GET | `/api/tracking/contacts/{id}` | Get tracking record |
| PATCH | `/api/tracking/contacts/{id}` | Update notes/tags/starred |
| DELETE | `/api/tracking/contacts/{id}` | Untrack contact |
| POST | `/api/tracking/contacts/{id}/temperature` | Set temperature |
| POST | `/api/tracking/contacts/{id}/enroll` | Enroll in sequence |
| POST | `/api/tracking/contacts/{id}/unenroll` | Remove from sequence |
| POST | `/api/tracking/contacts/{id}/pause` | Pause sequence |
| POST | `/api/tracking/contacts/{id}/resume` | Resume sequence |
| POST | `/api/tracking/contacts/{id}/advance` | Advance to next step |
| POST | `/api/tracking/contacts/{id}/draft` | Save draft email |
| POST | `/api/tracking/contacts/{id}/send` | Send email (unified) |
| GET | `/api/tracking/contacts/{id}/threads` | Get draft + threads |
| POST | `/api/tracking/contacts/{id}/responded` | Mark as responded |
| GET | `/api/tracking/contacts/{id}/timeline` | Activity timeline |
| POST | `/api/tracking/contacts/{id}/activity` | Log custom activity |
| GET | `/api/tracking/contacts/drafts` | Pending drafts (filterable) |
| GET | `/api/tracking/contacts/activities` | Recent activities |
| POST | `/api/tracking/contacts/scan-inbox` | Scan Gmail for replies |

### Sequences

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/sequences/company/{id}` | Get sequence for company |
| POST | `/api/sequences/company/{id}` | Create sequence |
| PATCH | `/api/sequences/{id}` | Update sequence |
| GET | `/api/sequences/{id}/enrollments` | List enrolled contacts |

### Outreach (Templates, Drafts, Conversations)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/outreach/templates` | List templates |
| POST | `/api/outreach/templates` | Create template |
| GET | `/api/outreach/templates/{id}` | Get template |
| PATCH | `/api/outreach/templates/{id}` | Update template |
| DELETE | `/api/outreach/templates/{id}` | Delete template |
| POST | `/api/outreach/templates/{id}/preview` | Preview with variables |
| POST | `/api/outreach/templates/{id}/duplicate` | Duplicate template |
| GET | `/api/outreach/sequence-templates` | Get step template prefs |
| PUT | `/api/outreach/sequence-templates/{step}` | Set step template pref |
| GET | `/api/outreach/drafts` | List all drafts |
| GET | `/api/outreach/drafts/{id}` | Get draft |
| PATCH | `/api/outreach/drafts/{id}` | Edit draft |
| DELETE | `/api/outreach/drafts/{id}` | Delete draft |
| GET | `/api/outreach/conversations?contact_id=` | Message history (flat) |
| GET | `/api/outreach/messages/{id}` | Get single message |

### Signals

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/signals` | List company signals |
| GET | `/api/signals/pending` | Get pending signals for review |
| POST | `/api/signals/resolve` | Resolve a pending signal |

### Tasks

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/tasks` | List user tasks |
| POST | `/api/tasks` | Create task |
| GET | `/api/tasks/{id}` | Get task |
| PATCH | `/api/tasks/{id}` | Update task |
| DELETE | `/api/tasks/{id}` | Delete task |

### Agent Chat

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/chat/sessions` | Create chat session (choose model) |
| GET | `/api/chat/sessions` | List sessions (filter: status) |
| GET | `/api/chat/sessions/{id}` | Get session |
| PATCH | `/api/chat/sessions/{id}` | Update title/status |
| DELETE | `/api/chat/sessions/{id}` | Delete session |
| GET | `/api/chat/sessions/{id}/messages` | List messages in session |
| POST | `/api/chat/sessions/{id}/messages` | Send message (triggers agent run) |

### Agent Runs

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/agents/runs` | List runs (filter: status) |
| POST | `/api/agents/runs/{id}/cancel` | Cancel a running agent |
| GET | `/api/agents/stream` | SSE stream (multiplexed, all runs for user) |

### Users

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/users/me` | Get current user profile and context |
| PATCH | `/api/users/me` | Update profile fields |

**PATCH /users/me — Field Clearing Behavior:**

Uses Pydantic's `model_fields_set` to distinguish between "field not sent" (ignored) and "field explicitly set to null" (clears the value). This allows partial updates without accidentally clearing unrelated fields.

```json
// Only updates pitch, leaves everything else untouched
{"pitch": "Full-stack engineer with 5 years experience"}

// Explicitly clears gender (sets to null in DB)
{"gender": null}
```

**Demographic/Compliance Fields** (for auto-filling EEO sections on job applications):

| Field | Type | Valid Values |
|-------|------|-------------|
| `current_location` | string | Free-form (e.g., "New York, NY") |
| `gender` | string | `male`, `female`, `non_binary`, `prefer_not_to_say`, `other` |
| `race_ethnicity` | string | `hispanic_latino`, `white`, `black_african_american`, `asian`, `native_american`, `pacific_islander`, `two_or_more`, `prefer_not_to_say` |
| `veteran_status` | string | `veteran`, `not_veteran`, `prefer_not_to_say` |
| `disability_status` | string | `yes`, `no`, `prefer_not_to_say` |
| `work_authorization` | string | `us_citizen`, `permanent_resident`, `have_visa`, `require_sponsorship`, `other` |
| `requires_sponsorship` | boolean | `true` / `false` |
| `over_18` | boolean | `true` / `false` |

These are stored in the user's profile JSON and used by the MCP auto-apply tools to pre-fill application forms.

## Status Values

### Job Status

`saved` → `applied` → `interviewing` → `offer` / `rejected` / `withdrawn`

### Contact Temperature

`cold` → `warm` → `hot`

### Company Interest

`interested` | `priority` | `paused` | `not_interested`

### Message Status

`draft` → `sent` / `failed`

### Agent Run Status

`running` → `completed` / `failed` / `cancelled` / `interrupted`
`running` → `review_pending` → `running` (V1b review gate)

### Chat Session Status

`active` | `archived`

### Enrollment Status

`draft_pending` → `awaiting_response` / `paused` → `NULL` (exhausted/unenrolled/responded)

### Outreach Flow Rules

First-contact outreach **must** go through a sequence. The outreach manager enforces this:

- **`send_message` / `save_draft`**: Rejected with `ValidationException` if the contact has no active enrollment, no prior email threads, and no `external_thread_id`. Error: "First-contact outreach requires a sequence."
- **`enroll_contact`**: Rejected if the contact already received outreach from a prior sequence (`times_contacted > 0`). Error: "has already received outreach from a sequence." If enrolled but never contacted (`times_contacted == 0`), auto-unenrolls first, then re-enrolls.
- **Frontend**: "Compose New" button is disabled until the contact has sent messages and is not in an active sequence.
