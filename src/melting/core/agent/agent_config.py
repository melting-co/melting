"""Agent configuration — tool schema extraction and agent definition management."""

import copy
from typing import Any

from melting.infra.logging import app_logger
from melting.mcp_server.app import mcp

EXCLUDED_TOOLS = {
    "save_raw_signal",
    "resolve_pending_signal",
    "get_pending_signals",
    "create_signal",
}

AGENT_DEFINITIONS = {
    ("chat", "claude-sonnet-4-6"): "Melting Assistant (Sonnet)",
    ("chat", "claude-haiku-4-5"): "Melting Assistant (Haiku)",
    ("workflow", "claude-sonnet-4-6"): "Melting Workflow (Sonnet)",
    ("workflow", "claude-haiku-4-5"): "Melting Workflow (Haiku)",
}


def _resolve_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Resolve $ref pointers by inlining definitions from $defs.

    The Anthropic Managed Agents API does not support $ref in tool schemas.
    This function walks the schema tree and replaces {"$ref": "#/$defs/Name"}
    with the actual definition, then strips $defs from the result.
    """
    if "$defs" not in schema:
        return schema
    defs = schema["$defs"]

    def _resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                ref_path = node["$ref"]
                if ref_path.startswith("#/$defs/"):
                    def_name = ref_path[len("#/$defs/"):]
                    if def_name in defs:
                        return _resolve(copy.deepcopy(defs[def_name]))
                return node
            return {k: _resolve(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [_resolve(item) for item in node]
        return node

    return _resolve(schema)


async def get_custom_tools() -> list[dict]:
    """Extract tool schemas from FastMCP and convert to Managed Agents custom tool format."""
    all_tools = await mcp.get_tools()
    custom_tools = []

    for _tool_key, tool in all_tools.items():
        if tool.name in EXCLUDED_TOOLS:
            app_logger.debug(f"Excluding admin tool from agent config: {tool.name}")
            continue

        input_schema: dict[str, Any] = {
            "type": "object",
            "properties": tool.parameters["properties"],
        }
        if "required" in tool.parameters:
            input_schema["required"] = tool.parameters["required"]
        if "$defs" in tool.parameters:
            input_schema["$defs"] = tool.parameters["$defs"]
        input_schema = _resolve_refs(input_schema)

        description = tool.description or ""
        if len(description) > 1024:
            description = description[:1021] + "..."

        custom_tools.append({
            "type": "custom",
            "name": tool.name,
            "description": description,
            "input_schema": input_schema,
        })

    app_logger.info(
        f"Extracted {len(custom_tools)} custom tools for agents "
        f"(excluded {len(EXCLUDED_TOOLS)} admin tools)"
    )
    return custom_tools


def get_system_prompt() -> str:
    """Return the base system prompt for all agents."""
    return (
        "You are Melting, an AI job search assistant. You help users research companies, "
        "discover job opportunities, manage applications, and conduct outreach.\n\n"
        "Guidelines:\n"
        "- Use your tools to search the Melting database before web searching\n"
        "- Always verify information with multiple sources when possible\n"
        "- Call get_user_profile to understand the user's background and preferences\n"
        "- Be concise and action-oriented — users want results, not explanations\n"
        "- When researching a company, check if we already track it before creating new entries\n"
        "- Format responses with clear structure (headers, bullets) for readability"
    )


def get_builtin_tools_config() -> dict[str, Any]:
    """Return agent_toolset config enabling web_search and web_fetch."""
    return {
        "type": "agent_toolset_20260401",
        "default_config": {"enabled": False},
        "configs": [
            {"name": "web_search", "enabled": True},
            {"name": "web_fetch", "enabled": True},
        ],
    }


async def ensure_agent_definitions(client: Any) -> dict[str, str]:
    """Create agent definitions for each (type, model) combination.

    Args:
        client: Anthropic client instance

    Returns:
        Dictionary mapping agent key to agent_id, e.g. {"chat:claude-sonnet-4-6": "agent_xxx"}
    """
    custom_tools = await get_custom_tools()
    system_prompt = get_system_prompt()
    builtin_tools = get_builtin_tools_config()

    all_tools = [builtin_tools] + custom_tools

    definitions = {}

    for (agent_type, model), name in AGENT_DEFINITIONS.items():
        key = f"{agent_type}:{model}"

        agent = client.beta.agents.create(
            name=name,
            model=model,
            system=system_prompt,
            tools=all_tools,
        )

        definitions[key] = agent.id
        app_logger.info(f"Created agent definition: {name} → {agent.id}")

    app_logger.info(f"Ensured {len(definitions)} agent definitions")
    return definitions
