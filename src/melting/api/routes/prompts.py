"""
Prompts API Routes

Serves MCP workflow prompt metadata and templates.
Public endpoints for listing/viewing, authenticated endpoint for hydrated templates.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query

from melting.api.response_handler import ResponseHandler, handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ResourceNotFoundException
from melting.core.user_manager import user_manager
from melting.mcp_server.prompts.loader import load_prompt
from melting.mcp_server.prompts.prompt_registry import (
    PROMPT_REGISTRY,
    hydrate_prompt,
)

router = APIRouter()


@router.get("")
@handle_exceptions
async def list_prompts() -> Dict[str, Any]:
    """List all available prompts with metadata."""
    prompts = []
    for definition in PROMPT_REGISTRY.values():
        prompts.append(
            {
                "name": definition.name,
                "display_name": definition.display_name,
                "description": definition.description,
                "category": definition.category,
                "prompt_example": definition.prompt_example,
                "parameters": [
                    {
                        "name": p.name,
                        "type": p.type,
                        "required": p.required,
                        "description": p.description,
                        "default": p.default,
                    }
                    for p in definition.parameters
                ],
            }
        )
    return ResponseHandler.success({"prompts": prompts})


@router.get("/{name}")
@handle_exceptions
async def get_prompt(name: str) -> Dict[str, Any]:
    """Get a prompt's static markdown template."""
    definition = PROMPT_REGISTRY.get(name)
    if not definition:
        raise ResourceNotFoundException(f"Prompt not found: {name}")

    content = load_prompt(definition.template_file.removesuffix(".md"))

    return ResponseHandler.success(
        {
            "name": definition.name,
            "display_name": definition.display_name,
            "description": definition.description,
            "content": content,
        }
    )


@router.get("/{name}/hydrated")
@handle_exceptions
async def get_hydrated_prompt(
    name: str,
    current_user: RequestContext = Depends(get_current_user),
    company_name: Optional[str] = Query(None),
    target_roles: Optional[str] = Query(None),
    interest_level: Optional[str] = Query(None),
    days: Optional[str] = Query(None),
) -> Dict[str, Any]:
    """Get a prompt template hydrated with user profile data."""
    definition = PROMPT_REGISTRY.get(name)
    if not definition:
        raise ResourceNotFoundException(f"Prompt not found: {name}")

    # Load template with any parameter substitutions
    template_params = {}
    query_params = {
        "company_name": company_name,
        "target_roles": target_roles,
        "interest_level": interest_level,
        "days": days,
    }
    for param in definition.parameters:
        value = query_params.get(param.name)
        if value is not None:
            template_params[param.name] = value
        elif param.default is not None:
            template_params[param.name] = param.default

    content = load_prompt(definition.template_file.removesuffix(".md"), **template_params)

    # Build profile dict for hydration by merging user context with profile
    user_context = await user_manager.get_user_context(current_user.user_id)
    profile = user_context.get("profile") or {}
    profile["first_name"] = user_context.get("first_name")
    profile["last_name"] = user_context.get("last_name")

    content = hydrate_prompt(name, content, profile)

    return ResponseHandler.success(
        {
            "name": definition.name,
            "display_name": definition.display_name,
            "description": definition.description,
            "content": content,
        }
    )
