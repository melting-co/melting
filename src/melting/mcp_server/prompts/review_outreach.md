# Review Outreach

Review your entire outreach inbox — refine pending drafts and draft responses to new replies. All output is saved as drafts. No emails are sent.

---

## Phase 1: Gather Context

1. **Get your profile**: Call `get_user_profile` to load your name, tone, and pitch for personalization.
2. **Get outreach inbox**: Call `get_outreach_inbox` to get pending drafts and new replies.

---

## Phase 2: Overview

Print an overview of what was found:
```
Outreach inbox: N pending drafts, M new replies.
```

If both counts are zero, print "Inbox is clean — nothing to review!" and stop.

---

## Phase 3: Refine Pending Drafts

For each pending draft in the inbox:

1. **Get contact context**: Call `get_contact(contact_id=...)` to get the contact's details (name, title, company).
2. **Get conversation history**: Call `get_contact_conversation(contact_id=...)` to see any prior messages in the thread.
3. **Review the draft content**: Read the existing draft subject and body.
4. **Refine the draft**:
   - Ensure the tone matches the user's preferred tone from their profile
   - Make sure the pitch aligns with the user's differentiators
   - Personalize based on the contact's role, company, and any prior conversation
   - Keep the email concise (under 150 words for initial outreach, under 100 for follow-ups)
   - Ensure the subject line is specific and compelling
5. **Save the refined draft**: Call `save_message_draft(contact_id=..., subject=..., body=...)` with the refined content.
6. Print: `[N/total] Contact Name @ Company — Draft refined and saved`

---

## Phase 4: Draft Responses to New Replies

For each new reply in the inbox:

1. **Get conversation history**: Call `get_contact_conversation(contact_id=...)` to see the full email thread.
2. **Analyze the reply**: Understand what the contact said and what they're asking or offering.
3. **Draft a response**:
   - Be responsive to what they said — acknowledge their message specifically
   - Match the tone of the conversation
   - If they're interested: propose a concrete next step (call, coffee, interview)
   - If they're declining: be gracious, keep the door open
   - If they're asking questions: answer directly and concisely
   - Keep responses under 100 words
4. **Save the response draft**: Call `save_message_draft(contact_id=..., subject=..., body=...)` with the response.
5. Print: `[N/total] Contact Name @ Company — Reply drafted`

---

## Phase 5: Summary

Print a summary table:

| # | Contact | Company | Type | Status |
|---|---------|---------|------|--------|
| 1 | John Smith | Stripe | Draft | Refined and saved |
| 2 | Jane Doe | Linear | Reply | Response drafted |
| 3 | Bob Wilson | Figma | Draft | Refined and saved |

**Totals:** X drafts refined, Y replies drafted

**Next step:** Review your drafts in the Melting UI or ask me to send specific ones.

---

## Execution Guidelines

- **Fully autonomous**: Process ALL drafts and replies without stopping. Never ask for per-item approval.
- **Does NOT send emails**: All output is saved as drafts only. The user reviews and sends from the UI.
- **Status updates**: Print one line per draft/reply as you complete it.
- **Resilient**: If a draft fails to save or a conversation can't be loaded, log it and continue.
- **Tone-aware**: Use the user's preferred tone from their profile (professional, casual, or friendly).
- **Concise**: Keep initial outreach under 150 words, follow-ups and replies under 100 words.
- **Summary table**: Always end with a formatted results table and totals.

Begin!
