# Outreach Architecture

How email sending, sequences, drafts, and conversations work in Melting.

---

## Overview

All outreach logic lives in **`OutreachManager`** (`core/outreach_manager.py`), which owns the entire outreach lifecycle:

- **Sequence CRUD** - Create/manage multi-step outreach campaigns
- **Enrollment state machine** - Enroll, pause, resume, advance, unenroll contacts
- **Draft management** - Create, update, dedup drafts (both sequence and one-off)
- **Sending** - Unified `send_message()` auto-routes based on enrollment state
- **Inbox monitoring** - Scan Gmail for responses, record inbound messages
- **Conversations** - Thread-grouped and flat-list views of message history
- **Template preferences** - Per-step template customization

### Manager Responsibilities

| Manager | Owns |
|---------|------|
| **OutreachManager** | Sequences, enrollment, drafts, sending, inbox, conversations |
| **ContactRelationshipManager** | Contact tracking CRUD, temperature, `mark_responded`, activity timeline |
| **TemplateManager** | Template CRUD, rendering, placeholder validation |

`ContactRelationshipManager` delegates to `OutreachManager` for outreach cleanup (e.g., `untrack_contact` calls `outreach_manager.unenroll_contact()`).

---

## Data Model

### Tables

```
contact_tracking
├── gmail_thread_ids TEXT[]     # All Gmail thread IDs with this contact
├── sequence_id                 # Active sequence (if enrolled)
├── enrollment_status           # 'draft_pending', 'awaiting_response', 'paused'
├── current_step                # Which step in sequence (1-indexed)
├── draft_message_id            # Pending draft (sequence or one-off)
└── times_contacted             # Count of emails sent

outreach_messages
├── gmail_message_id            # Gmail's message ID
├── gmail_thread_id             # Gmail's thread ID
├── sequence_id                 # Which sequence (if any)
├── sequence_step               # Which step (if sequence)
├── status                      # 'draft', 'sent', 'replied', etc.
└── direction                   # 'outbound' or 'inbound'
```

### Key Concept: `gmail_thread_ids` Array

The `contact_tracking.gmail_thread_ids` array stores ALL Gmail thread IDs for conversations with a contact:
- Never cleared (preserves conversation history)
- Appended when a new thread is created
- Used for thread picker UI ("New conversation" vs "Continue conversation")
- For sequences, the last thread ID is used for follow-ups

---

## Unified Send: `send_message()`

The single entry point for all email sending. Auto-detects the correct path based on enrollment state:

```
outreach_manager.send_message(user_id, contact_id, subject?, body?, ...)
    │
    ├── Path 1: Enrolled with draft → _send_sequence_draft()
    │   Contact has sequence enrollment + draft_message_id.
    │   Sends the pending draft (with optional subject/body overrides).
    │   Advances enrollment: draft_pending → awaiting_response.
    │
    ├── Path 2: Existing one-off draft → send existing draft
    │   Not enrolled, but has a pending one-off draft.
    │   Sends the draft (with optional subject/body overrides).
    │
    └── Path 3: No draft → send new message
        Not enrolled, no draft. Subject + body required.
        Creates and sends a new one-off email.

All three paths converge on _send_and_record() for:
  - Gmail API send (via gmail_client)
  - Message record update (draft → sent)
  - Activity logging
  - Tracking update (times_contacted, gmail_thread_ids)
```

### REST Endpoint

```
POST /api/tracking/contacts/{contact_id}/send
{
    "subject": "...",          // Optional if sending existing draft
    "body": "...",             // Optional if sending existing draft
    "template_id": "...",      // Optional, for tracking which template was used
    "attach_resume": false,    // Attach user's resume PDF
    "gmail_thread_id": "...",  // To continue existing conversation
    "links": [...]             // URL tracking links
}
```

---

## Sequence Email Flow

### Step 1: Enrollment

