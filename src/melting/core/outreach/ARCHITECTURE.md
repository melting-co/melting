# Outreach System Architecture

This document describes the architecture and logic flow of the outreach/sequence system.

---

## Overview

The outreach system manages **automated email sequences** for reaching out to contacts at companies. It's similar to a CRM drip campaign with:

- Multi-step email sequences with configurable delays
- Draft generation and review workflow
- Response detection via Gmail inbox monitoring
- Automatic advancement through sequence steps

---

## Core Components

### 1. SequenceManager (`sequence_manager.py`)

**Role**: CRUD operations, enrollment state management, and draft generation

**Responsibilities**:
- Sequence CRUD (create, update, activate, pause, delete)
- Enrollment management (enroll, unenroll, pause, resume)
- Draft generation using step templates
- Draft updates (delegates to MessageManager)
- Enrollment advancement after sends
- Auto-exhausting expired enrollments
- Notification counts for UI badges

**Key Methods**:
| Method | Purpose |
|--------|---------|
| `create_sequence()` | Create sequence with default template |
| `activate_sequence()` | Start sequence, generate initial drafts |
| `enroll_contacts()` | Enroll contacts, auto-enrich, auto-generate drafts |
| `advance_enrollment()` | **Unified** advancement for all state transitions |
| `generate_draft_for_enrollment()` | Generate draft for a single enrollment |
| `process_pending_enrollments()` | Scheduler entry point (exhaust + generate) |
| `auto_exhaust_expired_enrollments()` | Mark expired enrollments as EXHAUSTED |
| `handle_send_for_enrolled_contact()` | Auto-advance DRAFT_PENDING enrollments after email sent |

**Advance Reasons** (`AdvanceReason` enum):
| Reason | When Used |
|--------|-----------|
| `DRAFT_SENT` | User sent the expected draft (DRAFT_PENDING → next step) |
| `SKIP` | User skipped without sending |
| `RESPONSE_RECEIVED` | Contact replied (exits sequence, marks engaged) |

---

### 2. Sequence Processing Task (`tasks/scheduler.py`)

**Role**: Scheduled orchestration (runs every 3 hours)

The `run_sequence_processing()` function is inlined in `scheduler.py` since it's pure orchestration glue code.

**Responsibilities**:
- Scan all user inboxes for responses (via InboxMonitoring)
- Call SequenceManager.process_pending_enrollments() to exhaust + generate

**Main Flow** (`run_sequence_processing()`):
```
1. Scan all user inboxes (detect responses first!)
2. Call sequence_manager.process_pending_enrollments():
   a. Auto-exhaust expired enrollments (no response after window)
   b. Find enrollments where next_step_at <= now
   c. Generate drafts for each ready enrollment
```

---

### 3. MessageManager (`message_manager.py`)

**Role**: Email sending and draft management

**Responsibilities**:
- Send emails via Gmail API
- Create and manage draft messages
- Track sent/received messages
- Handle attachments (resume, links)

**Key Methods**:
| Method | Purpose |
|--------|---------|
| `send_message()` | Send email, advance enrollment if applicable |
| `send_draft()` | Send existing draft message |
| `create_draft()` | Create or update draft (upsert) |
| `update_draft()` | Update draft content |
| `get_conversation()` | Get all messages with a contact |

**Send Flow** (`send_message()`):
```
1. Validate contact has email
2. Get Gmail credentials
3. Process attachments (resume from GCS, links)
4. Send via gmail_client
5. Track Gmail usage
6. Create/update message record
7. Mark received message as handled (if reply)
8. Return message
```

**Note**: MessageManager is **decoupled** from SequenceManager. The API layer handles enrollment checks after send via `sequence_manager.handle_send_for_enrolled_contact()`.

---

### 4. InboxMonitoring (`inbox_monitoring.py`)

**Role**: Detect responses from contacts in active sequences

**Responsibilities**:
- Scan Gmail inbox for responses
- Match responses to active enrollments
- Record received messages
- Trigger enrollment status updates

**Scan Flow** (`scan_user_inbox()`):
```
1. Get Gmail credentials
2. Get active enrollments (contacts to monitor)
3. Get sent messages with gmail_thread_ids
4. Build thread_id -> enrollment mapping
5. Search Gmail: "in:inbox newer_than:4h"
6. For each inbox message in our threads:
   a. Skip if already recorded
   b. Skip if from user (not a response)
   c. Record message in email_messages (direction='received')
   d. Call sequence_manager.advance_enrollment(reason=RESPONSE_RECEIVED)
7. Return {responses_detected: N}
```

---

## Enrollment Status Flow

### Status Values

| Status | Meaning |
|--------|---------|
| `ACTIVE` | Ready for draft generation |
| `DRAFT_PENDING` | Draft generated, needs user review/send |
| `AWAITING_RESPONSE` | Sent, waiting for reply |
| `PAUSED` | User paused this contact |
| `ENGAGED` | Contact replied |
| `EXHAUSTED` | No response, sequence completed |
| `BOUNCED` | Email bounced |
| `ERROR` | Generation error after 3 retries |

### State Machine

