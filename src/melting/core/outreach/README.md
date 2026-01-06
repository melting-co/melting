# Outreach Module

Communication workflows for email sequences, message sending, inbox monitoring, and template management.

## Module Overview

| File | Purpose |
|------|---------|
| `message_manager.py` | Message CRUD, email sending via Gmail, draft management |
| `contact_lifecycle_manager.py` | Contact tracking + outreach status (contacted → responded → dead_lead) |
| `template_manager.py` | Template CRUD operations, user preferences (favorites, hidden) |
| `template_renderer.py` | Variable substitution for email templates, placeholder validation |
| `inbox_monitoring.py` | Daily inbox scans to detect responses and identify follow-ups |
| `sequence_manager.py` | Sequence CRUD and contact enrollment management |
| `sequence_executor.py` | Automated draft generation for sequences (scheduler) |
| `sequence_templates.py` | Built-in sequence templates (Standard Outreach, Warm Intro, etc.) |
| `sequence_notifications.py` | Badge counts and pending draft summaries for UI |

## Message Manager

Handles per-company messaging operations including sending emails and managing drafts.

### `send_message()` - Main Entry Point

```python
from melting.core.outreach import message_manager

message = await message_manager.send_message(
    user_id="...",
    contact_id="...",
    subject="Quick question",
    body="Hello...",
    company_id="...",           # Optional: uses contact's company if not provided
    template_id="...",          # Optional: tracks which template was used
    draft_id="...",             # Optional: converts existing draft to sent
    gmail_thread_id="...",      # Optional: sends as reply in existing thread
    received_message_id="..."   # Optional: marks original message as handled
)
```

**What it does:**
1. Validates contact exists and has an email
2. Gets valid Gmail credentials (refreshes if needed)
3. Sends via Gmail API (uses `gmail_thread_id` for threading)
4. Creates message record (or updates draft if `draft_id` provided)
5. Marks received message as `handled` (if `received_message_id` provided)
6. Updates contact lifecycle status via `contact_lifecycle_manager.record_outreach()`

### Draft Management

```python
# Create or update draft (upsert)
result = await message_manager.create_draft(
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
await message_manager.update_draft(user_id, message_id, {"subject": "New subject"})

# Delete draft
await message_manager.delete_draft(user_id, message_id)

# Send an existing draft
await message_manager.send_draft(user_id, message_id)
```

### Conversation & Message Queries

```python
# Get full conversation with a contact
messages = await message_manager.get_conversation(user_id, contact_id)

# Get messages for a company
result = await message_manager.list_messages_for_company(
    user_id, company_id, status="draft", limit=50, offset=0
)

# Get specific message
message = await message_manager.get_message(user_id, message_id)
```

## Contact Lifecycle

Manages the outreach status lifecycle for contacts. Distinct from tracking (which manages user relationship to contacts).

### Status Flow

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

### Status Transitions

```python
from melting.core.outreach import contact_lifecycle_manager

# Record user sent outreach/reply
await contact_lifecycle_manager.record_outreach(user_id, contact_id)
# Sets: waiting_for_response, updates last_activity_date

# Mark contact responded (contact replied)
await contact_lifecycle_manager.mark_responded(user_id, contact_id)
# Sets: needs_reply, resets followup_count

# Mark dead lead
await contact_lifecycle_manager.mark_dead_lead(user_id, contact_id)
# Sets: dead_lead
```

### Thresholds

```python
FOLLOWUP_THRESHOLD_BUSINESS_DAYS = 3  # Days before flagging
MAX_FOLLOWUP_ATTEMPTS = 3             # Follow-ups before dead_lead
```

## Sequences

Multi-step outreach campaigns with automated draft generation.

### Sequence Manager

