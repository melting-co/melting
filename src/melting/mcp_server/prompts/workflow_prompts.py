"""
MCP Workflow Prompts

Multi-step workflow prompts that guide the AI through complex operations.
Registered via @mcp.prompt for use in Claude Desktop and other MCP clients.

All metadata (descriptions, parameters, prefills) lives in prompt_registry.py.
This file only defines function signatures and wires them up to the MCP server.
"""

from fastmcp.prompts import Message

from melting.mcp_server.app import mcp
from melting.mcp_server.prompts.loader import load_prompt
from melting.mcp_server.prompts.prompt_registry import PROMPT_REGISTRY


def _render(name: str, **params: str) -> list[Message]:
    """Load a prompt template and return MCP messages with assistant prefill."""
    defn = PROMPT_REGISTRY[name]
    prompt_text = load_prompt(defn.template_file.removesuffix(".md"), **params)
    prefill = defn.assistant_prefill.format(**params) if params else defn.assistant_prefill
    return [
        Message(prompt_text, role="user"),
        Message(prefill, role="assistant"),
    ]


@mcp.prompt(description=PROMPT_REGISTRY["review_applications"].description)
def review_applications() -> list[Message]:
    return _render("review_applications")


@mcp.prompt(description=PROMPT_REGISTRY["review_outreach"].description)
def review_outreach() -> list[Message]:
    return _render("review_outreach")


@mcp.prompt(description=PROMPT_REGISTRY["discover_new_jobs"].description)
def discover_new_jobs() -> list[Message]:
    return _render("discover_new_jobs")


@mcp.prompt(description=PROMPT_REGISTRY["review_signals"].description)
def review_signals(days: int = 14) -> list[Message]:
    return _render("review_signals", days=str(days))


@mcp.prompt(description=PROMPT_REGISTRY["hunt_company"].description)
def hunt_company(
    company_name: str,
    target_roles: str = "",
    interest_level: str = "priority",
) -> list[Message]:
    return _render(
        "hunt_company",
        company_name=company_name,
        target_roles=target_roles,
        interest_level=interest_level,
    )


@mcp.prompt(description=PROMPT_REGISTRY["build_profile"].description)
def build_profile() -> list[Message]:
    return _render("build_profile")
