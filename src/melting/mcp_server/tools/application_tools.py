"""
MCP Tools for Application Operations

Tools for auto-apply functionality via the browser extension.
"""

from typing import Annotated

from fastmcp.dependencies import Depends
from pydantic import Field

from melting.core.auto_apply_manager import auto_apply_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.application_responses import (
    ExtensionStatusResult,
    FormExtractionResult,
)


@mcp.tool
async def get_extension_status(
    user_id: str = Depends(get_current_user_id),
) -> ExtensionStatusResult:
    """
    Check if the Chrome extension is connected.

    The extension must be installed and the user must be logged into
    the Melting web UI with Chrome open for auto-apply features to work.

    Returns:
        connected: Whether extension is connected
        error: Helpful message if not connected
    """
    result = await auto_apply_manager.get_extension_status(user_id)
    return ExtensionStatusResult(
        connected=result["connected"],
        error=result["error"] if "error" in result else None,
    )


@mcp.tool
async def get_form_structure(
    job_id: Annotated[str, Field(description="UUID of the tracked job to apply to")],
    user_id: str = Depends(get_current_user_id),
) -> FormExtractionResult:
    """
    Open a job's application page and extract all form fields.

    This opens a new Chrome tab, navigates to the application page,
    clicks the Apply button if needed, and extracts all form fields.

    PREREQUISITES:
    1. Extension must be connected (check with get_extension_status)
    2. Job must be tracked by the user

    WORKFLOW:
    1. Call get_extension_status first to verify connection
    2. Call this tool to open the application and see the form
    3. Use the returned fields to understand what information is needed
    4. (Future) Call fill_form to populate fields with user data

    Returns:
        found: Whether a form was found
        fields: List of form fields with id, type, label, required, options
        submit_button: The submit button details (id, text)
        tab_id: Chrome tab ID for subsequent operations
        navigated: Whether Apply button was clicked to reach the form
        final_url: The actual form URL (may differ from job listing URL)
        draft_restored: Whether an existing draft was auto-filled
    """
    result = await auto_apply_manager.extract_form_structure(user_id, job_id)
    return FormExtractionResult.from_manager_result(result)