```
┌──────────┐    generate     ┌──────────────┐    send     ┌───────────────────┐
│  ACTIVE  │ ──────────────► │ DRAFT_PENDING │ ──────────► │ AWAITING_RESPONSE │
│ (step 1) │     draft       │   (step 1)    │             │     (step 2)      │
└──────────┘                 └──────────────┘             └───────────────────┘
                                    │                              │
                                    │ response                     │ timer
                                    │ detected                     │ expires
                                    ▼                              ▼
                             ┌──────────┐                   ┌──────────┐
                             │ ENGAGED  │                   │  ACTIVE  │
                             └──────────┘                   │ (step 2) │
                                                            └──────────┘
                                                                  │
                                                                  │ generate draft
                                                                  ▼
                                                           ┌──────────────┐
                                                           │ DRAFT_PENDING │
                                                           │   (step 2)    │
                                                           └──────────────┘
                                                                  │
                                                                  │ ... repeat ...
                                                                  ▼
                                                           ┌───────────────────┐
                                                           │ AWAITING_RESPONSE │
                                                           │ (response window) │
                                                           └───────────────────┘
                                                                  │
                                                    ┌─────────────┴─────────────┐
                                                    │                           │
                                                    ▼                           ▼
                                             ┌──────────┐                ┌───────────┐
                                             │ ENGAGED  │                │ EXHAUSTED │
                                             └──────────┘                └───────────┘
                                             (response)                  (window expires)
```

### Explicit Status Benefits

All states are now explicit - no implicit determination needed:

| Before (Implicit) | After (Explicit) |
|-------------------|------------------|
| `ACTIVE` + `last_sent_at` → "Awaiting response" | `AWAITING_RESPONSE` |
| `EXITED` + `is_engaged = TRUE` → "Engaged" | `ENGAGED` |
| `EXITED` + `is_engaged = FALSE` → "Exhausted" | `EXHAUSTED` |

---

## Database Tables

### `company_sequences`

Sequence configuration for a user+company pair.

| Column | Type | Purpose |
|--------|------|---------|
| `id` | UUID | Primary key |
| `user_id` | UUID | Owner |
| `company_id` | UUID | Target company |
| `name` | VARCHAR | Display name |
| `status` | VARCHAR | `draft`, `active`, `paused`, `completed` |
| `steps` | JSONB | Array of step configs |
| `personalization_level` | VARCHAR | `full`, `light`, `templates_only` |
| `enrolled_count` | INT | Total enrolled |
| `completed_count` | INT | Total exited |
| `responded_count` | INT | Total engaged |
| `pending_draft_count` | INT | Drafts awaiting review |
| `final_response_window_days` | INT | Days to wait after last step (default: 5) |

### `sequence_enrollments`

Individual contact enrollment state.

| Column | Type | Purpose |
|--------|------|---------|
| `id` | UUID | Primary key |
| `sequence_id` | UUID | Parent sequence |
| `contact_id` | UUID | Enrolled contact |
| `status` | VARCHAR | Current status |
| `current_step` | INT | Current/next step number |
| `next_step_at` | TIMESTAMP | When next step is due |
| `last_sent_at` | TIMESTAMP | When last message was sent |
| `completed_at` | TIMESTAMP | When enrollment exited |
| `draft_message_id` | UUID | Current draft (if DRAFT_PENDING) |
| `original_subject` | VARCHAR | First email subject (for Re: threading) |
| `error_count` | INT | Generation error count |
| `error_message` | TEXT | Last error message |

### `email_messages`

Sent and received email records.

| Column | Type | Purpose |
|--------|------|---------|
| `id` | UUID | Primary key |
| `user_id` | UUID | Owner |
| `contact_id` | UUID | Associated contact |
| `company_id` | UUID | Associated company |
| `direction` | VARCHAR | `sent` or `received` |
| `status` | VARCHAR | `draft`, `sent`, `failed` |
| `subject` | TEXT | Email subject |
| `body_text` | TEXT | Email body |
| `gmail_message_id` | VARCHAR | Gmail message ID |
| `gmail_thread_id` | VARCHAR | Gmail thread ID |
| `sent_at` | TIMESTAMP | When sent |
| `received_at` | TIMESTAMP | When received |
| `handled` | BOOLEAN | For received: user has replied |

### `contact_relationships`

User-specific contact metadata.

| Column | Type | Purpose |
|--------|------|---------|
| `user_id` | UUID | User |
| `contact_id` | UUID | Contact |
| `is_engaged` | BOOLEAN | Contact has responded |
| `engaged_at` | TIMESTAMP | When they responded |
| `notes` | TEXT | User notes |
| `tags` | TEXT[] | User tags |
| `is_starred` | BOOLEAN | Starred contact |
| `can_refer_me` | BOOLEAN | Can refer user |

---

## UI State Mapping

The frontend displays enrollments in sections based on explicit status:

| Section | Filter Logic | Display |
|---------|--------------|---------|
| **Needs Action** | `status IN ('draft_pending', 'active')` | "Draft ready" or "Ready for draft" |
| **Awaiting Response** | `status = 'awaiting_response'` | "Sent X days ago" |
| **Engaged** | `status = 'engaged'` | "Replied" |
| **Exhausted** | `status = 'exhausted'` | "Completed N steps - No response" |
| **Paused** | `status = 'paused'` | "Paused" |

