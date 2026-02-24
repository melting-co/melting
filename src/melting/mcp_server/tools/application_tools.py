"""
MCP Tools for Application Operations

Tools for auto-apply functionality via the browser extension.
"""

from typing import Annotated, List

from fastmcp.dependencies import Depends
from pydantic import BaseModel, Field

from melting.core.auto_apply_manager import auto_apply_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.application_responses import (
    ExtensionStatusResult,
    FormExtractionResult,
    FormFillResult,
    SubmitResult,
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


class FormFieldValue(BaseModel):
    """A field to fill in the form."""

    selector: str = Field(description="CSS selector for the input element")
    value: str = Field(default=None, description="Value to fill (for text/select/radio)")
    file_key: str = Field(default=None, description="File key: 'resume' to attach user's resume")
    label: str = Field(default=None, description="Field label (for draft restoration matching)")


@mcp.tool
async def fill_form_fields(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    tab_id: Annotated[int, Field(description="Chrome tab ID from get_form_structure")],
    fields: Annotated[List[FormFieldValue], Field(description="List of fields to fill")],
    user_id: str = Depends(get_current_user_id),
) -> FormFillResult:
    """
    Fill form fields in an open application tab.

    Use this after get_form_structure to fill the form with user data.
    The form must already be open in the specified Chrome tab.

    FIELD TYPES:
    - Text fields (text, email, tel, etc.): Use value="the text"
    - Select dropdowns: Use value="option value or text"
    - Radio buttons: Use value="option value"
    - Checkboxes: Use value="true" or value="false"
    - File uploads: Use file_key="resume" (attaches user's uploaded resume)

    IMPORTANT: Always include the label field from get_form_structure!
    The label is used to restore drafts later when the user returns to the form.

    EXAMPLE:
    ```
    fields = [
        {"selector": "#first_name", "value": "John", "label": "First name"},
        {"selector": "#email", "value": "john@example.com", "label": "Email"},
        {"selector": "[name='gender']", "value": "male", "label": "Gender"},
        {"selector": "#resume", "file_key": "resume", "label": "Resume"}
    ]
    ```

    WORKFLOW:
    1. Call get_form_structure to open the form and get tab_id
    2. Call this tool with the field values to fill (include labels!)
    3. Review results - some fields may fail
    4. Check new_fields - if present, these are conditional fields that appeared
       after filling (e.g., "Other" text box after selecting "Other", visa type
       after selecting "Yes" for sponsorship). Call fill_form_fields again with
       values for these new fields.
    5. (Future) Call submit_form to submit the application

    Returns:
        success: True if all fields filled successfully
        results: Per-field success/failure with error messages
        new_fields: Conditional fields that appeared after filling (same format
            as get_form_structure fields). If present, fill these with a second call.
        error: Overall error message if operation failed
    """
    # Convert Pydantic models to dicts
    fields_data = [f.model_dump(exclude_none=True) for f in fields]

    result = await auto_apply_manager.fill_form_fields(
        user_id=user_id,
        job_id=job_id,
        tab_id=tab_id,
        fields=fields_data,
    )
    return FormFillResult.from_manager_result(result)


@mcp.tool
async def submit_application(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    tab_id: Annotated[int, Field(description="Chrome tab ID from get_form_structure")],
    user_id: str = Depends(get_current_user_id),
) -> SubmitResult:
    """
    Submit a filled job application form.

    Use this after fill_form_fields to submit the completed application.
    The form must already be filled in the specified Chrome tab.

    IMPORTANT NOTES:
    - This will actually submit the application - there is no undo!
    - Single-page forms only - multi-step forms are not supported
    - Will fail if already applied to this job (duplicate prevention)
    - If submission fails, the draft is preserved for retry

    WORKFLOW:
    1. Call get_form_structure to open the form and get tab_id
    2. Call fill_form_fields to populate all required fields
    3. Confirm with user that they want to submit
    4. Call this tool to submit the application

    Returns:
        success: True if application submitted successfully
        confirmation_url: URL of confirmation page if submission succeeded
        error: Error message if submission failed
    """
    result = await auto_apply_manager.submit_application(
        user_id=user_id,
        job_id=job_id,
        tab_id=tab_id,
    )
    return SubmitResult.from_manager_result(result)
