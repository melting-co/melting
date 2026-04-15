"""Tool dispatch — routes agent custom_tool_use events to the right handler.

Two dispatch paths:
1. TOOL_DISPATCH dict — explicit handlers for tools needing custom logic
2. Generic MCP fallback — calls the MCP tool function directly via FastMCP's
   tool registry. This covers all ~60 tools without writing individual handlers.

Results are returned as strings for the agent to interpret.
"""

import inspect
import json
from typing import Any, Callable, Dict, Optional

from melting.core.auth.user_context import set_current_user_context
from melting.infra.logging import app_logger

MAX_RESULT_SIZE = 50 * 1024

# Lazily populated from FastMCP tool registry
_mcp_tool_registry: Optional[Dict[str, Any]] = None


async def _get_mcp_tools() -> Dict[str, Any]:
    """Lazily build mapping of tool_name → FastMCP FunctionTool."""
    global _mcp_tool_registry
    if _mcp_tool_registry is None:
        from melting.mcp_server.app import mcp

        tools = await mcp.get_tools()
        _mcp_tool_registry = {tool.name: tool for tool in tools.values()}
        app_logger.info(f"Tool handler registry loaded: {len(_mcp_tool_registry)} MCP tools")
    return _mcp_tool_registry


async def _call_mcp_tool(tool_name: str, tool_input: dict, user_id: str) -> str:
    """Call an MCP tool function directly, injecting user_id if needed.

    This is the generic fallback for any tool not in TOOL_DISPATCH.
    It calls the underlying MCP tool function (tool.fn) with the agent's
    input args, injecting user_id for tools that use Depends(get_current_user_id).
    """
    tools = await _get_mcp_tools()
    if tool_name not in tools:
        return f"Error: Unknown tool: {tool_name}"

    tool = tools[tool_name]
    fn = tool.fn

    sig = inspect.signature(fn)
    kwargs = dict(tool_input)

    # Inject user_id for tools that use Depends(get_current_user_id)
    if "user_id" in sig.parameters and "user_id" not in kwargs:
        kwargs["user_id"] = user_id

    result = await fn(**kwargs)

    if isinstance(result, str):
        return result
    return json.dumps(result, default=str)


# Explicit handlers for tools needing custom dispatch logic.
# Tools NOT listed here fall through to _call_mcp_tool (generic MCP fallback).
TOOL_DISPATCH: Dict[str, Callable] = {}


async def handle_custom_tool(
    tool_name: str,
    tool_input: dict,
    user_id: str,
    email: str,
) -> str:
    """Handle a custom tool call from Managed Agents.

    Sets user context, dispatches to the right handler, formats result.
    Returns result as string (never raises — errors become error strings).
    """
    set_current_user_context(user_id, email)

    try:
        if tool_name in TOOL_DISPATCH:
            handler = TOOL_DISPATCH[tool_name]
            result = await handler(tool_input, user_id, email)
        else:
            result = await _call_mcp_tool(tool_name, tool_input, user_id)

        if len(result) > MAX_RESULT_SIZE:
            result = result[:MAX_RESULT_SIZE] + "\n\n[Result truncated — exceeded 50KB limit]"

        return result
    except Exception as e:  # noqa: BLE001 — tool errors are intentionally caught and returned as strings
        app_logger.warning(f"Tool {tool_name} failed: {type(e).__name__}: {e}")
        return "Error: tool execution failed"
