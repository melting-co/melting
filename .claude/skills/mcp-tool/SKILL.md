---
name: mcp-tool
description: Use when adding a new tool to Melting's MCP server. Tools live in src/melting/mcp_server/tools/.
---

# Adding MCP Tools

STARTER_CHARACTER = 🔌

When starting, announce: "🔌 Using MCP-TOOL skill — Adding a tool to Melting's MCP server"

## Pre-check

1. Read `agent_docs/mcp-server.md` for tool categories, decorator pattern, parameter handling, and error conventions
2. **Read 2-3 existing tools** in `src/melting/mcp_server/tools/` to match patterns exactly

## Process

### Step 1: Define the Tool
- What does it do? (one sentence — this becomes the docstring)
- What parameters does it need?
- What does it return?
- Is it read-only or does it modify state?

### Step 2: Match Existing Patterns
Read existing tools. Match sync vs async convention, return format, error handling, parameter style.

### Step 3: Write the Tool
1. Function with decorator, types, and docstring
2. Implement the logic (delegate to managers, never call DAOs directly)
3. Add error handling
4. Register in the appropriate tools file

### Step 4: Test
Test manually by calling the tool through the MCP server.

## Checklist

Before marking complete:
- [ ] Docstring clearly describes what the tool does (LLM reads this)
- [ ] All parameters have type annotations
- [ ] Important parameters have descriptions via `Annotated`
- [ ] Error cases raise `ToolError`, not silent failures
- [ ] Return value is focused (not dumping entire datasets)
- [ ] Matches existing tools in the server
- [ ] Tested
