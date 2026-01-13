# Message Sending Architecture (V2)

This document describes how email sending works in Melting V2, including Gmail threading, sequences, and one-off emails.

---

## Overview

Messages can be sent in two ways:
1. **Sequence emails** - Automated multi-step outreach with drafts requiring approval
2. **One-off emails** - Manual single emails sent directly

Both support Gmail threading, allowing follow-up messages to appear in the same conversation.

---

## Data Model

### Tables

```
contact_tracking
├── gmail_thread_ids TEXT[]     # All Gmail thread IDs with this contact
├── sequence_id                 # Active sequence (if enrolled)
├── enrollment_status           # 'draft_pending', 'awaiting_response', 'paused'
├── current_step                # Which step in sequence (1-indexed)
├── draft_message_id            # Pending draft awaiting approval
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

## Sequence Email Flow

### Step 1: Enrollment

```
Frontend                          Backend
   │                                 │
   │  POST /tracking/contacts/{id}/enroll
   │  {sequence_id, subject, body}   │
   │ ───────────────────────────────>│
   │                                 │
   │                    ┌────────────┴────────────┐
   │                    │ 1. Create draft message │
   │                    │ 2. Update contact_tracking:
   │                    │    - sequence_id = X
   │                    │    - enrollment_status = 'draft_pending'
   │                    │    - current_step = 1
   │                    │    - draft_message_id = Y
   │                    └────────────┬────────────┘
   │                                 │
   │<─────────────────────────────── │
   │  {tracking data}                │
```

### Step 2: Approve & Send (First Email)

```
Frontend                          Backend                           Gmail
   │                                 │                                 │
   │  POST /tracking/contacts/{id}/approve
   │  {subject?, body?, attach_resume?}
   │ ───────────────────────────────>│                                 │
   │                                 │                                 │
   │                    ┌────────────┴────────────┐                    │
   │                    │ 1. Get tracking record  │                    │
   │                    │ 2. Check gmail_thread_ids[-1]                │
   │                    │    (empty for step 1)   │                    │
   │                    └────────────┬────────────┘                    │
   │                                 │                                 │
   │                                 │  send_email(thread_id=None)     │
   │                                 │ ───────────────────────────────>│
   │                                 │                                 │
   │                                 │     Gmail creates new thread    │
   │                                 │<─────────────────────────────── │
   │                                 │  {gmail_message_id, gmail_thread_id}
   │                                 │                                 │
   │                    ┌────────────┴────────────┐                    │
   │                    │ 3. mark_sent():         │                    │
   │                    │    - Append thread_id to gmail_thread_ids    │
   │                    │    - enrollment_status = 'awaiting_response' │
   │                    │    - times_contacted += 1                    │
   │                    │    - next_step_at = now + delay_days         │
   │                    └────────────┬────────────┘                    │
   │                                 │                                 │
   │<─────────────────────────────── │                                 │
   │  {updated tracking}             │                                 │
```

### Step 3: Advance to Next Step (Background Task)

When `next_step_at` passes:

```
Background Task                   Backend
   │                                 │
   │  (scheduler triggers)           │
   │ ───────────────────────────────>│
   │                    ┌────────────┴────────────┐
   │                    │ 1. Find contacts where  │
   │                    │    next_step_at < now   │
   │                    │ 2. Create draft for step 2
   │                    │ 3. Update contact_tracking:
   │                    │    - enrollment_status = 'draft_pending'
   │                    │    - current_step = 2
   │                    │    - draft_message_id = Z
   │                    └────────────┬────────────┘
```

### Step 4: Approve & Send (Follow-up)

```
Frontend                          Backend                           Gmail
   │                                 │                                 │
   │  POST /tracking/contacts/{id}/approve
   │ ───────────────────────────────>│                                 │
   │                                 │                                 │
   │                    ┌────────────┴────────────┐                    │
   │                    │ 1. Get tracking record  │                    │
   │                    │ 2. gmail_thread_ids[-1] │                    │
   │                    │    = "abc123" (from step 1)                  │
   │                    └────────────┬────────────┘                    │
   │                                 │                                 │
   │                                 │  send_email(thread_id="abc123") │
   │                                 │ ───────────────────────────────>│
   │                                 │                                 │
   │                                 │   Gmail adds to existing thread │
   │                                 │<─────────────────────────────── │
   │                                 │  {gmail_thread_id: "abc123"}    │
   │                                 │                                 │
   │                    ┌────────────┴────────────┐                    │
   │                    │ 3. mark_sent():         │                    │
   │                    │    - thread_id already in array (no append)  │
   │                    │    - enrollment_status = 'awaiting_response' │
   │                    └────────────┬────────────┘                    │
```

**Result:** Both emails appear in the same Gmail thread for the recipient.

---

## One-Off Email Flow

### Option A: New Conversation

```
Frontend                          Backend                           Gmail
   │                                 │                                 │
   │  GET /tracking/contacts/{id}/threads
   │ ───────────────────────────────>│                                 │
   │<─────────────────────────────── │                                 │
   │  [{gmail_thread_id, subject}, ...]                                │
   │                                 │                                 │
   │  (User selects "New conversation")                                │
   │                                 │                                 │
   │  POST /tracking/contacts/{id}/send
   │  {subject, body, gmail_thread_id: null}
   │ ───────────────────────────────>│                                 │
   │                                 │  send_email(thread_id=None)     │
   │                                 │ ───────────────────────────────>│
   │                                 │<─────────────────────────────── │
   │                                 │  {gmail_thread_id: "xyz789"}    │
   │                                 │                                 │
   │                    ┌────────────┴────────────┐                    │
   │                    │ increment_times_contacted():                 │
   │                    │ - Append "xyz789" to gmail_thread_ids        │
   │                    │ - times_contacted += 1                       │
   │                    └────────────┬────────────┘                    │
