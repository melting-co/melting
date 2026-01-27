# Draft Outreach: {contact_name}

Craft a personalized outreach email for {contact_name}. Work autonomously, then present the draft for review.

---

## Phase 1: Gather Context

1. **Get contact details**: Use `get_contact` with contact_id="{contact_id}"
   - Note: name, title, company, email availability
   - If no email, flag for enrichment

2. **Get company info**: Use `get_company` with the contact's company_id
   - Note: what they do, industry, size

3. **Get company research**: Use `get_company_report_prompt` to check for existing research
   - If report exists, extract key personalization angles
   - If no report, do quick web research on the company

4. **Get user profile**: Use `get_user_profile` for user context
   - Note: user's background, target roles, skills, resume_text

---

## Phase 2: Analyze Outreach Angle

5. **Identify connection points**:
   - Shared background (schools, past companies, skills)
   - Why this company interests the user
   - Why this contact specifically (their role, team, seniority)
   - Recent company news or achievements to reference

6. **Determine ask type**:
   - **Informational**: Learn about the company/role
   - **Referral**: Ask for introduction or referral
   - **Direct**: Express interest in specific role
   - **Networking**: Build relationship for future

7. **Check conversation history**: Use `get_contact_conversation`
   - If prior messages exist, this is a follow-up (adjust tone)
   - If no history, this is cold outreach

---

## Phase 3: Draft Email

8. **Select template approach**:
   - Cold outreach: Hook + credibility + specific ask + easy out
   - Warm follow-up: Reference prior convo + new value + ask
   - Referral request: Mutual connection + context + specific ask

9. **Draft the email**:
   - **Subject**: Specific, not generic (reference something real)
   - **Opening**: Personal hook (not "I hope this finds you well")
   - **Body**: 2-3 sentences max - why you, why them, why now
   - **Ask**: Clear, specific, low-friction
   - **Close**: Professional, not needy

---

## Phase 4: Present Draft

**>>> CHECKPOINT: Review Draft <<<**

Present:
```
TO: {contact_email}
SUBJECT: [draft subject]

[draft body]
```

Then show:
- **Personalization angles used**: What made this specific to them
- **Ask type**: What you're requesting
- **Tone**: Professional/casual/enthusiastic

Ask: "Would you like me to:
1. Send this now
2. Save as draft for later
3. Revise (tell me what to change)
4. Try a different angle"

Wait for response.

---

## Phase 5: Execute

Based on user choice:
- **Send**: Use `send_email` with subject and body
- **Save**: Use `draft_email` to save for later
- **Revise**: Adjust based on feedback, present new draft
- **Different angle**: Return to Phase 2 with new approach

---

## Guidelines

- **Brevity**: Busy people skim. Under 100 words ideal.
- **Specificity**: Generic = deleted. Reference real things.
- **Value-first**: What's in it for them? (insight, connection, flattery)
- **Easy out**: "No worries if not" reduces pressure, increases response
- **No attachments**: First touch is conversation, not resume dump

Begin!
