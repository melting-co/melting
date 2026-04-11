Before starting work, load context in two steps:

1. **Spec context** — find `${SPEC_DIR}` via `.claude/references/locate-spec.md`. Read the spec files relevant to your task (see CLAUDE.md "Current Work" for the mapping). Skip if no spec folder exists and this is ad-hoc work.

2. **Convention docs** — check `agent_docs/index.md` to identify which docs apply to your task. Only read what's directly relevant — loading everything bloats context.

Do not start implementation without completing both steps.
