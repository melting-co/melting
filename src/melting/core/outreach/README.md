# Outreach Module

Communication workflows for email sequences, message sending, inbox monitoring, and template management.

## Module Overview

| File | Purpose |
|------|---------|
| `message_manager.py` | Message CRUD, email sending via Gmail, draft management |
| `contact_lifecycle_manager.py` | Basic contact tracking (track/untrack, last_response_at) |
| `template_manager.py` | Template CRUD operations, user preferences (favorites, hidden) |
| `template_renderer.py` | Variable substitution for email templates, placeholder validation |
| `inbox_monitoring.py` | Response detection - scans Gmail to find contact replies |
| `sequence_manager.py` | Sequence CRUD, enrollment management, and notification counts |
| `sequence_executor.py` | Automated draft generation + inbox scanning (scheduler, every 3h) |
| `sequence_templates.py` | Built-in sequence templates (Standard Outreach, Warm Intro, etc.) |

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

Basic contact tracking operations. Workflow state (outreach status, responses) is now managed via `sequence_enrollments`.

```python
from melting.core.outreach import contact_lifecycle_manager

# Track/untrack contacts
await contact_lifecycle_manager.track_contact(user_id, contact_id, notes="Met at conference")
await contact_lifecycle_manager.untrack_contact(user_id, contact_id)

# Update tracking metadata
await contact_lifecycle_manager.update_contact_tracking(user_id, contact_id, notes="Updated")

# Get all tracked contacts
contacts = await contact_lifecycle_manager.get_tracked_contacts(user_id)

# Record when contact responded (called by inbox_monitoring)
await contact_lifecycle_manager.set_last_response_at(user_id, contact_id)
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
   - Set `last_response_at` on the contact tracking record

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
    contact_lifecycle_manager,
    template_manager,
    template_renderer,
)
from melting.core.outreach.inbox_monitoring import inbox_monitoring
from melting.core.outreach.sequence_manager import sequence_manager
from melting.core.outreach.sequence_executor import sequence_executor
```