---

## Complete Lifecycle Example

```
1. User enrolls contact "John" at "Acme Corp"
   └── sequence_manager.enroll_contacts()
       ├── Creates enrollment (step=1, status=ACTIVE)
       ├── Auto-enriches contact via Apollo
       └── Generates draft via sequence_manager.generate_draft_for_enrollment()
           └── status=DRAFT_PENDING, draft_message_id set

2. User reviews draft in UI, clicks Send
   └── message_manager.send_message()
       ├── Sends via Gmail API
       ├── Records in email_messages (direction='sent')
       └── sequence_manager.advance_enrollment(reason=DRAFT_SENT)
           ├── Clears draft_message_id
           ├── Advances to step=2
           ├── Sets next_step_at = now + delay_days
           ├── Sets last_sent_at = now
           └── status=AWAITING_RESPONSE

3. Scheduler runs (every 3 hours)
   └── run_sequence_processing()
       ├── _scan_all_user_inboxes()
       │   └── inbox_monitoring.scan_user_inbox()
       │       └── No response detected
       └── sequence_manager.process_pending_enrollments()
           ├── auto_exhaust_expired_enrollments()
           │   └── No expired enrollments
           ├── Finds ACTIVE enrollments where next_step_at <= now
           └── Generates draft for step 2
               └── status=DRAFT_PENDING

4. User sends step 2, step 3... (repeat)

5. After last step sent:
   └── Enrollment enters "awaiting response window"
       ├── current_step = 4 (for 3-step sequence)
       ├── next_step_at = now + final_response_window_days
       └── status=AWAITING_RESPONSE (explicit)

6a. If John replies:
    └── Scheduler runs
        └── _scan_all_user_inboxes()
            └── inbox_monitoring.scan_user_inbox()
                ├── Detects response in Gmail thread
                ├── Records in email_messages (direction='received')
                └── sequence_manager.advance_enrollment(reason=RESPONSE_RECEIVED)
                    ├── status=ENGAGED
                    ├── completed_at = now
                    ├── contact_relationships.is_engaged = TRUE
                    └── Creates notification

6b. If no reply after window expires:
    └── Scheduler runs
        └── sequence_manager.process_pending_enrollments()
            └── auto_exhaust_expired_enrollments()
                ├── Finds AWAITING_RESPONSE enrollments where:
                │   ├── current_step > total_steps
                │   └── next_step_at < now
                └── status=EXHAUSTED
```

---

## Manager Dependencies

```
┌─────────────────────────────────────────────────────────────────────┐
│                           API Routes                                 │
│                    (outreach.py, companies.py)                       │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         SequenceManager                              │
│                                                                      │
│  - Sequence CRUD                                                     │
│  - Enrollment management                                             │
│  - Draft generation                                                  │
│  - Status transitions                                                │
└─────────────────────────────────────────────────────────────────────┘
          │                    │                         ▲
          │                    │                         │
          ▼                    ▼                         │
┌──────────────────┐  ┌──────────────────────────┐      │
│  MessageManager  │  │ Sequence Processing Task │      │
│                  │  │                          │      │
│  - Send emails   │  │  - Scheduler (every 3h)  │      │
│  - Draft CRUD    │  │  - Inbox scan            │──────┘
│                  │  │  - Calls process_pending │
└──────────────────┘  └──────────────────────────┘
                               │
                               ▼
                      ┌──────────────────┐
                      │ InboxMonitoring  │
                      └──────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                              DAOs                                    │
│         (sequences_dao, messages_dao, contact_relationships_dao)     │
└─────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         External Services                            │
│                    (Gmail API, Apollo API)                           │
└─────────────────────────────────────────────────────────────────────┘
```

### Cross-Manager Calls

| From | To | Method | When |
|------|-----|--------|------|
| SequenceManager (internal) | MessageManager | `create_enrollment_draft()` | Draft generation |
| Sequence Processing Task | SequenceManager | `process_pending_enrollments()` | Scheduler run |
| Sequence Processing Task | InboxMonitoring | `scan_user_inbox()` | Before processing |
| InboxMonitoring | SequenceManager | `advance_enrollment(RESPONSE_RECEIVED)` | When response detected |
| API Layer | SequenceManager | `handle_send_for_enrolled_contact()` | After sending (orchestrated by API) |

**Note**: MessageManager no longer calls SequenceManager - this coupling was removed. The API layer now orchestrates the send + enrollment check flow.

---

## Files Reference

| File | Purpose |
|------|---------|
| `sequence_manager.py` | Sequence CRUD, enrollment management, draft generation, default templates |
| `message_manager.py` | Email sending, draft management |
| `inbox_monitoring.py` | Response detection |
| `template_renderer.py` | Template variable substitution |
| `template_manager.py` | Template CRUD |
| `tasks/scheduler.py` | Scheduled task orchestration (includes `run_sequence_processing()`) |