```python
from melting.core.outreach.sequence_manager import sequence_manager

# Create a sequence for a company
sequence = await sequence_manager.create_sequence(
    user_id="...",
    company_id="...",
    request=CreateSequenceRequest(
        template_type="standard_outreach",  # or warm_introduction, post_application, reconnection
        personalization_level="light",       # full, light, or templates_only
        name="Custom Name"                   # Optional
    )
)

# Enroll contacts
result = await sequence_manager.enroll_contacts(
    user_id, company_id, contact_ids=["...", "..."]
)
# Returns: {"enrolled": [...], "already_enrolled": [...], "errors": [...]}

# Activate sequence (starts draft generation)
await sequence_manager.activate_sequence(user_id, company_id)

# Pause/delete sequence
await sequence_manager.pause_sequence(user_id, company_id)
await sequence_manager.delete_sequence(user_id, company_id)
```

### Draft Workflow

When a sequence is active, the scheduler generates drafts for enrollments ready for their next step:

```python
# Review and edit draft
await sequence_manager.update_draft(
    user_id, company_id, enrollment_id,
    subject="Updated subject",
    body="Updated body"
)

# Send the draft
result = await sequence_manager.send_draft(user_id, company_id, enrollment_id)
# Returns: {"status": "sent", "next_step": 2, "next_step_at": "...", "completed": False}

# Skip a step without sending
await sequence_manager.skip_step(user_id, company_id, enrollment_id)

# Regenerate draft
await sequence_manager.regenerate_draft(user_id, company_id, enrollment_id)
```

### Enrollment Management

```python
# Pause/resume individual enrollments
await sequence_manager.pause_enrollment(user_id, company_id, enrollment_id)
await sequence_manager.resume_enrollment(user_id, company_id, enrollment_id)

# Unenroll contact
await sequence_manager.unenroll_contact(user_id, company_id, enrollment_id)

# Get sequence with all enrollments
data = await sequence_manager.get_sequence_with_enrollments(user_id, company_id)
# Returns: {"sequence": {...}, "enrollments": [...], "stats": {...}}
```

### Sequence Templates

Four built-in templates:

| Template | Steps | Use Case |
|----------|-------|----------|
| `standard_outreach` | 3 | Cold outreach to recruiters, hiring managers |
| `warm_introduction` | 2 | Mutual connections, shared background |
| `post_application` | 3 | Follow up after job application |
| `reconnection` | 2 | Past colleagues, dormant connections |

```python
# Get available templates
templates = sequence_manager.get_available_templates()
```

### Sequence Executor (Scheduler)

Runs every 3 hours to generate drafts:

```python
from melting.core.outreach.sequence_executor import sequence_executor

# Generate pending drafts (called by scheduler)
result = await sequence_executor.generate_pending_drafts(limit=100)
# Returns: {"generated": N, "skipped": N, "errors": N, "total_processed": N}

# Manually generate draft for specific enrollment
draft = await sequence_executor.generate_draft_for_enrollment(enrollment_id)
```

### Sequence Notifications

Badge counts for UI:

```python
from melting.core.outreach.sequence_notifications import sequence_notifications_manager

# Get notification counts
counts = await sequence_notifications_manager.get_notification_counts(user_id)
# Returns: {"pending_drafts": N, "needs_reply": N}

# Get pending drafts summary grouped by company
summary = await sequence_notifications_manager.get_pending_drafts_summary(user_id)
```

## Template Manager

CRUD operations for email templates.

```python
from melting.core.outreach import template_manager

# Create template
template = await template_manager.create(
    user_id="...",
    name="My Template",
    subject_template="Hi {{contact.first_name}}",
    body_template="I noticed {{company.name}}...",
    description="Optional description",
    category="outreach",  # outreach, followup, thank_you, general
    is_admin=False,
    create_as_system=False  # True for admin to create system template
)

# List templates
result = await template_manager.list_all_for_user(
    user_id, category="outreach", favorites_only=False
)
# Returns: {"user_templates": [...], "system_templates": [...]}

# Update template
await template_manager.update(
    user_id, template_id,
    name="New Name", body_template="Updated body"
)

# Delete user template or hide system template
result = await template_manager.delete_or_hide(user_id, template_id)
# Returns: {"action": "deleted" | "hidden", "template_id": "..."}

# Duplicate template
await template_manager.duplicate(user_id, template_id, new_name="Copy of...")

# Toggle favorite
await template_manager.toggle_favorite(user_id, template_id)
```

