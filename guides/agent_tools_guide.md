# Agent Tools Guide

> Tools are functions LLM agents call. They wrap managers and return structured responses.

---

## Layer Position

```
LLM Agent → Tool → Manager → DAO
```

**Key Rules:** Return `{"status": "success|failed", ...}` | Call managers (not DAOs) | All tools async | Handle exceptions gracefully

---

## Response Convention

```python
# Success
{"status": "success", "message": "Done", "data": {...}}

# Failure
{"status": "failed", "message": "Error description"}
```

**Status must be exactly `"success"` or `"failed"`** - no other values.

---

## Basic Tool Structure

```python
from langchain_core.tools import tool
from pydantic import BaseModel, Field
from melting.core.infrastructure.logging import app_logger
from melting.core.exceptions import ValidationException

class MyToolInput(BaseModel):
    item_id: str = Field(description="UUID of the item")
    option: Optional[str] = Field(default=None, description="Optional setting")

@tool("my_tool", args_schema=MyToolInput)
async def my_tool(item_id: str, option: Optional[str] = None) -> Dict[str, Any]:
    """
    Brief description.

    Use when user asks to:
    - Do X
    - Perform Y
    """
    from melting.core.my_domain import my_manager

    try:
        result = await my_manager.do_something(item_id, option)
        return {"status": "success", "data": result, "message": "Done"}
    except ValidationException as e:
        return {"status": "failed", "message": str(e)}
    except Exception as e:
        app_logger.error(f"my_tool failed: {e}", exc_info=True)
        return {"status": "failed", "message": "Operation failed"}
```

---

## Exception Handling

```python
try:
    result = await manager.do_something()
    return {"status": "success", "data": result}
except ValidationException as e:
    return {"status": "failed", "message": str(e)}  # User can fix
except Exception as e:
    app_logger.error(f"Tool failed: {e}", exc_info=True)  # Log details
    return {"status": "failed", "message": "Operation failed"}  # Generic message
```

---

## Common Patterns

### Get User Context

```python
from melting.core.auth.user_context import get_current_user_id

user_id = get_current_user_id()
result = await manager.do_something(user_id=user_id, ...)
```

### Simplify Data for Agent

```python
simplified = [
    {"id": c["id"], "name": f"{c['first_name']} {c['last_name']}", "title": c.get("title")}
    for c in result["contacts"]
]
return {"status": "success", "contacts": simplified, "count": len(simplified)}
```

### Tool Registry

```python
def get_my_agent_tools() -> List:
    return [tool_one, tool_two, tool_three]
```

---

## Docstring Best Practices

```python
"""
Search for contacts by criteria.

ALWAYS use this tool when user mentions a contact by name or title.

Examples:
- "Ben" → criteria=[{field: "name", value: "Ben"}]
- "recruiters in SF" → criteria=[{field: "title", value: "recruiter"}, {field: "location", value: "SF"}]

Results handling:
- 0 results: Try broader search
- 1 result: Proceed
- 2-5 results: Ask user which one
- 6+ results: Ask user to narrow down
"""
```

---

## Anti-Patterns

```python
# WRONG: Direct DAO access
jobs = await jobs_dao.search(...)  # Use manager

# WRONG: Non-standard status
return {"status": "error", ...}  # Use "failed"
return {"success": False, ...}   # Use "status" field

# WRONG: Silent failure
except Exception:
    pass  # Always return failed status

# WRONG: Exposing internals
return {"status": "failed", "message": str(e)}  # May leak DB info
```

---

## Checklist

- [ ] Uses `@tool` with `args_schema`
- [ ] Returns `{"status": "success|failed", ...}`
- [ ] Calls manager (not DAO)
- [ ] Handles exceptions with logging
- [ ] Docstring explains when to use
- [ ] Added to registry function