```
Frontend                          Backend
   │                                 │
   │  POST /tracking/contacts/{id}/enroll
   │  {sequence_id}                  │
   │ ───────────────────────────────>│
   │                                 │
   │                    ┌────────────┴────────────┐
   │                    │ outreach_manager         │
   │                    │   .enroll_contact():     │
   │                    │ 1. Render step 1 template│
   │                    │ 2. Create draft message  │
   │                    │ 3. Update contact_tracking:
   │                    │    - sequence_id = X      │
   │                    │    - enrollment_status =   │
   │                    │      'draft_pending'       │
   │                    │    - current_step = 1      │
   │                    │    - draft_message_id = Y   │
   │                    └────────────┬────────────┘
   │                                 │
   │<─────────────────────────────── │
   │  {tracking data}                │
```

### Step 2: Send Draft (First Email)

```
Frontend                          Backend                           Gmail
   │                                 │                                 │
   │  POST /tracking/contacts/{id}/send
   │  {subject?, body?}              │                                 │
   │ ───────────────────────────────>│                                 │
   │                                 │                                 │
   │                    ┌────────────┴────────────┐                    │
   │                    │ outreach_manager         │                    │
   │                    │   .send_message():       │                    │
   │                    │ Path 1: enrolled + draft  │                    │
   │                    │ → _send_sequence_draft()  │                    │
   │                    │                           │                    │
   │                    │ _send_and_record():        │                    │
   │                    │ 1. gmail_client.send_email│                    │
   │                    │    (thread_id=None for     │                    │
   │                    │     step 1)                │                    │
   │                    └────────────┬────────────┘                    │
   │                                 │ ───────────────────────────────>│
   │                                 │     Gmail creates new thread    │
   │                                 │<─────────────────────────────── │
   │                                 │  {gmail_message_id, thread_id}  │
   │                    ┌────────────┴────────────┐                    │
   │                    │ 2. Update draft → sent    │                    │
   │                    │ 3. mark_sent():           │                    │
   │                    │    - Append thread_id to   │                    │
   │                    │      gmail_thread_ids      │                    │
   │                    │    - enrollment_status =    │                    │
   │                    │      'awaiting_response'   │                    │
   │                    │    - times_contacted += 1   │                    │
   │                    │    - next_step_at =         │                    │
   │                    │      now + delay_days       │                    │
   │                    │ 4. Log activity             │                    │
   │                    └────────────┬────────────┘                    │
   │<─────────────────────────────── │                                 │
```

### Step 3: Advance to Next Step (Background Task)

When `next_step_at` passes:

```
Background Task                   Backend
   │                                 │
   │  (scheduler triggers)           │
   │  sequence_processing.py         │
   │ ───────────────────────────────>│
   │                    ┌────────────┴────────────┐
   │                    │ outreach_manager         │
   │                    │   .advance_step():       │
   │                    │ 1. Render next step       │
   │                    │    template               │
   │                    │ 2. Create draft for step N │
   │                    │ 3. Update contact_tracking:│
   │                    │    - enrollment_status =    │
   │                    │      'draft_pending'        │
   │                    │    - current_step = N       │
   │                    │    - draft_message_id = Z   │
   │                    └────────────┬────────────┘
```

### Step 4: Send Follow-up

Same as Step 2, but:
- `gmail_thread_ids[-1]` provides the existing thread ID
- Gmail adds the message to the existing thread (recipient sees a reply)
- `gmail_thread_ids` array is not appended (thread already tracked)

### Sequence State Machine

```
                enroll()
NULL ──────────────────────> draft_pending
                                 │
                 send_message()  │  pause()
                    │            │     │
                    ▼            │     ▼
            awaiting_response    │   paused
                    │            │     │
     advance_step() │            │     │ resume()
                    ▼            │     │
              draft_pending <────┘─────┘
                    │
     (last step     │    respond / unenroll
      sent)         │         │
                    ▼         ▼
                  NULL      NULL
```

Enrollment status values:
- `draft_pending` - Draft created, waiting for user to review and send
- `awaiting_response` - Email sent, waiting for contact to reply
- `paused` - User paused the sequence
- `NULL` - Not enrolled (exhausted, unenrolled, or responded)