```

### Option B: Continue Existing Conversation

```
Frontend                          Backend                           Gmail
   │                                 │                                 │
   │  GET /tracking/contacts/{id}/threads
   │ ───────────────────────────────>│                                 │
   │<─────────────────────────────── │                                 │
   │  [{gmail_thread_id: "abc123", subject: "Re: Hello"}, ...]         │
   │                                 │                                 │
   │  (User selects "Continue: Re: Hello")                             │
   │                                 │                                 │
   │  POST /tracking/contacts/{id}/send
   │  {subject, body, gmail_thread_id: "abc123"}
   │ ───────────────────────────────>│                                 │
   │                                 │  send_email(thread_id="abc123") │
   │                                 │ ───────────────────────────────>│
   │                                 │<─────────────────────────────── │
   │                                 │  {gmail_thread_id: "abc123"}    │
   │                                 │                                 │
   │                    ┌────────────┴────────────┐                    │
   │                    │ increment_times_contacted():                 │
   │                    │ - "abc123" already in array (no append)      │
   │                    │ - times_contacted += 1                       │
   │                    └────────────┬────────────┘                    │
```

---

## Response Handling (Inbound Messages)

When a contact replies to our email, Gmail automatically places their reply in the same thread. Our inbox monitoring detects and processes these responses.

### Inbox Monitoring Flow

```
Gmail Inbox                       Backend
   │                                 │
   │  (Contact replies to our email) │
   │  Reply lands in same thread     │
   │                                 │
   │                                 │  process_inbox_responses()
   │                                 │  (triggered by user or scheduled task)
   │                                 │
   │                    ┌────────────┴────────────┐
   │                    │ 1. Get enrolled contacts │
   │                    │ 2. Get sent messages with thread_ids
   │                    │ 3. Build lookup: {thread_id → contact}
   │                    └────────────┬────────────┘
   │                                 │
   │  scan_inbox_for_responses()     │
   │ <───────────────────────────────│
   │                                 │
   │  (Check Gmail for new messages  │
   │   in tracked threads)           │
   │ ────────────────────────────────>
   │                                 │
   │  For each reply found:          │
   │                    ┌────────────┴────────────┐
   │                    │ record_inbound_message(): │
   │                    │   - direction = 'inbound' │
   │                    │   - gmail_thread_id       │
   │                    │   - gmail_message_id      │
   │                    │   - subject, body         │
   │                    │                           │
   │                    │ mark_responded():         │
   │                    │   - temperature → 'warm'  │
   │                    │   - Clear enrollment      │
   │                    │                           │
   │                    │ Log activity              │
   │                    └────────────┬────────────┘
```

### Key Points

1. **Thread ID comes from Gmail** - When the contact replies, Gmail automatically threads it. We get the same `gmail_thread_id` back that we used when sending.

2. **No need to update `gmail_thread_ids` array** - The thread was already added when we sent the original message. The reply is just another message IN that existing thread.

3. **Inbound message stored with thread ID** - The reply is saved to `outreach_messages` with `direction='inbound'` and the same `gmail_thread_id`, so conversation views show the full thread.

4. **Contact state updates automatically**:
   - `temperature` → `'warm'` (they engaged!)
   - Enrollment cleared (sequence complete - they responded)
   - Activity logged for timeline

### Thread Lifecycle with Responses

| Action | `gmail_thread_ids` | `outreach_messages` |
|--------|-------------------|---------------------|
| Send step 1 | `["abc123"]` appended | outbound, thread=abc123 |
| Send step 2 | no change | outbound, thread=abc123 |
| **Contact replies** | **no change** | **inbound, thread=abc123** |
| Get threads | returns abc123 | Shows all messages (out + in) |

### Code Path

```
POST /tracking/contacts/scan-inbox
    │
    ▼
contact_relationship_manager.process_inbox_responses()
    │
    ├── Get enrolled contacts
    ├── Get sent messages with thread_ids
    ├── scan_inbox_for_responses() → Gmail API
    │
    └── For each response:
        ├── record_inbound_message() → outreach_messages_dao.create_inbound()
        ├── mark_responded() → contact_tracking_dao.clear_enrollment()
        └── Log activity
```

---

## Code Paths

### Backend

```
API Routes (api/routes/tracking/contacts.py)
    │
    ├── POST /{id}/enroll    → contact_relationship_manager.enroll_contact()
    ├── POST /{id}/approve   → contact_relationship_manager.approve_draft()
    ├── GET  /{id}/threads   → contact_relationship_manager.get_contact_threads()
    └── POST /{id}/send      → contact_relationship_manager.send_one_off_email()
                                        │
                                        ▼
                              email_operations.send_email()
                                        │
                                        ├── Render template variables
                                        ├── Attach resume (if requested)
                                        ▼
                              gmail_client.send_email(thread_id=...)
                                        │
                                        ▼
                              Gmail API (messages.send)
                                        │
                                        ▼
                              Returns: {gmail_message_id, gmail_thread_id}
```

### Frontend

```
useContactOutreach hook
    │
    ├── fetchThreads()     → GET /tracking/contacts/{id}/threads
    │                           Returns: ContactThread[]
    │
    └── sendEmail(data)    → POST /tracking/contacts/{id}/send
                               Body: {subject, body, gmail_thread_id?}
```

---

## Gmail Threading Mechanics

Gmail uses the `threadId` parameter in the API to add messages to existing threads:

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
