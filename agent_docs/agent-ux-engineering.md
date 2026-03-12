# AI Agent UX Engineering Guide

A comprehensive guide for QA, improving, and maintaining the Melting AI agent system (Claude + MCP + Skills).

## What This Work Is About

You're working on **AI Agent UX Engineering** — the discipline of making AI agents reliable, intuitive, and efficient. This involves:

1. **QA & Testing**: Finding bugs, edge cases, and UX friction in the agent experience
2. **Skill Engineering**: Improving the prompt-based workflows that guide Claude's behavior
3. **Tool Optimization**: Improving MCP tool docstrings, error handling, and response design
4. **Context Window Management**: Minimizing token usage while preserving necessary context

This is a blend of **prompt engineering**, **developer experience (DX)**, and **QA** — applied to AI systems.

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Claude Desktop / Claude Code             │
│              (LLM with skills, context window, tools)           │
└─────────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
     ┌─────────────┐   ┌─────────────┐   ┌─────────────┐
     │   Skills    │   │  MCP Tools  │   │  Subagents  │
     │ (.claude/)  │   │ (31 tools)  │   │ (3 agents)  │
     └─────────────┘   └─────────────┘   └─────────────┘
              │               │               │
              └───────────────┼───────────────┘
                              ▼
                    ┌─────────────────┐
                    │  FastAPI Backend │
                    │   (Managers)     │
                    └─────────────────┘
```

### Three Layers to Understand

| Layer | What It Does | Where It Lives |
|-------|--------------|----------------|
| **Skills** | High-level workflows and procedures | `.claude/skills/*/SKILL.md` |
| **MCP Tools** | Atomic operations (CRUD, search, discovery) | `src/melting/mcp_server/tools/` |
| **Context Management** | Session persistence, subagent delegation | `.claude/agents/`, `specs/` |

---

## The MCP Server (31 Tools)

### Location
`src/melting/mcp_server/`

### Tool Categories

| Category | Tools | Purpose |
|----------|-------|---------|
| **Company** | 10 | Search, track, reports, news, signals |
| **Job** | 8 | Track, discover, get details, save |
| **Contact** | 6 | Track, enrich, discover, conversations |
| **Outreach** | 5 | Templates, drafts, email, sequences |
| **Signal** | 6 | Funding/hiring signals, hot companies |
| **Application** | 8 | Form filling, resumes, cover letters |
| **User** | 3 | Profile, resume text, preferences |

### Key Files

| File | Purpose |
|------|---------|
| `app.py` | Server setup, middleware, error handling |
| `auth.py` | Authentication (`get_current_user_id`) |
| `tools/*.py` | Tool implementations |
| `models/*.py` | Response models (what Claude sees) |
| `validation/` | Input validation, size limits |
| `README.md` | Architecture documentation |

### Tool Anatomy

```python
@mcp.tool
async def search_companies(
    query: Annotated[str, Field(description="Company name or keywords")],
    include_apollo: Annotated[bool, Field(description="Search Apollo API")] = False,
    user_id: str = Depends(get_current_user_id),  # Hidden from Claude
) -> CompanyListResult:
    """
    Search for companies by name or keywords.

    WORKFLOW:
    1. Search local database first
    2. If include_apollo=True, also search Apollo API (uses credits)

    IMPORTANT: Results are sorted by relevance. Use get_company for full details.
    """
    results = await company_manager.search(query, limit=20, include_apollo=include_apollo)
    return CompanyListResult(companies=[CompanySummary.from_result(r) for r in results])
```

### What Makes a Good Tool Docstring

1. **One-line summary** — What does this tool do?
2. **WORKFLOW section** — Numbered steps for multi-step operations
3. **IMPORTANT section** — Constraints, edge cases, prerequisites
4. **Parameter descriptions** — Clear via `Field(description="...")`
5. **Return type hints** — Explicit Pydantic models

---

## The Skills System (24 Skills)

### Location
`.claude/skills/*/SKILL.md`

### Skill Categories

**Workflow & Planning:**
- `/brainstorm` — 3-phase exploration (discussion → exploration → evaluation)
- `/spec-driven-dev` — Requirements → design → tasks pipeline
- `/new-issue` — Create spec folder for new work
- `/synthesize` — Convert brainstorm to requirements
- `/review-requirements`, `/review-design` — User approval gates

**Implementation:**
- `/tdd` — Test-driven development workflow
- `/fix` — Debug and fix bugs
- `/debugging` — Error analysis
- `/refactoring` — Code improvements

**Patterns:**
- `/api-endpoints` — FastAPI route patterns
- `/dao-patterns` — Database access patterns
- `/exception-handling` — Exception usage
- `/code-quality` — Anti-patterns reference

**QA & Validation:**
- `/qa` — Post-implementation validation
- `/deviation` — Log spec divergences

### Skill Anatomy

```markdown
---
name: skill-name
description: One-line description (used for auto-loading)
tools: [Read, Grep, Glob, Bash]  # Optional tool restrictions
model: haiku                      # Optional model preference
---

