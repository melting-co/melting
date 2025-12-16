# Outreach Module

Communication workflows for email sending, inbox monitoring, and template rendering.

## Module Overview

The outreach module handles all email communication:

| File | Purpose |
|------|---------|
| `email_service.py` | Email sending, draft management, contact/company status updates |
| `inbox_monitoring.py` | Daily inbox scans to detect responses and identify follow-ups |
| `template_renderer.py` | Variable substitution for email templates |

## Email Service

### `send_email()` - Main Entry Point

```python
from melting.core.outreach import email_service

message = await email_service.send_email(
    user_id="...",
    to_email="jane@company.com",
    subject="Quick question",
    body="Hello...",
    contact_id="...",           # Optional: links message to contact
    company_id="...",           # Optional: links message to company
    template_id="...",          # Optional: tracks which template was used
    draft_id="...",             # Optional: converts existing draft to sent
    gmail_thread_id="...",      # Optional: sends as reply in existing thread
    received_message_id="..."   # Optional: marks original message as handled
)
```

**What it does:**
1. Validates inputs and Gmail connection
2. Sends via Gmail API (uses `gmail_thread_id` for threading)
3. Creates message record (or updates draft if `draft_id` provided)
4. Marks received message as `handled` (if `received_message_id` provided)
5. Updates contact status via `contact_pipeline.record_outreach()`
6. Triggers company pipeline advancement

### Threading Support

Pass `gmail_thread_id` to send replies in an existing Gmail thread:

```python
# Reply to a received message
await email_service.send_email(
    user_id=user_id,
    to_email=contact_email,
    subject="Re: Original subject",
    body="Thanks for your reply...",
    gmail_thread_id=original_message["gmail_thread_id"],  # Same thread
    received_message_id=original_message["id"]            # Marks as handled
)
```

### Reply Flow

When replying to a received message:
1. Pass `gmail_thread_id` - ensures reply appears in same Gmail conversation
2. Pass `received_message_id` - marks the original as `handled=True`
3. Handled messages are excluded from the "Received" tab in the UI

### Draft Management

```python
# Create or update draft (upsert)
result = await email_service.create_or_update_draft(
    user_id="...",
    company_id="...",
    contact_id="...",
    subject="Subject",
    body="Body text",
    message_type="cold_outreach",  # or "followup", "thank_you"
    create_new=False               # True to force new draft
)
# Returns: {"draft": {...}, "action": "created" | "updated"}

# Update existing draft
await email_service.update_draft(user_id, message_id, {"subject": "New subject"})

# Delete draft
await email_service.delete_draft(user_id, message_id)
```

## Inbox Monitoring

Detects responses from contacts and produces daily reports.

### `scan_user_inbox()` - Single User Scan

```python
from melting.core.outreach.inbox_monitoring import inbox_monitoring

report = await inbox_monitoring.scan_user_inbox(user_id)
# Returns:
# {
#     "user_id": "...",
#     "scan_date": "2025-01-15",
#     "respondents": [...],      # Contacts who replied
#     "need_follow_ups": [...],  # Contacts needing follow-up
#     "dead_leads": [...]        # Contacts marked as dead_lead
# }
```

**Algorithm:**
1. Get contacts to monitor (`waiting_for_response` + `needs_reply`)
2. Get sent messages with `gmail_thread_id` for those contacts
3. Search Gmail inbox for responses in those threads (last 24h)
4. For each response:
   - Check `gmail_message_id` to avoid duplicates (not thread_id - allows multiple responses per thread)
   - Create received message record
   - Update contact status via `mark_responded()` → sets to `needs_reply`
   - Reset follow-up count (contact is engaged)
5. Identify contacts needing follow-up (3+ business days since `last_activity_date`)
6. Mark dead leads (3 follow-ups with no response while in `waiting_for_response`)

### Contact Categories for Monitoring

| Category | Status | Description |
|----------|--------|-------------|
| Waiting | `waiting_for_response` | User sent, awaiting contact's reply |
| Needs Reply | `needs_reply` | Contact replied, user should respond |

**Note:** `researching` contacts are not monitored (no outreach yet). `dead_lead` contacts are excluded from monitoring.

### `run_daily_inbox_scan()` - Batch Job

```python
# Called by scheduler at 7 AM daily
summary = await inbox_monitoring.run_daily_inbox_scan()
# Scans all users with Gmail connected
# Creates notification for each user with activity
```

### Daily Outreach Report Notification

When the scan completes with activity, a notification is created:

```python
{
    "type": "daily_outreach_report",
    "title": "Daily Outreach Report",
    "message": "3 response(s), 4 need follow-up, 2 marked inactive",
    "metadata": {
        "scan_date": "2025-01-15",
        "respondents": [
            {
                "contact_id": "...",
                "contact_name": "Jane Smith",
                "company_name": "Acme Corp",
                "new_status": "needs_reply",
                "message_preview": "Thanks for reaching out..."
            }
        ],
        "need_follow_ups": [
            {
                "contact_id": "...",
                "contact_name": "John Doe",
                "company_name": "TechCo",
                "days_since_activity": 5,
                "followup_count": 1,
                "last_activity_date": "2025-01-10"
            }
        ],
        "dead_leads": [
            {
                "contact_id": "...",
                "contact_name": "Bob Wilson",
                "company_name": "StartupXYZ",
                "followup_count": 3,
                "marked_dead_lead_date": "2025-01-15"
            }
        ]
    }
}
```

