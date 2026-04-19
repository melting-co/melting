# Outreach Module

Message orchestration, sequences, and channel dispatch. Handles all contact outreach — drafting, sending, inbox processing, and multi-step sequence campaigns.

## Architecture

```
OutreachManager (orchestrator)
    ├── SequenceManager        # Sequence CRUD + enrollment state machine
    ├── TemplateManager        # Template CRUD, variable extraction
    ├── TemplateRenderer       # {{variable}} substitution + preview
    └── ChannelRegistry        # Channel dispatch (email, future: LinkedIn, SMS)
            └── EmailHandler   # Gmail API send/poll
```

`OutreachManager` is the entry point for all outreach operations. It composes the other managers and the channel registry — routes call `outreach_manager`, never the sub-managers directly.

## Flow Rules

First-contact outreach **must** go through a sequence. The outreach manager enforces two gates:

### Outreach Gate (`_check_outreach_allowed`)

Applied to `send_message` and `save_draft`. Rejects one-off sends when the contact has:
- No active sequence enrollment
- No prior email threads
- No `external_thread_id` (reply context)

Error: "First-contact outreach requires a sequence. Create a sequence and enroll {contact} before {action}."

Bypass conditions (any one allows the operation):
1. `external_thread_id` provided (replying to existing thread)
2. Contact is enrolled in an active sequence (`enrollment_status` not null/unenrolled)
3. Contact has prior sent threads in `outreach_messages`

### Re-enrollment Guard

Applied to `enroll_contact`. When a contact already has a `sequence_id`:
- If `times_contacted > 0` — **rejected**. Contact already received outreach; follow up via thread reply or one-off email instead.
- If `times_contacted == 0` — **auto-unenrolls** the old sequence, then proceeds with new enrollment.

## Gmail Dependency

Outreach requires a connected Gmail account. No fallback — missing credentials fail fast.

1. User connects Gmail via OAuth (scopes: `gmail.send`, `gmail.readonly`, `userinfo.email`)
2. Access + refresh tokens stored encrypted in `users.gmail` JSONB
3. Before every send/draft, `EmailChannelHandler.check_auth()` validates credentials via `user_manager.get_valid_gmail_credentials()`
4. Tokens auto-refresh when within 5 minutes of expiry; revoked tokens clear credentials so the connect flow reappears

## Gmail API — Messages and Threads

The system reads and writes Gmail via `connectors/gmail_client.py`:

**Sending**: Builds MIME multipart messages (`MIMEMultipart("mixed")`) with HTML body + optional attachments. Base64-encodes and sends via Gmail API. Thread continuity maintained by passing `threadId` on replies.

**Inbox polling**: `list_messages()` queries Gmail with `in:inbox newer_than:24h`, returns message metadata (id, threadId). For each message in tracked threads, `get_message(format="full")` fetches the complete MIME structure.

**MIME parsing**:
- **Headers**: Extracts `from`, `to`, `subject`, `date` from `payload.headers`
- **Body**: Walks the MIME tree for `text/plain` parts — handles simple payloads, multipart, and nested parts. Base64-decodes body data. Capped at 5000 chars.
- **Attachments**: Inbound attachment metadata is available in MIME parts but not stored — outbound attachments are one-shot (see Attachments section)

## Sequence Lifecycle

```
enroll_contact()
    → render step 1 template → create draft message
    → set enrollment_status = draft_pending

User reviews/edits draft → send_message()
    → detect draft_pending → send via channel
    → set enrollment_status = awaiting_response
    → schedule next_step_at based on step delay

On response:
    → inbox poll detects reply in tracked thread
    → records inbound message, sets enrollment_status = responded
    → deletes pending draft (if any), sets temperature to "warm"
    → emits ContactResponded event

On no response (next_step_at reached):
    → advance_to_next_step() renders next template → new draft
    → enrollment_status back to draft_pending
    → if no more steps → mark_exhausted(), activity: "Sequence completed (no response)"
```

### Enrollment Status

```
draft_pending → awaiting_response → responded (contact replied — terminal)
             → paused → (resume → draft_pending)
             → NULL (exhausted all steps / unenrolled)
```

## Attachments

Attachments flow through as in-memory bytes — they are **not persisted** after sending.

- `Attachment` dataclass (`channels/protocol.py`): `filename`, `data` (bytes), `content_type`
- Resume attachments: when `attach_resume=True`, `_fetch_resume_for_attachment()` downloads the PDF from GCS via `gcs_client.download_blob()`
- `EmailChannelHandler.send()` converts to Gmail API format, builds `MIMEApplication` parts with `Content-Disposition: attachment`
- Outbound only — inbound attachment metadata is visible in MIME parts but not downloaded or stored

## Channel System

Channels implement the `ChannelHandler` protocol (`channels/protocol.py`):

```python
class ChannelHandler(Protocol):
    async def check_auth(self, user_id: str) -> bool: ...
    async def send(self, user_id, to, subject, body, thread_id?, attachments?) -> SendResult: ...
    async def poll_inbox(self, user_id, thread_ids) -> list[InboundMessage]: ...
```

`ChannelRegistry` maps channel names to handlers. Currently only `email` is registered (via `EmailChannelHandler` wrapping Gmail API).

## Templates

- User-owned, no system templates
- `{{variable.name}}` placeholder syntax (e.g., `{{contact.first_name}}`, `{{company.name}}`)
- `TemplateRenderer` resolves placeholders against contact/company/job/user data
- Variables auto-extracted on save

## Files

| File | Purpose |
|------|---------|
| `outreach_manager.py` | Orchestrator — message CRUD, send, draft, inbox, flow gates |
| `sequence_manager.py` | Sequence CRUD, enrollment state machine, advance/pause/resume |
| `template_manager.py` | Template CRUD, variable extraction, duplication |
| `template_renderer.py` | `{{variable}}` substitution, preview, placeholder listing |
| `channels/protocol.py` | `ChannelHandler` protocol + shared data types |
| `channels/registry.py` | Maps channel names to handler implementations |
| `channels/email_handler.py` | Gmail API — send, poll inbox, auth check |

## Related Files

| File | Relationship |
|------|-------------|
| `dao/outreach_messages_dao.py` | Message persistence, thread queries |
| `dao/outreach_templates_dao.py` | Template persistence |
| `dao/contact_tracking_dao.py` | Enrollment state, sequence FK |
| `api/routes/outreach.py` | Template + draft + conversation endpoints |
| `api/routes/sequences.py` | Sequence CRUD endpoints |
| `api/routes/tracking/contacts.py` | Enroll/unenroll/send/draft endpoints |
| `mcp_server/tools/outreach_tools.py` | MCP tools for agent outreach |
| `mcp_server/tools/sequence_tools.py` | MCP tools for sequence management |
