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

### 0. Load Company Context (opportunistic)

Check for existing research and signals — do NOT generate new research (that's `melting-hunt`):
1. Call `get_company_report(company_id)` — if a report exists, note key talking points for personalization
2. Call `get_company_news(company_id)` — if recent articles exist, use them as conversation starters
3. Call `get_company_signals(company_id)` — if recent funding/hiring signals exist, reference them naturally

This context is optional. If nothing exists, proceed without it — the emails still work fine.

### Refine Pending Drafts

For each pending draft at this company:

1. Call `get_contact(contact_id)` to get the contact's name, title, and company
2. Call `get_contact_conversation(contact_id)` to see any prior messages in the thread
3. Review the existing draft subject and body
4. Refine the draft based on **which sequence step** it belongs to:

   **Step 1 (initial outreach):**
   - Personalized introduction — reference the contact's role, background, or something specific about the company
   - Weave in company context from Step 0 (news, funding, product) as a natural conversation starter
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

## Summary

After processing all items, print a summary table:

| # | Contact | Company | Type | Status |
|---|---------|---------|------|--------|
| 1 | John Smith | Stripe | Draft | Refined |
| 2 | Jane Doe | Linear | Reply | Response drafted |
| 3 | Bob Wilson | Figma | Draft | Refined |

**Totals:** X drafts refined, Y replies drafted

**Next step:** Review your drafts in the Melting UI or ask me to send specific ones.

## Execution Guidelines

- **Fully autonomous**: Process ALL drafts and replies without stopping. Never ask for per-item approval.
- **Does NOT send emails**: All output is saved as drafts only. The user reviews and sends.
- **Status updates**: Print one line per draft/reply as you complete it.
- **Resilient**: If a draft fails to save or a conversation can't be loaded, log it and continue.
- **Tone-aware**: Use the user's preferred tone from their profile (professional, casual, or friendly).
- **Concise**: Keep initial outreach under 150 words, follow-ups and replies under 100 words.
- **Summary table**: Always end with formatted results and totals.
