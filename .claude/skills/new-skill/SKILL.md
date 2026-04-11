---
name: new-skill
description: Create a new repeatable workflow skill. Use when a pattern has been done 2-3+ times and would benefit from codified steps to avoid mistakes.
---

# Create a New Skill

STARTER_CHARACTER = 🧩

When starting, announce: "🧩 Using NEW-SKILL — Creating a new workflow skill"

## When to Create a Skill

A pattern deserves a skill when it:
- Has been done 2-3+ times in the project
- Follows a consistent sequence each time
- Would benefit from step-by-step guidance to avoid mistakes

## Process

### Step 1: Identify the Pattern

Ask: What workflow is this skill for? Look at 2-3 existing examples in the codebase to extract the repeatable structure.

### Step 2: Create the Skill File

Create `.claude/skills/{skill-name}/SKILL.md` using this structure:

```markdown
---
name: {skill-name}
description: Use when {trigger condition}. {One-line summary of what it does}.
---

# {Skill Title}

STARTER_CHARACTER = {emoji}

When starting, announce: "{emoji} Using {SKILL-NAME} skill — {action}"

## Pre-check

1. Read `agent_docs/index.md` for routing table
2. Read `agent_docs/{relevant-doc}.md` for domain conventions
3. **Read 2-3 existing examples** of this pattern in the codebase — match them exactly

## Core Principles

{List 3-5 rules that apply every time this workflow runs}

## Process

### Step 1: {First step name}

{What to do, what to check, what to produce}

### Step 2: {Second step name}

{What to do, what to check, what to produce}

## Common Mistakes

- {Mistake 1 — what people get wrong}
- {Mistake 2}

## Checklist

Before marking complete:
- [ ] {Criterion 1}
- [ ] {Criterion 2}
- [ ] Matches existing patterns in codebase
- [ ] Tests pass
```

### Step 3: Verify

- Confirm the skill appears in the skill list (auto-detected from the directory)
- No additional registration needed
