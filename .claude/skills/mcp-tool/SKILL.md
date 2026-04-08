---
name: mcp-tool
description: Use when adding a new tool to Melting's MCP server. Covers the @mcp.tool decorator pattern, parameter handling, error handling, and testing. Tools live in src/melting/mcp_server/tools/.
---

# Adding MCP Tools

STARTER_CHARACTER = 🔌

When starting, announce: "🔌 Using MCP-TOOL skill — Adding a tool to Melting's MCP server"

## Pre-check

1. Find existing tools in `src/melting/mcp_server/tools/`
2. **Read 2-3 existing tools** to match patterns exactly
3. Read `agent_docs/mcp-extension.md` for MCP conventions
4. Understand what the new tool needs to do

## Core Pattern

```python
@mcp.tool
def tool_name(param1: str, param2: int = 10) -> dict:
    """Clear description of what this tool does.

    The docstring becomes the tool description that the LLM sees.
    Make it specific — the LLM uses this to decide when to call the tool.
    """
    result = do_something(param1, param2)
    return {"data": result}
```

## Parameter Handling

### Type Annotations Are Required

FastMCP uses type annotations to generate the tool schema:

```python
# Typed — LLM knows what to send
@mcp.tool
def search_users(query: str, limit: int = 20, active_only: bool = True) -> list[dict]:
    ...
```

### Supported Types

- Basic: `str`, `int`, `float`, `bool`
- Collections: `list[str]`, `dict[str, Any]`
- Optional: `str | None = None`
- Enums: `Literal["asc", "desc"]`

### Parameter Descriptions

Use `Annotated` for parameter descriptions the LLM will see:

```python
from typing import Annotated

@mcp.tool
def get_logs(
    service: Annotated[str, "The service name to fetch logs for"],
    hours: Annotated[int, "How many hours back to search"] = 1,
) -> str:
    """Fetch recent logs for a service."""
    ...
```

## Error Handling

```python
from fastmcp.tools.tool import ToolError

@mcp.tool
def delete_item(item_id: str) -> dict:
    """Delete an item by ID."""
    item = db.get(item_id)
    if not item:
        raise ToolError(f"Item {item_id} not found")

    db.delete(item_id)
    return {"deleted": item_id}
```

- Raise `ToolError` for expected errors (not found, validation, permissions)
- Let unexpected errors propagate — FastMCP handles them
- Never silently swallow errors

## Return Values

- **Strings** → returned as text content
- **Dicts/lists** → returned as structured JSON content
- Keep return values focused — don't return entire database tables

## Process

### Step 1: Define the Tool

- What does it do? (one sentence — this becomes the docstring)
- What parameters does it need?
- What does it return?
- Is it read-only or does it modify state?

### Step 2: Match Existing Patterns

Read existing tools in `src/melting/mcp_server/tools/`. Match:
- Sync vs async convention
- Return format
- Error handling pattern
- Parameter style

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
- [ ] Logic delegates to managers (not direct DAO calls)
- [ ] Matches existing tools in the server
- [ ] Tested