# Skill Title

STARTER_CHARACTER = 🎯

When starting, announce: "[emoji] Using [SKILL NAME] skill"

## Phase 1: [Phase Name]

[Instructions for this phase]

### Gate Question
[How to know when to advance to next phase]

## Phase 2: [Phase Name]
...
```

### What Makes a Good Skill

1. **Clear phases** — Discrete steps with explicit gates
2. **Dependency checks** — Verify prerequisite files exist
3. **Templates** — Provide structure for outputs
4. **Verification steps** — Don't mark complete without proof
5. **Context awareness** — Reference spec folders, sessions

---

## Context Window Management

### The Problem
LLM reasoning degrades around 3,000 tokens. You need strategies to keep context lean while preserving necessary information.

### Our Solutions

#### 1. Spec Folder System
All work is organized in `specs/{issue}/`:

```
specs/issue-name/
├── requirements.md    # What we're building
├── design.md         # How we're building it
├── tasks.md          # Checklist of work items
├── deviations.md     # Changes from spec
├── sessions/         # Implementation session logs
└── brainstorm/       # Planning artifacts
```

**Why it helps:** Instead of keeping everything in context, Claude can read the relevant spec files on demand.

#### 2. Session Persistence
At ~70% context usage, save progress to `specs/{issue}/sessions/`:

```markdown
# Session: Implement Cache Layer
**Date:** 2025-03-07
**Branch:** feature/cache

## Summary
Implemented Redis cache layer for job listings.

## Key Decisions
- Chose Redis over Memcached for persistence
- TTL set to 1 hour for job data

## Open Questions
- How to handle cache invalidation on job updates?

