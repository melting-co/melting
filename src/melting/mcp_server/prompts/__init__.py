"""Prompt templates for MCP tools."""

from melting.mcp_server.prompts.loader import load_prompt
from melting.mcp_server.prompts.prompt_registry import (
    PROMPT_REGISTRY,
    PromptDefinition,
    PromptParam,
    get_prompt,
    hydrate_prompt,
    list_prompts,
)

__all__ = [
    "PROMPT_REGISTRY",
    "PromptDefinition",
    "PromptParam",
    "get_prompt",
    "hydrate_prompt",
    "list_prompts",
    "load_prompt",
]
