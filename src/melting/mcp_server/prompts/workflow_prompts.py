"""
MCP Workflow Prompts

Multi-step workflow prompts that guide the AI through complex operations.
"""

from fastmcp.prompts import Message

from melting.mcp_server.app import mcp
from melting.mcp_server.prompts.loader import load_prompt


@mcp.prompt
def pursue_company(
    company_name: str,
    target_roles: str = "engineering manager, senior engineer, staff engineer",
    interest_level: str = "priority",
) -> list:
    """
    Full company pursuit workflow: research, discover, and set up outreach.

    Args:
        company_name: Name of the company to pursue
        target_roles: Comma-separated job titles for contact discovery
        interest_level: Tracking priority (priority/interested/paused)
    """
    prompt_text = load_prompt(
        "pursue_company",
        company_name=company_name,
        target_roles=target_roles,
        interest_level=interest_level,
        company_id="{company_id}",  # Placeholder - AI will fill after search
    )

    return [
        Message(prompt_text, role="user"),
        Message(
            f"I'll help you pursue {company_name}. Let me start by searching for the company...",
            role="assistant",
        ),
    ]
