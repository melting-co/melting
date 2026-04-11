# Melting AI Layer — Design Principles

Guidelines for building and maintaining the MCP tools, skills, and workflows that make Melting's AI agent experience reliable.

## Tool Design

MCP tools are the atomic operations Claude uses to interact with Melting. They live in `src/melting/mcp_server/tools/`.

### Docstring Contract

Every tool docstring must answer three questions for Claude:

1. **What does this do?** — One-line summary
2. **How do I use it?** — WORKFLOW section with numbered steps (for multi-step operations)
3. **What should I watch out for?** — IMPORTANT section for constraints, prerequisites, credit usage

```python
@mcp.tool
async def discover_contacts(
    company_id: Annotated[str, Field(description="Company UUID")],
    ...
) -> ContactListResult:
    """
    Search Apollo for contacts at a company.

    WORKFLOW:
    1. Checks if contacts were already discovered (returns cached if recent)
    2. Searches Apollo API (uses credits)
    3. Saves contacts to database

    IMPORTANT: Uses Apollo API credits. Check get_company first — if contacts
    were recently discovered, no need to call this again.
    """
```

### Parameter Clarity

- Use `Field(description="...")` on every parameter — this is what Claude reads to decide what to pass
- Description should state what the value represents, not just the type
- Default values should be the common case so Claude doesn't have to specify them

### Response Design

Responses directly impact context window usage. Every field Claude doesn't need is wasted tokens.

- Return only fields Claude needs for the next decision
- Use summary models for lists, detail models for single items
- Include `next_steps` or `hint` fields when the tool result implies a follow-up action
- Pagination: return `total_count` so Claude knows if there's more

### Error Surfacing

Claude can only recover from errors it understands. MCP tool errors must be:

- **Specific** — "Company not found" not "Operation failed"
- **Actionable** — tell Claude what to do next ("Try search_companies first")
- **Typed** — use the exception hierarchy (`ValidationException` for bad input, `ResourceNotFoundException` for missing entities) so the error category is clear

Raise exceptions instead of returning error dicts. The middleware in `app.py` converts Melting exceptions to `ToolError` with user-safe messages. Some tools still return `{"error": "..."}` dicts — these should be migrated to exceptions.

## Tool Consistency

### Category Structure

Tools are organized by domain. Each domain follows the same CRUD+ pattern:

| Pattern | Convention | Example |
|---------|-----------|---------|
| List tracked | `get_tracked_{entities}` | `get_tracked_jobs` |
| Get single | `get_{entity}` | `get_job` |
| Create/track | `create_{entity}` or verb | `create_company`, `schedule_interview` |
| Update | `update_{entity}` | `update_contact` |
| Delete | `delete_{entity}` | `delete_task` |
| Discovery | `discover_{entities}` | `discover_contacts` |
| Company-scoped | `get_company_{entities}` | `get_company_jobs` |

### Naming

- Tool names are `snake_case` verbs: `get_`, `create_`, `update_`, `delete_`, `save_`, `send_`, `discover_`, `search_`
- Parameters use the same names across tools: `company_id`, `job_id`, `contact_id`, `user_id`
- Status/enum values are consistent: job status is always `saved/applied/interviewing/offer/rejected/withdrawn`

### Two-Step Context/Save Pattern

For AI-generated content (resumes, cover letters, reports), tools follow a consistent two-step flow:

1. `get_{thing}_context` — returns all inputs Claude needs to generate content
2. `save_{thing}` — validates and persists what Claude produced

This keeps generation in Claude's hands (better quality) while keeping validation in the backend (consistency).

## Skill Design

Skills are prompt-based workflows in `.claude/skills/*/SKILL.md` that guide Claude through multi-step processes using MCP tools.

### When to Create a Skill

Create a skill when a workflow:
- Has 3+ steps that must happen in order
- Needs specific MCP tools called in sequence
- Would otherwise require the user to prompt each step manually
- Benefits from phase gates (checkpoints before proceeding)

Don't create a skill for one-off operations or simple CRUD — the tools handle those directly.

### Skill Structure