**Frontend Integration:**
- Dashboard fetches reports via `GET /api/notifications/daily-outreach-reports?days=7`
- `OutreachReportWidget` displays the three categories with expandable contact lists
- Clicking a contact navigates to the company page (planned feature)

### Deduplication

Uses `gmail_message_id` (unique per message) instead of `gmail_thread_id` to:
- Allow multiple responses in the same thread to be recorded
- Prevent duplicate records of the same message

## Template Renderer

### Variable Substitution

```python
from melting.core.outreach import template_renderer

rendered = await template_renderer.render_template(
    template_id="...",
    user_id="...",
    contact_id="...",   # For contact.* variables
    company_id="..."    # For company.* variables
)
# Returns: {"subject": "...", "body": "...", "template_id": "..."}
```

### Available Variables

| Variable | Description | Sample |
|----------|-------------|--------|
| `{{user.name}}` | User's name | Alex Johnson |
| `{{user.email}}` | User's email | alex@example.com |
| `{{contact.first_name}}` | Contact's first name | Jane |
| `{{contact.last_name}}` | Contact's last name | Smith |
| `{{contact.name}}` | Contact's full name | Jane Smith |
| `{{contact.title}}` | Job title | Engineering Manager |
| `{{company.name}}` | Company name | Acme Corp |
| `{{company.website}}` | Company website | https://acme.com |
| `{{company.industry}}` | Industry | Technology |
| `{{job.title}}` | Job title | Senior Software Engineer |

### Preview

```python
preview = await template_renderer.preview_template_content(
    user_id="...",
    subject_template="Hi {{contact.first_name}}",
    body_template="I noticed {{company.name}} is hiring...",
    contact_id="...",        # Optional: use real data
    use_sample_data=True     # Or use sample values
)
```

### Validation

```python
result = template_renderer.validate_template_placeholders(
    subject_template="Hi {{contact.first_name}}",
    body_template="Unknown: {{invalid.var}}"
)
# Returns: {"valid": False, "invalid_placeholders": ["{{invalid.var}}"]}
```

## Message Model

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `direction` | `sent` \| `received` | Message direction |
| `status` | `draft` \| `sent` \| `failed` | Message status |
| `handled` | `boolean` | For received messages: true when user has replied |
| `gmail_message_id` | `string` | Unique Gmail message ID |
| `gmail_thread_id` | `string` | Gmail thread ID (same for all messages in thread) |

### Key DAO Methods

```python
from melting.core.dao.messages_dao import messages_dao

# Check if specific message already recorded
exists = await messages_dao.has_received_message_by_gmail_id(user_id, gmail_message_id)

# Mark received message as handled (after reply)
await messages_dao.mark_as_handled(message_id, user_id)

# List messages excluding handled received
messages = await messages_dao.list_messages_for_company(
    user_id, company_id,
    exclude_handled_received=True  # Default
)
```

## Contact Status Flow

Simplified 4-state model with clear semantics about "whose turn" it is:

```
researching
     │
     │ (user sends outreach)
     ▼
waiting_for_response ◄────────────┐
     │                            │
     │ (contact replies)          │ (user replies/follows up)
     ▼                            │
needs_reply ──────────────────────┘
     │
     │ (3 follow-ups, no response while in waiting_for_response)
     ▼
dead_lead
```

**Statuses:**
- `researching` - Pre-outreach, user hasn't contacted yet
- `waiting_for_response` - User sent, waiting for contact to reply
- `needs_reply` - Contact replied, user should respond
- `dead_lead` - Max follow-ups reached with no response

**The back-and-forth pattern:**
1. User sends first email: `researching` → `waiting_for_response`
2. Contact replies: `waiting_for_response` → `needs_reply`
3. User replies back: `needs_reply` → `waiting_for_response`
4. Contact replies again: `waiting_for_response` → `needs_reply`
5. (repeat 3-4 for ongoing conversation)

### Status Transitions

| Action | From Status | To Status |
|--------|-------------|-----------|
| `record_outreach()` | any | `waiting_for_response` |
| `mark_responded()` | any | `needs_reply` |
| `mark_dead_lead()` | `waiting_for_response` | `dead_lead` |

### Date Tracking

Single `last_activity_date` field updated when:
- User sends (via `record_outreach()`)
- Contact replies (via `mark_responded()`)

### Follow-up Logic

| Status | Condition | Action |
|--------|-----------|--------|
| `waiting_for_response` | 3+ business days since activity | Flag for follow-up |
| `needs_reply` | 3+ business days since activity | Flag for user to reply |
| `waiting_for_response` | 3 follow-ups + threshold days | Mark as `dead_lead` |

**Note:** Only `waiting_for_response` can become `dead_lead`. If contact replied (`needs_reply`), they're not a dead lead.

### Thresholds

```python
FOLLOWUP_THRESHOLD_BUSINESS_DAYS = 3  # Days before flagging
MAX_FOLLOWUP_ATTEMPTS = 3             # Follow-ups before dead_lead
```

## Singletons

All services are instantiated as singletons:

```python
from melting.core.outreach import email_service, template_renderer
from melting.core.outreach.inbox_monitoring import inbox_monitoring
```