---

## One-Off Email Flow

### Save Draft (Optional)

```
POST /api/tracking/contacts/{id}/draft
{subject, body, template_id?}
    │
    ▼
outreach_manager.save_draft()
    │
    ├── If enrolled → updates sequence draft (subject/body override)
    └── If not enrolled:
        ├── Existing one-off draft → updates it (deduped)
        └── No existing draft → creates new one
```

### Send (New Message, No Draft)

```
POST /api/tracking/contacts/{id}/send
{subject, body, gmail_thread_id?}
    │
    ▼
outreach_manager.send_message()
    │
    └── Path 3: no enrollment, no draft
        → Creates message, sends via Gmail, logs activity
```

### Send (Existing Draft)

```
POST /api/tracking/contacts/{id}/send
{}  // empty body OK — uses existing draft
    │
    ▼
outreach_manager.send_message()
    │
    └── Path 2: not enrolled, has one-off draft
        → Sends draft, logs activity
```

### Gmail Threading

- `gmail_thread_id: null` → Gmail creates new thread
- `gmail_thread_id: "abc123"` → Gmail adds to existing thread (appears as reply)

---

## Response Handling (Inbound Messages)

### Inbox Monitoring Flow

```
POST /api/tracking/contacts/scan-inbox
    │
    ▼
outreach_manager.process_inbox_responses()
    │
    ├── Get enrolled contacts with sent messages
    ├── Build lookup: {thread_id → contact}
    ├── Scan Gmail for new messages in tracked threads
    │
    └── For each reply found:
        ├── record_inbound_message()
        │   → outreach_messages_dao.create_inbound()
        │   → direction='inbound', gmail_thread_id
        │
        ├── contact_relationship_manager.mark_responded()
        │   → temperature → 'warm'
        │   → Delete pending draft (if any)
        │   → Clear enrollment
        │
        └── Log activity
```

### Key Points

1. **Thread ID comes from Gmail** - When the contact replies, Gmail automatically threads it. We get the same `gmail_thread_id` back.

2. **No need to update `gmail_thread_ids` array** - The thread was already added when we sent the original message.

3. **Contact state updates**:
   - `temperature` → `'warm'` (they engaged)
   - Enrollment cleared (sequence complete)
   - Pending draft deleted (cleanup)
   - Activity logged for timeline

### Thread Lifecycle with Responses

| Action | `gmail_thread_ids` | `outreach_messages` |
|--------|-------------------|---------------------|
| Send step 1 | `["abc123"]` appended | outbound, thread=abc123 |
| Send step 2 | no change | outbound, thread=abc123 |
| **Contact replies** | **no change** | **inbound, thread=abc123** |
| Get threads | returns abc123 | Shows all messages (out + in) |

---

## Conversations

Two views of message history with different consumers:

| Method | Returns | Used By |
|--------|---------|---------|
| `get_conversation()` | `{threads: [...], total_messages: N}` grouped by `gmail_thread_id` | MCP tools + resources |
| `get_conversation_messages()` | `List[OutreachMessageResponse]` flat list | REST API / frontend |

---

## Code Paths

### Backend

```
API Routes
    │
    ├── tracking/contacts.py (enrollment + messaging)
    │   ├── POST /{id}/enroll    → outreach_manager.enroll_contact()
    │   ├── POST /{id}/unenroll  → outreach_manager.unenroll_contact()
    │   ├── POST /{id}/pause     → outreach_manager.pause_enrollment()
    │   ├── POST /{id}/resume    → outreach_manager.resume_enrollment()
    │   ├── POST /{id}/advance   → outreach_manager.advance_step()
    │   ├── POST /{id}/draft     → outreach_manager.save_draft()
    │   ├── POST /{id}/send      → outreach_manager.send_message()
    │   ├── GET  /{id}/threads   → outreach_manager.get_contact_draft()
    │   ├── POST /{id}/responded → contact_relationship_manager.mark_responded()
    │   └── POST /scan-inbox     → outreach_manager.process_inbox_responses()
    │
    ├── outreach.py (templates, drafts, conversations)
    │   ├── GET/POST/PATCH/DELETE /templates/*
    │   ├── GET/PATCH/DELETE /drafts/*
    │   ├── GET /conversations?contact_id=...
    │   └── GET/PUT /sequence-templates/*
    │
    └── sequences.py (sequence CRUD)
        ├── GET    /company/{id}  → outreach_manager.get_sequence()
        ├── POST   /company/{id}  → outreach_manager.create_sequence()
        └── PATCH  /{id}          → outreach_manager.update_sequence()
```