```markdown
---
name: skill-name
description: One-line description (used for auto-loading)
tools: [Read, Grep, Glob, Bash]  # Optional tool restrictions
model: haiku                      # Optional model preference
---

# Skill Title

## Phase 1: [Gather Context]
[What to read/fetch before acting]

### Gate: [What must be true before Phase 2]

## Phase 2: [Execute]
[What to do with the context]

### Gate: [What must be true before Phase 3]

## Phase 3: [Verify]
[How to confirm the work is correct]
```

### Skill Principles

- **Phases have gates** — explicit conditions that must hold before advancing
- **Check dependencies first** — verify prerequisite files/data exist before doing work
- **Produce artifacts** — skills write to `specs/` or other durable locations, not just conversation
- **End with verification** — never mark complete without proving correctness

## Context Efficiency

The AI layer's biggest constraint is context window size. Every tool response, skill prompt, and error message consumes tokens.

### Tool Response Sizing

| Situation | Approach |
|-----------|----------|
| List of entities | Return summary fields only (id, name, status) |
| Single entity detail | Return full fields |
| Search results | Cap at 10-20 results, include total count |
| Large text (resume, report) | Truncate or paginate |

### Skill Prompts

- Keep skill files under 150 lines — longer skills should be split
- Reference external docs by path instead of inlining content
- Use templates for outputs so Claude doesn't have to invent structure

## QA Checklists

### MCP Tool QA

For each tool, verify:

- [ ] **Docstring quality**
  - One-line summary present?
  - WORKFLOW section for multi-step operations?
  - IMPORTANT section for constraints?
  - Parameter descriptions clear?

- [ ] **Error handling**
  - Returns appropriate exception type on failure?
  - Error messages are actionable (not generic)?
  - ValidationException for input errors?

- [ ] **Response model**
  - Return type explicitly defined?
  - Response contains only fields Claude needs?
  - No unnecessary nesting or verbose structures?

- [ ] **Consistency**
  - Naming follows conventions (get_, create_, update_)?
  - Parameters named consistently with other tools?
  - Status values match the domain's enum?

### Skill QA

For each skill, verify:

- [ ] **Structure**
  - YAML frontmatter complete?
  - Clear phase boundaries with gates?
  - Under 150 lines?

- [ ] **Dependencies**
  - Prerequisite files checked before work starts?
  - Spec folder referenced correctly?

- [ ] **Outputs**
  - Files saved to correct locations?
  - Format matches templates?

- [ ] **UX Flow**
  - Announcement at start?
  - Progress communicated at milestones?
  - Completion clearly signaled?

## Common Issues

### Tool Issues

| Issue | Symptom | Fix |
|-------|---------|-----|
| Missing WORKFLOW | Claude doesn't know the right order | Add numbered steps to docstring |
| Unclear parameters | Claude passes wrong values | Improve Field descriptions |
| Verbose responses | Context fills quickly | Reduce response model fields |
| Silent failures | Tool returns empty, no error | Raise exceptions instead of returning empty |
| Missing prerequisites | Tool fails unexpectedly | Document in IMPORTANT section |
| Inconsistent naming | Claude guesses wrong tool name | Follow naming conventions |

### Skill Issues

| Issue | Symptom | Fix |
|-------|---------|-----|
| No phase gates | Claude rushes through steps | Add explicit gate conditions |
| Missing dependency check | Fails on missing files | Add file existence checks in Phase 1 |
| No verification step | Work marked done prematurely | Add "prove it works" phase |
| Too long | Claude loses track mid-skill | Split into smaller skills or use subagents |

## Key Locations

| What | Where |
|------|-------|
| MCP Tools | `src/melting/mcp_server/tools/` |
| Tool validation | `src/melting/mcp_server/validation/` |
| MCP resources | `src/melting/mcp_server/resources/` |
| MCP prompts | `src/melting/mcp_server/prompts/` |
| Skills | `.claude/skills/*/SKILL.md` |
| Subagents | `.claude/agents/` |
| Hooks | `.claude/hooks/` |
| Settings | `.claude/settings.json` |
