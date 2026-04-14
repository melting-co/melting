"""Agent configuration — tool schema extraction and agent definition management."""

import copy
from pathlib import Path
from typing import Any

from anthropic.lib import files_from_dir

from melting.infra.logging import app_logger
from melting.mcp_server.app import mcp

EXCLUDED_TOOLS = {
    "save_raw_signal",
    "resolve_pending_signal",
    "get_pending_signals",
    "create_signal",
}

SKILLS_DIR = Path(__file__).resolve().parents[2] / "mcp_server" / "skills"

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
            {"name": "read", "enabled": True},
        ],
    }


async def _sync_skills(client: Any) -> list[dict]:
    """Sync local skill directories to Anthropic. Reuses existing skills, creates new versions."""
    # Build lookup of existing skills by display_title
    existing = {}
    async for page in client.beta.skills.list(source="custom", betas=["skills-2025-10-02"]):
        existing[page.display_title] = page.id

    skills = []
    for skill_dir in sorted(SKILLS_DIR.iterdir()):
        if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").exists():
            continue

        name = skill_dir.name
        files = files_from_dir(skill_dir)
        try:
            if name in existing:
                skill_id = existing[name]
                await client.beta.skills.versions.create(
                    skill_id=skill_id,
                    files=files,
                    betas=["skills-2025-10-02"],
                )
                app_logger.info(f"Updated skill: {name} → {skill_id}")
            else:
                skill = await client.beta.skills.create(
                    display_title=name,
                    files=files,
                    betas=["skills-2025-10-02"],
                )
                skill_id = skill.id
                app_logger.info(f"Created skill: {name} → {skill_id}")

            skills.append({
                "type": "custom",
                "skill_id": skill_id,
                "version": "latest",
            })
        except Exception as e:
            raise RuntimeError(f"Failed to sync skill {name}: {e}") from e

    app_logger.info(f"Synced {len(skills)} skills")
    return skills


async def ensure_agent_definitions(client: Any) -> dict[str, str]:
    """Create or update agent definitions for each (type, model) combination.

    Reuses existing agents by name to avoid accumulating duplicates.

    Args:
        client: AsyncAnthropic client instance

    Returns:
        Dictionary mapping agent key to agent_id, e.g. {"chat:claude-sonnet-4-6": "agent_xxx"}
    """
    custom_tools = await get_custom_tools()
    system_prompt = get_system_prompt()
    builtin_tools = get_builtin_tools_config()
    skills = await _sync_skills(client)

    all_tools = [builtin_tools] + custom_tools

    # Build lookup of existing agents by name → (id, version)
    existing: dict[str, tuple[str, int]] = {}
    async for agent in client.beta.agents.list():
        existing[agent.name] = (agent.id, agent.version)

    definitions = {}

    for (agent_type, model), name in AGENT_DEFINITIONS.items():
        key = f"{agent_type}:{model}"
        agent_kwargs = dict(
            model=model,
            system=system_prompt,
            tools=all_tools,
            skills=skills,
        )

        if name in existing:
            agent_id, version = existing[name]
            await client.beta.agents.update(agent_id, version=version, **agent_kwargs)
            app_logger.info(f"Updated agent definition: {name} → {agent_id}")
        else:
            agent = await client.beta.agents.create(name=name, **agent_kwargs)
            agent_id = agent.id
            app_logger.info(f"Created agent definition: {name} → {agent_id}")

        definitions[key] = agent_id

    app_logger.info(f"Ensured {len(definitions)} agent definitions with {len(skills)} skills")
    return definitions