### Frontend

```
useContactOutreach hook
    │
    ├── sendDraft(data)       → POST /tracking/contacts/{id}/send
    ├── enrollContact(seqId)  → POST /tracking/contacts/{id}/enroll
    ├── unenrollContact()     → POST /tracking/contacts/{id}/unenroll
    ├── pauseSequence()       → POST /tracking/contacts/{id}/pause
    ├── resumeSequence()      → POST /tracking/contacts/{id}/resume
    └── skipStep()            → POST /tracking/contacts/{id}/advance
```

---

## Gmail Threading Mechanics

Gmail uses the `threadId` parameter to add messages to existing threads:

```python
# gmail_client.py
message = {
    'raw': base64_encoded_email,
    'threadId': thread_id  # If provided, adds to existing thread
}
result = service.users().messages().send(userId='me', body=message).execute()
```

When `threadId` is provided:
- Gmail adds the message to that thread
- Recipients see it as a reply in their inbox
- The returned `threadId` matches the input

When `threadId` is NOT provided:
- Gmail creates a new thread
- Returns a new `threadId`
- We store this for future follow-ups

---

## Database Operations

### Appending Thread ID (Deduped)

```sql
-- In mark_sent() and increment_times_contacted()
gmail_thread_ids = CASE
    WHEN $4::text IS NULL THEN gmail_thread_ids
    WHEN $4 = ANY(COALESCE(gmail_thread_ids, '{}')) THEN gmail_thread_ids
    ELSE array_append(COALESCE(gmail_thread_ids, '{}'), $4)
END
```

This SQL:
1. If thread_id is NULL → keep existing array
2. If thread_id already in array → keep existing array (no duplicate)
3. Otherwise → append to array

### Getting Threads for Picker

```sql
-- In outreach_messages_dao.get_contact_threads()
SELECT DISTINCT ON (gmail_thread_id)
    gmail_thread_id,
    subject,
    COALESCE(sent_at, created_at) as last_message_at
FROM outreach_messages
WHERE user_id = $1
  AND contact_id = $2
  AND gmail_thread_id IS NOT NULL
ORDER BY gmail_thread_id, COALESCE(sent_at, created_at) DESC
```

---

## Summary Table

| Scenario | Thread ID Source | Result |
|----------|-----------------|--------|
| Sequence Step 1 | None | Gmail creates new thread, stored in array |
| Sequence Step 2+ | `gmail_thread_ids[-1]` | Added to existing thread |
| One-off (new) | None (user choice) | Gmail creates new thread, stored in array |
| One-off (continue) | User selects from picker | Added to existing thread |
| **Contact replies** | Gmail (same thread) | Inbound message stored, temp → warm |
| Sequence ends | N/A | Array preserved for future use |
| Re-enroll same contact | None (fresh start) | New thread created, appended to array |

---

## Cleanup Behavior

| Action | Draft | Enrollment | Thread IDs |
|--------|-------|------------|------------|
| Unenroll contact | Deleted | Cleared (NULL) | Preserved |
| Untrack contact | Deleted (via unenroll) | Cleared (NULL) | N/A (tracking deleted) |
| Mark responded | Deleted | Cleared (NULL) | Preserved |
| Sequence exhausted | N/A | Cleared (NULL) | Preserved |
