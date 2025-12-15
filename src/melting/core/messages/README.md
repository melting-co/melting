# Messages Domain

Email messaging business logic - sending, drafts, and message management.

## Structure

```
messages/
├── message_manager.py   # Orchestration, CRUD, drafts, side effects
└── __init__.py
```

## Components

### MessageManager

Orchestrates email operations with side effects:

**Sending:**
- `send_email(user_id, to_email, subject, body, ...)` - Single entry point for all email sending
- `send_from_template(user_id, contact_id, template_id, ...)` - Render template then send

**Message CRUD:**
- `get_message(user_id, message_id)` - Get message by ID
- `get_messages(user_id, ...)` - Get messages with filters
- `get_conversation(user_id, contact_id)` - Get messages with a contact
- `list_messages_for_company(user_id, company_id, ...)` - List messages for company

**Draft Management:**
- `create_or_update_draft(...)` - Upsert draft for contact
- `update_draft(user_id, message_id, data)` - Update draft fields
- `delete_draft(user_id, message_id)` - Delete draft

## Layer Architecture

```
┌─────────────────────────────────────────┐
│           message_manager.py            │  ← Business logic, side effects
│  - Orchestrates sending flow            │
│  - Updates contact/company status       │
│  - Tracks usage                         │
├─────────────────────────────────────────┤
│  user_manager.py         gmail_client   │
│  - get_gmail_credentials - Gmail API    │
│  - get_valid_gmail_creds - send_email() │
└─────────────────────────────────────────┘
```

## Usage

```python
from melting.core.messages.message_manager import message_manager

# Send an email directly
result = await message_manager.send_email(
    user_id="...",
    to_email="recipient@example.com",
    subject="Hello",
    body="Message body",
    contact_id="...",  # Optional - triggers status updates
    company_id="..."   # Optional - triggers pipeline updates
)

# Send using a template
result = await message_manager.send_from_template(
    user_id="...",
    contact_id="...",
    template_id="cold_outreach"
)

# Create/update a draft
result = await message_manager.create_or_update_draft(
    user_id="...",
    company_id="...",
    contact_id="...",
    subject="Hello",
    body="Draft content",
    message_type="cold_outreach"
)
# Returns: {"draft": {...}, "action": "created" | "updated"}

# Get conversation with a contact
messages = await message_manager.get_conversation(
    user_id="...",
    contact_id="..."
)
```

## Side Effects

When `send_email()` is called with a `contact_id`:

1. **Contact tracking** - Status updated to `outreach_sent`
2. **Company pipeline** - `maybe_advance_company_status()` called if `company_id` provided
3. **Usage tracking** - Gmail API usage recorded

## Relationship to Templates

The messages domain uses the templates domain for rendering:

```python
# message_manager.send_from_template() internally calls:
from melting.core.templates.template_renderer import template_renderer

rendered = await template_renderer.render_template(
    template_id=template_id,
    user_id=user_id,
    contact_id=contact_id,
    company_id=company_id
)
# Then sends with rendered subject/body
```
