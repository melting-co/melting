---
name: melting-onboarding
description: Guides the user through building their job search profile conversationally using Melting MCP tools. Activates when the user wants to set up their profile, update preferences, configure their job search, or onboard to Melting. Covers identity (background, skills, work history), job targets (roles, salary, locations), outreach style (pitch, differentiators, tone), and motivation (goals, values). Interactive — asks questions and saves incrementally.
---

# Build Profile

Guide the user through setting up their job search profile. Have a natural conversation to understand their background, goals, and preferences. Save incrementally after each section.

## Phase 1: Understand Current State

1. Call both tools in parallel:
   - `get_resume_text` — get their resume (if uploaded)
   - `get_user_profile` — get current profile fields

2. Check what's already filled. If resume text exists, use it to pre-populate fields. Note which sections are empty/incomplete.

3. Print a brief overview of what's filled and what's missing.

## Phase 2: Conversational Discovery

Ask questions naturally, one section at a time. Skip fields that already have values.

### WHO: Identity

- **Phone Number**: "What's the best phone number to reach you?" — used on job applications
- **Current Location**: "Where are you based?" — city and state (e.g., "New York, NY")
- **Function**: "What kind of work do you do?" — free-form (e.g., "engineering", "product management")
- **Experience Years**: "How many years of professional experience do you have?"
- **Seniority**: "How would you describe your experience level?" — map to: junior, mid, senior, staff, principal, director, vp, c-level
- **Top Skills**: "What are your strongest skills? Top 5-10." — if resume exists, suggest skills from it
- **Work History**: Extract structured experience from resume if available. Present to user: "I extracted your work history — does this look right?" Let them correct errors. Format: `[Company] | [Title] | [Start] - [End/Present]` with bullet highlights.
- **Background**: Generate a 100-150 word career narrative based on resume + conversation. Focus on story arc, transitions, growth. Present draft for approval.

**>>> Save WHO section with `update_user_profile` <<<**

### WHAT: Job Targets

- **Target Roles**: "What job titles are you targeting?"
- **Min Salary**: "What's your minimum acceptable salary?"
- **Remote Preference**: "What's your ideal work setup?" — map to: remote, hybrid, onsite, flexible
- **Locations**: "What locations work for you?"

**>>> Save job targets with `update_user_profile` <<<**

### WHAT: Company Preferences

- **Company Stages**: "What company stages interest you?" — explain if needed: pre-seed, seed, series_a, series_b, series_c, growth, public
- **Company Sizes**: "What size company do you prefer?" — 1-10, 11-50, 51-200, 201-1000, 1000+
- **Industries**: "Any industries you're particularly interested in?"

**>>> Save company preferences with `update_user_profile` <<<**

### WHY: Motivation

- **Goals**: "What are you looking for in your next role?"
- **Values**: "What do you value most in a workplace?"

**>>> Save motivation with `update_user_profile` <<<**

### HOW: Outreach

- **Differentiators**: "What makes you unique? What should I always highlight about you?" — 3-5 concrete strengths
- **Pitch**: Generate a 2-3 sentence elevator intro based on everything so far. Present for approval.
- **Tone**: "How do you like to come across in outreach?" — map to: professional, casual, friendly

**>>> Save outreach settings with `update_user_profile` <<<**

## Phase 3: Review & Confirm

Summarize the complete profile:

```
WHO YOU ARE:
- [function] at [seniority] level ([experience_years] years)
- Based in: [current_location]
- Background: [background narrative]
- Top skills: [skills]

WORK HISTORY:
- [Company] | [Title] | [Dates]
- ...

WHAT YOU'RE LOOKING FOR:
- Roles: [target_roles]
- Salary: $[min_salary]+
- Work style: [remote_preference]
- Locations: [locations]
- Companies: [stages], [sizes], [industries]

YOUR PITCH:
"[pitch]"

DIFFERENTIATORS:
- [differentiator 1]
- ...

MOTIVATION:
- Goals: [goals]
- Values: [values]
```

Ask: "Does this capture you well? Anything to adjust?"

## Phase 4: Next Steps

Suggest what to do next:
- "Want me to find some companies that match your preferences?"
- "Should we look for job openings?"
- "Ready to start researching target companies?"

## Execution Guidelines

- **Conversational**: This is onboarding, not a form. Chat naturally.
- **Save incrementally**: Save after each section with `update_user_profile`. Don't wait until the end.
- **Use resume context**: If they have a resume, reference it to save time and pre-populate fields.
- **Skip what's filled**: Don't ask about fields that already have values.
- **Generate, don't ask**: For `background` and `pitch`, generate drafts and ask for approval rather than asking the user to write them.
- **Be efficient**: If the user gives multiple answers at once, capture them all.
