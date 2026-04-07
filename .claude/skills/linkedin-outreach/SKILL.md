---
name: linkedin-outreach
description: Send personalized LinkedIn connect requests. Enriches contact, verifies LinkedIn URL, crafts note, sends via Chrome extension.
---

# LinkedIn Outreach

Send a personalized LinkedIn connect request to a contact via the Chrome extension.

## Usage

```
/linkedin-outreach
```

## Prerequisites

- The Chrome extension must be connected (user logged into LinkedIn in the browser)
- The contact must already exist in the system (have a `contact_id`)

## Workflow

### Step 1: GATHER CONTEXT

Get the contact, their company, and any relevant job:

- `get_contact(contact_id=...)` — the person to connect with
- `get_company(company_id=...)` — their company
- Optionally `get_job(job_id=...)` if the user is pursuing a specific role

Review the contact's current data. Check the `enriched_at` field — if it's already populated, skip Step 2 (enrichment costs 1 Apollo credit).

### Step 2: ENRICH

If `enriched_at` is null, enrich the contact to populate LinkedIn URL, title, email, etc.:

```
enrich_contact(contact_id=...)
```

**Note:** This uses 1 Apollo credit. Only call if the contact has not been enriched yet.

### Step 3: VERIFY LINKEDIN URL

After enrichment, fetch the contact again to check the result:

```
get_contact(contact_id=...)
```

Check if `linkedin_url` is now populated.

- **If populated:** Continue to Step 4.
- **If not populated:** Tell the user that enrichment didn't find a LinkedIn URL. They'll need to provide one manually (or update the contact with one) before proceeding.

### Step 4: CHECK EXTENSION

Verify the Chrome extension is connected:

```
get_extension_status()
```

If the extension is not connected, tell the user to:
1. Open Chrome
2. Make sure they're logged into LinkedIn
3. Click the Melting extension icon to connect

Do not proceed until the extension is connected.

### Step 5: CRAFT NOTE

Write a personalized connect note. **Hard limit: 300 characters** (LinkedIn's standard connect note size).

The note should:
- Reference something specific about the contact's role or company
- Mention why the user is reaching out (job interest, shared background, etc.)
- Sound natural and concise — not templated or robotic
- Stay well under 300 characters

Use context from the contact, company, and job data gathered in Step 1.

### Step 6: SEND

Show the drafted note to the user and ask for approval. Let them edit if they want.

Once approved, send the connect request:

```
send_linkedin_connect(contact_id=..., linkedin_url=..., message=...)
```

### Step 7: REPORT

Confirm success or surface the error.

## Error Handling

| Error | Meaning | Action |
|-------|---------|--------|
| `already_pending` | Invitation was already sent to this person | Tell user — no action needed |
| `No Connect button found` | Contact is already a 1st-degree connection | Tell user they're already connected |
| Extension not connected | Chrome extension is not running | Ask user to open the extension |
| No `linkedin_url` after enrichment | Apollo didn't find a LinkedIn profile | Ask user to provide the URL manually |

## Source Code

- LinkedIn tools: `src/melting/mcp_server/tools/linkedin_tools.py`
- LinkedIn manager: `src/melting/core/linkedin_manager.py`
- Extension websocket: `src/melting/infra/extension_websocket.py`
- Extension background: `extension/src/background/linkedin-ops.js`
