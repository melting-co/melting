# Outreach Module

Communication workflows for email sequences, message sending, inbox monitoring, and template management.

## Architecture Overview

### Single Source of Truth: `email_messages` Table

**All messages and drafts are stored in the `email_messages` table.** This includes:
- Sent emails
- Received emails (from inbox monitoring)
- Drafts (from Studio or sequence generation)

There is no duplication - sequence enrollments hold a `draft_message_id` FK reference, not draft content.

### Clear Separation of Concerns

| Manager | Responsibility |
|---------|----------------|
| **MessageManager** | Message/draft CRUD, sending emails via Gmail |
| **SequenceManager** | Sequence CRUD, enrollment logic, moving contacts through steps |
| **SequenceExecutor** | Automated draft generation (scheduler) |

### Unified Send Endpoint

**One endpoint for sending all messages:** `POST /api/messages/{message_id}/send`

This endpoint:
- Sends the draft via Gmail
- Converts draft status to `sent`
- Automatically advances sequence enrollments (if the message is linked to one)

No separate send endpoints for Studio or sequences - everything goes through the unified message endpoint.

---

## Module Files

| File | Purpose |
|------|---------|
| `message_manager.py` | Message CRUD, email sending via Gmail, draft management |
| `template_manager.py` | Template CRUD operations, user preferences (favorites, hidden) |
| `template_renderer.py` | Variable substitution for email templates, placeholder validation |
| `inbox_monitoring.py` | Response detection - scans Gmail to find contact replies |
| `sequence_manager.py` | Sequence CRUD, enrollment management, and notification counts |
| `sequence_executor.py` | Automated draft generation + inbox scanning (scheduler, every 3h) |
| `sequence_templates.py` | Built-in sequence templates (Standard Outreach, Warm Intro, etc.) |

---

## Message Manager

Handles all message operations: CRUD, sending via Gmail, and draft management.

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

## Sequences

Multi-step outreach campaigns with automated draft generation.

**Important:** SequenceManager handles enrollment logic only - it does NOT send emails. All email sending goes through MessageManager via the unified `/api/messages/{id}/send` endpoint.

### Sequence Manager

Manages sequence CRUD and enrollment lifecycle (enroll, pause, resume, unenroll, advance).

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

When a sequence is active, the scheduler (SequenceExecutor) generates drafts for enrollments ready for their next step.

**Draft Storage:** All drafts are stored in the `email_messages` table. Enrollments hold only a `draft_message_id` FK reference - no draft content is duplicated.

**Draft Generation Flow:**
1. SequenceExecutor finds enrollments ready for next step
2. Generates personalized content via messaging agent
3. Calls `message_manager.create_draft()` to store in `email_messages`
4. Links enrollment to draft via `draft_message_id`

**Draft Review & Edit:**
```python
# Get enrollment with draft content (draft loaded from email_messages)
enrollment = await sequence_manager.get_enrollment(user_id, company_id, enrollment_id)
# enrollment["draft"] = {"id": "...", "subject": "...", "body_text": "...", "status": "draft"}
# enrollment["draft_message_id"] = the message ID

# Update draft content
await sequence_manager.update_enrollment_draft(
    user_id, company_id, enrollment_id,
    subject="Updated subject",
    body="Updated body"
)
# This calls message_manager.update_draft() under the hood
```

**Sending (via unified endpoint):**
```python
# Frontend calls: POST /api/messages/{draft_message_id}/send
# This triggers message_manager.send_draft() which:
#   1. Sends via Gmail
#   2. Updates message status to 'sent'
#   3. Calls advance_enrollment_after_external_send() to move enrollment to next step
```

**Other actions:**
```python
# Skip a step without sending (clears draft, advances enrollment)
await sequence_manager.skip_step(user_id, company_id, enrollment_id)

# Regenerate draft (creates new message draft, updates enrollment reference)
await sequence_manager.regenerate_enrollment_draft(user_id, company_id, enrollment_id)
```

**Key points:**
- Single source of truth: drafts live in `email_messages` only
- Studio and sequences share the same draft storage (one draft per user+company+contact)
- Unified send endpoint: `POST /api/messages/{id}/send`
- Enrollment advancement is automatic when sending via the unified endpoint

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

Runs every 3 hours. Before generating drafts, scans all user inboxes to detect responses:

```python
from melting.core.outreach.sequence_executor import sequence_executor

# Generate pending drafts (called by scheduler)
# 1. Scans all user inboxes for responses
# 2. Auto-pauses enrollments for contacts who responded
# 3. Generates drafts for remaining active enrollments
result = await sequence_executor.generate_pending_drafts(limit=100)
# Returns: {"generated": N, "skipped": N, "errors": N, "total_processed": N}

# Manually generate draft for specific enrollment
draft = await sequence_executor.generate_draft_for_enrollment(enrollment_id)
```

**Auto-pause behavior:** When a contact responds (detected by inbox monitoring), their enrollment is marked `RESPONDED` and any pending draft is cleared.

### Sequence Notifications

Badge counts for UI (methods on sequence_manager):

```python
from melting.core.outreach.sequence_manager import sequence_manager

# Get notification counts
counts = await sequence_manager.get_notification_counts(user_id)
# Returns: {"pending_drafts": N}

# Get counts grouped by company
by_company = await sequence_manager.get_notification_counts_by_company(user_id)
# Returns: {"company-uuid": {"pending_drafts": N, "total": N}, ...}

# Get pending drafts summary grouped by company
summary = await sequence_manager.get_pending_drafts_summary(user_id)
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

Detects responses from contacts by scanning Gmail. Called by sequence_executor before generating drafts.

### `scan_user_inbox()` - Single User Scan

```python
from melting.core.outreach.inbox_monitoring import inbox_monitoring

result = await inbox_monitoring.scan_user_inbox(user_id)
# Returns: {"responses_detected": N}
```

**Algorithm:**
1. Get active/draft_pending enrollments for the user (from `sequence_enrollments`)
2. Get sent messages with `gmail_thread_id` for those contacts
3. Search Gmail inbox for responses in those threads (last 4 hours)
4. For each response:
   - Check `gmail_message_id` to avoid duplicates
   - Create received message record
   - Mark enrollment as `RESPONDED` via `sequence_manager.mark_enrollment_responded()`

**Note:** Inbox monitoring is integrated into the sequence executor scheduler (every 3 hours). It no longer runs as a separate daily job.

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
    template_manager,
    template_renderer,
)
from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.outreach.sequence_manager import sequence_manager
from melting.core.outreach.sequence_executor import sequence_executor
```
