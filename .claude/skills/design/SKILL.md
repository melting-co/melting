---
name: design
description: Use after requirements are approved to produce design.md. Dispatches scout subagents to explore the codebase, then writes a design doc covering approach, data model, API, and error handling.
---

# Design

STARTER_CHARACTER = 🏛️

When starting, announce: "🏛️ Using DESIGN skill — Designing the solution"

## Dependency Check

### Locate Active Spec

> **Locate active spec:** Read `.claude/references/locate-spec.md` for the standard pattern. Sets `${SPEC_DIR}` based on current branch.

- Check for `requirements.md` in `${SPEC_DIR}`
- Verify Status is "Approved"
- If missing or not approved: **STOP** and tell the user: "No approved requirements.md found. Run `/review-requirements` first."

## Step 1: Research

Use scout subagents to explore — do NOT read all the code yourself.

1. **Architecture scout** — "How is the codebase organized? Where would this feature fit?"
2. **Related code scout** — "What existing code, models, and services does this need to work with?"

Read `agent_docs/index.md` and applicable convention docs.

Present a brief research summary before designing. Wait for user confirmation.

## Step 2: Write design.md

Use `specs/_templates/design.md` as the structure. Fill in:

- **Technical Approach** — one paragraph overview
- **Architecture Decisions** — table: decision, options, choice, rationale
- **Data Model** — new/modified tables (if any)
- **API Design** — new/modified endpoints (if any)
- **Error Handling** — failure modes and recovery
- **Security Considerations** — auth, validation, data exposure

Set status to "Draft".

## Step 3: Present for Review

- Show the complete design.md
- Highlight risky areas or tradeoffs
- **Do not auto-advance** — wait for the user

**Completion:**
- Announce: "🏛️ Design draft written to design.md"
- Suggest: "Run `/review-design` to walk through and approve."
