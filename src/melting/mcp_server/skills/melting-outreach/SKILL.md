---
name: melting-outreach
description: Reviews and refines outreach email drafts and drafts responses to new replies using Melting MCP tools. Activates when the user wants to review outreach, refine email drafts, respond to recruiter or contact replies, or manage their outreach inbox. Does not send emails — all output is saved as drafts for user review.
---

# Review Outreach

Review your entire outreach inbox — refine pending drafts and draft responses to new replies. All output is saved as drafts. No emails are sent.

## Prerequisites

1. Call `get_user_profile` to load your name, tone, pitch, and differentiators for personalization.
2. Call `get_outreach_inbox` to get pending drafts and new replies.

Print an overview:
```
Outreach inbox: N pending drafts, M new replies.
```

If both counts are zero, print "Inbox is clean — nothing to review!" and stop.

## Process Drafts and Replies

Group all items by company. For each company batch:

### 0. Load Company Context & Signals

Check for existing research and signals — do NOT generate new research (that's `melting-hunt`):
1. Call `get_company_report(company_id)` — if a report exists, note key talking points for personalization
2. Call `get_company_news(company_id)` — if recent articles exist, use them as conversation starters
3. Call `get_company_signals(company_id)` — if recent funding/hiring signals exist, extract **signal-based talking points**

**Signal-based talking points** — use the most recent, relevant signal as a conversation opener. Map signal types to natural openers:

| Signal Type | Example Talking Point |
|-------------|----------------------|
| Funding round | "Congrats on the Series B — exciting time to be scaling the team" |
| New hire (exec) | "Saw you just brought on [Name] as VP Eng — sounds like a big push on [area]" |
| Product launch | "The launch of [product] caught my eye — the approach to [detail] is really smart" |
| Expansion/office | "Congrats on the new [city] office — are you building out the engineering team there?" |
| Partnership | "The [partner] integration is a great move — I'd love to help build on that" |

**Priority:** Use the most recent signal (< 30 days). If multiple signals exist, pick the one most relevant to the contact's role. If no signals exist, fall back to company report or generic personalization — the emails still work fine.

### LinkedIn Warm-Up Check

Before refining email drafts, check if contacts should get a LinkedIn connection first:

1. For each contact with a pending **Step 1** draft (initial outreach):
   - Call `get_contact(contact_id)` — check if `linkedin_url` exists
   - Check if the draft is scheduled to send today or tomorrow
2. **If LinkedIn URL exists AND draft sends within 24 hours**:
   - Print: `💡 LinkedIn warm-up: Connect with [Name] on LinkedIn before sending → [linkedin_url]`
   - This is a **suggestion only** — the user connects manually. Don't delay the draft.
3. **If no LinkedIn URL or draft is further out**: Skip silently

The idea: a LinkedIn connection request 24 hours before a cold email makes the name familiar. The user acts on these suggestions at their discretion.

### Refine Pending Drafts

For each pending draft at this company:

1. Call `get_contact(contact_id)` to get the contact's name, title, and company
2. Call `get_contact_conversation(contact_id)` to see any prior messages in the thread
3. Review the existing draft subject and body
4. Refine the draft based on **which sequence step** it belongs to:

   **Step 1 (initial outreach):**
   - **Lead with a signal-based talking point** from Step 0 if one exists — this is the #1 personalization lever (e.g., "Congrats on the Series B" not "I like your company")
   - If no signal: reference the contact's role, background, or something specific about the company
   - Include the user's pitch and differentiators
   - Clear, low-friction ask (e.g., "Would you be open to a quick chat?")
   - Under 150 words

   **Step 2+ (follow-ups):**
   - Do NOT repeat the initial pitch — they already received it
   - Keep it short and light: "Just bumping this to the top of your inbox"
   - Optionally add one new piece of value (a relevant article, a new signal, a specific question)
   - Reference the previous message briefly, don't re-explain who you are
   - Under 100 words

   **General:**
   - Ensure tone matches the user's preferred tone from their profile
   - Ensure the subject line is specific and compelling
5. Call `save_message_draft(contact_id, subject, body)` with the refined content
6. Print: `[N/total] Contact Name @ Company — Draft refined`

### Draft Responses to New Replies

For each new reply from a contact at this company:

1. Call `get_contact_conversation(contact_id)` to see the full email thread
2. Analyze the reply — what did they say, what are they asking or offering?
3. Draft a response:
   - Acknowledge their message specifically
   - Match the tone of the conversation
   - If interested: propose a concrete next step (call, coffee, interview)
   - If declining: be gracious, keep the door open
   - If asking questions: answer directly and concisely
   - Weave in company context from Step 0 if relevant and natural
   - Keep responses under 100 words
4. Call `save_message_draft(contact_id, subject, body)` with the response
5. Print: `[N/total] Contact Name @ Company — Reply drafted`

## Response Tracking

After processing drafts and replies, show the overall outreach health across all active sequences:

1. Call `get_tracked_companies` then for each company with active outreach, call `get_enrolled_contacts(sequence_id)` to get enrollment statuses.
2. Categorize each contact:

| Status | Meaning |
|--------|---------|
| **Replied** | Contact responded — has entries in `new_replies` |
| **Sent, waiting** | Email sent, no reply yet |
| **Draft pending** | Draft created, not yet sent |
| **Paused/Unenrolled** | Removed from sequence |

3. Print a response tracker:

```
📊 Outreach Health:
  Replied: 3 contacts (John @ Stripe, Jane @ Linear, ...)
  Sent, waiting: 5 contacts
  Draft pending: 2 contacts
  Response rate: 37% (3/8 sent)
```

4. **Follow-up suggestions** — for contacts who were sent Step 1 more than 3 days ago with no reply:
   - Print: `⏰ Follow-up due: [Name] @ [Company] — sent Step 1 on [date], no reply`

## Summary

After processing all items, print:

### Action Summary

| # | Contact | Company | Type | Status |
|---|---------|---------|------|--------|
| 1 | John Smith | Stripe | Draft | Refined |
| 2 | Jane Doe | Linear | Reply | Response drafted |
| 3 | Bob Wilson | Figma | Draft | Refined |
| 4 | Sarah Lee | Notion | LinkedIn | Connect before emailing → [url] |

**Totals:** X drafts refined, Y replies drafted, Z LinkedIn warm-ups suggested

**Next step:** Review your drafts in the Melting UI or ask me to send specific ones.

## Execution Guidelines

- **Fully autonomous**: Process ALL drafts and replies without stopping. Never ask for per-item approval.
- **Does NOT send emails**: All output is saved as drafts only. The user reviews and sends.
- **Signal-first personalization**: Always lead with a signal-based talking point when one exists. Generic openers ("I admire your company") are a last resort.
- **LinkedIn is advisory**: Print LinkedIn warm-up suggestions but don't block on them. The user acts manually.
- **Response tracking**: Always show outreach health metrics and follow-up suggestions after processing.
- **Status updates**: Print one line per draft/reply as you complete it.
- **Resilient**: If a draft fails to save or a conversation can't be loaded, log it and continue.
- **Tone-aware**: Use the user's preferred tone from their profile (professional, casual, or friendly).
- **Concise**: Keep initial outreach under 150 words, follow-ups and replies under 100 words.
- **Summary table**: Always end with action summary, response tracker, and follow-up suggestions.