## Template Renderer

Variable substitution and validation for templates.

### Render Template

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

### Preview Template Content

```python
preview = await template_renderer.preview_template_content(
    user_id="...",
    subject_template="Hi {{contact.first_name}}",
    body_template="I noticed {{company.name}} is hiring...",
    contact_id="...",        # Optional: use real data
    company_id="...",        # Optional: use real data
    use_sample_data=True     # Or use sample values
)
```

### Available Variables

| Variable | Description | Sample |
|----------|-------------|--------|
| `{{user.name}}` | User's name | Alex Johnson |
| `{{user.email}}` | User's email | alex@example.com |
| `{{user.gmail_email}}` | User's connected Gmail | alex@gmail.com |
| `{{contact.first_name}}` | Contact's first name | Jane |
| `{{contact.last_name}}` | Contact's last name | Smith |
| `{{contact.name}}` | Contact's full name | Jane Smith |
| `{{contact.email}}` | Contact's email | jane@company.com |
| `{{contact.title}}` | Job title | Engineering Manager |
| `{{contact.phone}}` | Phone number | +1 (555) 123-4567 |
| `{{contact.location}}` | Location | San Francisco, CA |
| `{{contact.linkedin}}` | LinkedIn URL | https://linkedin.com/in/janesmith |
| `{{company.name}}` | Company name | Acme Corp |
| `{{company.website}}` | Company website | https://acme.com |
| `{{company.industry}}` | Industry | Technology |
| `{{company.size}}` | Company size | 500-1000 employees |
| `{{company.location}}` | HQ location | San Francisco, CA |
| `{{company.description}}` | Description (truncated) | A leading technology... |
| `{{job.title}}` | Job title | Senior Software Engineer |
| `{{job.location}}` | Job location | San Francisco, CA |
| `{{job.seniority}}` | Seniority level | Senior |
| `{{job.type}}` | Employment type | Full-time |

### Validation

```python
result = template_renderer.validate_template_placeholders(
    subject_template="Hi {{contact.first_name}}",
    body_template="Unknown: {{invalid.var}}"
)
# Returns: {"valid": False, "invalid_placeholders": ["{{invalid.var}}"]}

# Get all available placeholders
placeholders = template_renderer.get_available_placeholders()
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
   - Check `gmail_message_id` to avoid duplicates
   - Create received message record
   - Update contact status to `needs_reply`
   - Reset follow-up count
5. Identify contacts needing follow-up (3+ business days since activity)
6. Mark dead leads (3 follow-ups with no response)

### `run_daily_inbox_scan()` - Batch Job

```python
# Called by scheduler daily at 7 AM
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
        "need_follow_ups": [...],
        "dead_leads": [...]
    }
}
```

## Message Model

### Fields

| Field | Type | Description |
|-------|------|-------------|
| `direction` | `sent` \| `received` | Message direction |
| `status` | `draft` \| `sent` \| `received` \| `failed` | Message status |
| `handled` | `boolean` | For received messages: true when user has replied |
| `gmail_message_id` | `string` | Unique Gmail message ID |
| `gmail_thread_id` | `string` | Gmail thread ID (same for all messages in thread) |
| `message_type` | `string` | `cold_outreach`, `followup`, `thank_you` |

## Singletons

All managers are instantiated as singletons:

```python
from melting.core.outreach import (
    message_manager,
    contact_lifecycle_manager,
    template_manager,
    template_renderer,
)
from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.outreach.sequence_manager import sequence_manager
from melting.core.outreach.sequence_executor import sequence_executor
from melting.core.outreach.sequence_notifications import sequence_notifications_manager
```