## Next Steps
- [ ] Add cache invalidation
- [ ] Write integration tests
```

**Why it helps:** Session files are 40-128 lines vs. thousands of tokens in raw conversation.

#### 3. Subagent Delegation
Three custom agents offload focused work:

| Agent | Purpose | Use When |
|-------|---------|----------|
| `spec-loader` | Load spec files, return briefing | Resuming work on an issue |
| `pre-commit-reviewer` | Check staged changes for anti-patterns | Before committing |
| `pr-writer` | Generate PR description from specs | Creating pull requests |

**Why it helps:** Main context stays clean; subagents handle focused research.

#### 4. Observation Masking (External Pattern)
Instead of summarizing tool outputs (expensive), mask old outputs with placeholders. Recent research shows masking often outperforms summarization.

---

## QA Checklist

### MCP Tool QA

For each tool, verify:

- [ ] **Docstring quality**
  - One-line summary present?
  - WORKFLOW section for multi-step operations?
  - IMPORTANT section for constraints?
  - Parameter descriptions clear?

- [ ] **Error handling**
  - Returns appropriate error type on failure?
  - Error messages are user-safe (no internal details)?
  - ValidationException for input errors?

- [ ] **Response model**
  - Return type explicitly defined?
  - Response contains only user-visible fields?
  - Conversion methods (from_*) correct?

- [ ] **Edge cases**
  - Empty results handled?
  - Invalid IDs handled?
  - Rate limiting tested?

### Skill QA

For each skill, verify:

- [ ] **Structure**
  - YAML frontmatter complete?
  - Clear phase boundaries?
  - Gate questions present?

- [ ] **Dependencies**
  - Prerequisite files checked?
  - Spec folder created if needed?
  - Templates referenced correctly?

- [ ] **Outputs**
  - Files saved to correct locations?
  - Format matches templates?
  - Session persistence working?

- [ ] **UX Flow**
  - Announcement at start?
  - Progress communicated?
  - Completion clearly signaled?

### Context Window QA

- [ ] Session files created at ~70% usage?
- [ ] Spec-loader returns compact briefings?
- [ ] Subagents used for research tasks?
- [ ] Tool responses not overly verbose?

---

## Common Issues to Look For

### MCP Tool Issues

| Issue | Symptom | Fix |
|-------|---------|-----|
| Missing WORKFLOW | Claude doesn't know the right order | Add numbered steps |
| Unclear parameters | Claude passes wrong values | Improve Field descriptions |
| Verbose responses | Context fills quickly | Reduce response model fields |
| Silent failures | Tool returns empty, no error | Add explicit error responses |
| Missing prerequisites | Tool fails unexpectedly | Document in IMPORTANT section |

### Skill Issues

| Issue | Symptom | Fix |
|-------|---------|-----|
| No phase gates | Claude rushes through | Add explicit gate questions |
| Missing dependency check | Fails on missing files | Add file existence checks |
| No verification step | Work marked done prematurely | Add "prove it works" requirement |
| Context not saved | Progress lost between sessions | Add session save triggers |
| Over-engineering | Simple tasks become complex | Simplify, remove unnecessary steps |

### Context Issues

| Issue | Symptom | Fix |
|-------|---------|-----|
| Context exhaustion | Claude forgets earlier work | Save sessions earlier |
| Redundant reads | Same files read multiple times | Use subagents, cache context |
| Verbose tool output | Quick context growth | Reduce response size |
| Missing session files | Can't resume work | Enforce `/save-history` |

---

## Improvement Opportunities

### Tool Docstrings
1. Audit all 31 tools for docstring quality
2. Add WORKFLOW sections where missing
3. Add IMPORTANT sections for constraints
4. Standardize parameter description format

### Response Models
1. Review `models/*.py` for unnecessary fields
2. Consider token-efficient summaries
3. Split heavy responses (like `get_resume_text`)

### Skills
1. Test each skill end-to-end
2. Verify phase gates work
3. Check session persistence
4. Ensure templates are up-to-date

### Context Management
1. Measure actual context usage per workflow
2. Identify high-context operations
3. Add observation masking where applicable
4. Improve spec-loader efficiency

---

## External Resources

### MCP Protocol
- [MCP Specification (Nov 2025)](https://modelcontextprotocol.io/specification/2025-11-25)
- [MCP Best Practices Guide](https://modelcontextprotocol.info/docs/best-practices/)
- [Tool Output Schemas (June 2025)](https://auth0.com/blog/mcp-specs-update-all-about-auth/)

### Context Engineering
- [Anthropic: Effective Context Engineering for AI Agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- [Context Engineering Guide](https://www.promptingguide.ai/guides/context-engineering-guide)
- [Context Window Management Strategies](https://www.getmaxim.ai/articles/context-window-management-strategies-for-long-context-ai-agents-and-chatbots/)
- [JetBrains: Smarter Context Management](https://blog.jetbrains.com/research/2025/12/efficient-context-management/)

### Claude Code Skills
- [Official Skills Documentation](https://code.claude.com/docs/en/skills)
- [Claude Code Customization Guide](https://alexop.dev/posts/claude-code-customization-guide-claudemd-skills-subagents/)
- [Inside Claude Code Skills](https://mikhail.io/2025/10/claude-code-skills/)
- [Awesome Claude Code (GitHub)](https://github.com/hesreallyhim/awesome-claude-code)

### AI Agent QA
- [Building AI QA Engineer with Claude Code](https://alexop.dev/posts/building_ai_qa_engineer_claude_code_playwright/)
- [Isolated Specification Testing](https://www.codecentric.de/en/knowledge-hub/blog/dont-let-your-ai-cheat-isolated-specification-testing-with-claude-code)

### Context Optimization Research
- [Less is More: Optimizing Function Calling](https://arxiv.org/html/2411.15399v1)
- [ACON: Context Compression for Long-Horizon Agents](https://arxiv.org/pdf/2510.00615)
- [Trajectory Reduction for Agent Systems](https://arxiv.org/pdf/2509.23586)

---

## Codebase Reference

### Key Locations

| What | Where |
|------|-------|
| MCP Server | `src/melting/mcp_server/` |
| MCP Tools | `src/melting/mcp_server/tools/` |
| Response Models | `src/melting/mcp_server/models/` |
| Skills | `.claude/skills/*/SKILL.md` |
| Subagents | `.claude/agents/` |
| Commands | `.claude/commands/` |
| Hooks | `.claude/hooks/` |
| Settings | `.claude/settings.json` |
| Spec Templates | `specs/_templates/` |
| Project Instructions | `CLAUDE.md` |
| Documentation | `agent_docs/` |

### Testing the System

```bash
# Start dev server
source venv/bin/activate
./scripts/run_dev_server.sh

# Run tests
./tests/run_tests.sh

# Check MCP-specific tests
./tests/run_tests.sh --test mcp

# View logs
tail -100 logs/server.log
```

### Testing Skills

1. Start a new Claude Code session
2. Invoke the skill: `/skill-name`
3. Follow the workflow, verify:
   - Correct announcement at start
   - Phase gates work
   - Files created in correct locations
   - Session saved when needed

### Testing MCP Tools

1. Use Claude Desktop with Melting MCP connected
2. Ask Claude to use specific tools
3. Verify:
   - Tool executes successfully
   - Response makes sense
   - Error cases handled gracefully
   - Claude understands next steps

---

## Workflow for Improvements

1. **Identify**: Find an issue (bug, UX friction, missing feature)
2. **Spec**: Create `specs/{issue}/` folder with requirements
3. **Design**: Write design.md with approach
4. **Implement**: Fix the tool/skill/system
5. **Test**: Verify the fix works end-to-end
6. **Document**: Update relevant docs

Follow `/spec-driven-dev` workflow for non-trivial changes.

---

## Success Metrics

- **Tool success rate**: % of tool calls that succeed
- **Context efficiency**: Tokens used per workflow completion
- **Session continuity**: Can work resume after save/reload?
- **Skill completion**: Do skills reach their end state?
- **Error clarity**: Are error messages actionable?

---

## Getting Started

1. Read this document fully
2. Read `CLAUDE.md` for project context
3. Read `agent_docs/code-quality.md` for anti-patterns
4. Pick one tool or skill to audit
5. Follow the QA checklist
6. Document findings
7. Propose improvements
