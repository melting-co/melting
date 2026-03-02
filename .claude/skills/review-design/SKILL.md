---
name: review-design
description: Interactive walkthrough of design.md for user approval. Use after completing the design phase of spec-driven-dev.
---

# Review Design

STARTER_CHARACTER = 🔍

When starting, announce: "🔍 Using REVIEW-DESIGN skill — Walking through design"

## Dependency Check

Before anything else, verify design exists:
- Check for `design.md` in the spec folder
- If missing: **STOP** and tell the user: "No design.md found. Run `/spec-driven-dev` first."

## Process

### Step 1: Read Design

Read `design.md` and identify all sections.

### Step 2: Walk Through Each Section

Present each section one at a time and ask for confirmation:

1. **Technical Approach**
   - Present the technical approach
   - Ask: "Does this approach work? Any concerns?"
   - Wait for user response

2. **Architecture Decisions**
   - Present each decision with options considered and rationale
   - Ask: "Any concerns with these decisions?"
   - Wait for user response

3. **Data Model**
   - Present the data model
   - Ask: "Does this cover your needs?"
   - Wait for user response

4. **API Design**
   - Present endpoints, request/response shapes
   - Ask: "Any issues with the API design?"
   - Wait for user response

5. **Error Handling**
   - Present error handling approach
   - Ask: "Anything missing in error handling?"
   - Wait for user response

6. **Security Considerations**
   - Present security considerations
   - Ask: "Any security concerns not addressed?"
   - Wait for user response

### Step 3: Record Adjustments

For each change the user requests:
1. Update `design.md` inline with the adjustment
2. If `brainstorm/chunks/` exists in the spec folder:
   - Save a DECISION chunk recording the change
   - Use the standard chunk saving process: scan for highest ID, increment, write file
   - Type: DECISION
   - Content: what was changed and why
   - Context: "Decided during design review"

### Step 4: Final Confirmation

- Present a summary of all changes made
- Ask: "Design complete — ready to approve?"
- **Gate:** User must explicitly confirm "design complete" or equivalent

### Step 5: Mark as Approved

- Update the `Status` field in `design.md` from "Draft" to "Approved"
- Announce: "🔍 Design approved. Status updated to Approved."
- Suggest: "Run `/spec-driven-dev` to proceed with task breakdown, or start implementation."
