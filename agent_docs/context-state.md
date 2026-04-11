# Context & State Management

How worktrees, subagents, and sessions manage state across conversations.

## Spec Folder

Every branch has a spec folder in `specs/{branch-name}/`. This is the anchor for all work state.

**Location resolution** (see `.claude/references/locate-spec.md`):
1. `.claude/active_spec` file → read path from it
2. `specs/${BRANCH}/` → use if exists
3. Neither → create `specs/${BRANCH}/sessions/` and write to `.claude/active_spec`

**Contents** (not all required — bare folder with `sessions/` is enough):

```
specs/{branch}/
├── requirements.md          # What we're building (from /synthesize)
├── design.md                # How we're building it (from /design)
├── tasks.md                 # Checklist of work items (from /tasks)
├── review_findings.md       # Findings from /review (written by reviewer agents)
├── qa_report.md             # Validation results (from /qa)
├── sessions/                # Session logs (from /save-history)
│   ├── 001_initial.md
│   ├── active.md            # Live decisions during current session
│   └── audit_{ppid}.jsonl   # Tool call audit log (from hook)
├── qa_debug_sessions/       # QA/debugging session logs
└── brainstorm/              # Planning artifacts (from /brainstorm)
    ├── checklist.md
    └── chunks/              # Individual brainstorm entries
```

## Session Logs

**Who writes:** `/save-history` skill (invoked by main agent at ~60% context or end of work).

**When:** At ~60% context usage, before starting a new chat, or after significant progress.

**Where:** `${SPEC_DIR}/sessions/{NNN}_{summary}.md`

**What's captured:**
- Summary (2-3 sentences)
- Key decisions with rationale
- File paths changed (not code)
- What did NOT work (critical for preventing re-attempts)
- Open questions and next steps

**Active session log:** Skills like `/tdd` write decisions to `${SPEC_DIR}/sessions/active.md` during work. `/save-history` incorporates and deletes this file.

## Audit Log

**Who writes:** `audit_log.py` PostToolUse hook — runs automatically after every tool call.

**When:** Every tool invocation during a conversation (async, never blocks).

**Where:** `${SPEC_DIR}/sessions/audit_{ppid}.jsonl` — parent PID identifies the conversation.

**Format:** JSONL, one entry per tool call:

```json
{"timestamp": "2026-04-08T...", "tool": "Read", "file": "/path/to/file"}
{"timestamp": "2026-04-08T...", "tool": "Bash", "command": "source venv/bin/activate && ..."}
{"timestamp": "2026-04-08T...", "tool": "Grep", "pattern": "some_pattern"}
```

**Fields logged:** `timestamp`, `tool` (always), `file` (if file_path in input), `command` (first 200 chars), `pattern` (if search).

**No-op when:** No `.claude/active_spec` exists or sessions dir is missing. Never fails — always exits 0.

**Use cases:** Post-mortem analysis, understanding what a session touched, debugging skill behavior.

## Review Findings

**Who writes:** `/review` skill — the `reviewer-spec` agent detects design divergence, scope creep, and missing criteria coverage; `reviewer-quality` and `reviewer-security` add their findings.

**When:** During `/review` (pre-PR). The reviewer agents write findings; the main agent compiles them.

**Where:** `${SPEC_DIR}/review_findings.md`

**Format:** Findings by severity (Critical/High/Medium/Low) with file:line references and descriptions.

## Learnings

Two-tier system:

| Tier | Location | Written By | Promoted By |
|------|----------|------------|-------------|
| Raw | `learnings/raw/{date}_{issue}.md` | `/save-history` skill | `/learnings` skill |
| Conventions | `learnings/conventions/` | `/learnings` skill | — |

**Raw capture:** At session save time, extract what worked, mistakes caught, new conventions, and pain points.

**Pattern promotion:** When 5+ raw files accumulate, `/learnings` analyzes them for recurring patterns and promotes to permanent conventions in `learnings/conventions/`.

## Memory

Two scopes of persistence:

| Scope | Location | Lifespan | Purpose |
|-------|----------|----------|---------|
| Project | `.claude/projects/.../memory/` | Across all conversations | User prefs, feedback, references, project context |
| Spec | `specs/{branch}/sessions/` | Branch lifetime | Implementation decisions, progress, open items |

**Memory** is for information useful in any future conversation (user role, correction patterns, external references).

**Sessions** are for information tied to specific implementation work (decisions, file changes, blockers).

## Context Handoff

### Main Agent → Subagent

The main agent constructs a prompt with everything the subagent needs:

```
Task: [from tasks.md]
Relevant docs: [file paths]
Files to change: [specific paths]
Context: [key decisions from spec]
```

Subagents start fresh — they don't inherit conversation context. The prompt must be self-contained.

### Subagent → Main Agent

Subagents return structured output:

```
## Task Complete: {name}
Files changed: [paths]
Tests added: [paths]
Test results: [pass/fail]
Notes: [anything the orchestrator needs]
```

The main agent reads this result and decides next steps. Subagent context is discarded after completion.

### Save/Restore Across Sessions

```
Session N                          Session N+1
    │                                  │
    ├─ work...                         ├─ /spec-loader (reads spec folder)
    ├─ work...                         ├─ reads latest session file
    ├─ /save-history                   ├─ has full context, resumes work
    │   ├─ writes session file         │
    │   └─ extracts learnings          │
    └─ end                             └─ continues...
```

1. End of session: `/save-history` writes session file + learnings
2. Start of next session: delegate to `spec-loader` agent for compact briefing
3. Main agent reads briefing, picks up from "Next Steps"

## Worktree Isolation

Builder subagents can run in isolated git worktrees (`isolation: "worktree"`). Each worktree:

- Gets a full copy of the repo on a temporary branch
- Can edit files and run tests independently
- Returns changes as a branch that the main agent can merge
- Auto-cleans if no changes were made

Use worktrees when running multiple builders in parallel on the same codebase to avoid conflicts.
