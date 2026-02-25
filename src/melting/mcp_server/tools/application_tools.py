"""
MCP Tools for Application Operations

Tools for auto-apply functionality via the browser extension.
"""

from typing import Annotated, List

from fastmcp.dependencies import Depends
from pydantic import BaseModel, Field

from melting.core.auto_apply_manager import auto_apply_manager
from melting.core.cover_letter_manager import cover_letter_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id
from melting.mcp_server.models.application_responses import (
    CoverLetterContextResult,
    ExtensionStatusResult,
    FormExtractionResult,
    FormFillResult,
    SaveCoverLetterResult,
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
    url: Annotated[str, Field(description="Override URL to open instead of the stored application URL. Use this when you have a direct application link (e.g. Ashby, Greenhouse) that differs from the tracked job URL.")] = None,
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

    URL OVERRIDE:
    If the user provides a direct application URL (e.g. an Ashby or Greenhouse
    link) that differs from what's stored on the tracked job, pass it as the
    `url` parameter. The extension will open that URL instead, and the job's
    stored application_url will be updated to match.

    Returns:
        found: Whether a form was found
        fields: List of form fields with id, type, label, required, options
        submit_button: The submit button details (id, text)
        tab_id: Chrome tab ID for subsequent operations
        navigated: Whether Apply button was clicked to reach the form
        final_url: The actual form URL (may differ from job listing URL)
        draft_restored: Whether an existing draft was auto-filled
    """
    result = await auto_apply_manager.extract_form_structure(user_id, job_id, url_override=url)
    return FormExtractionResult.from_manager_result(result)


class FormFieldValue(BaseModel):
    """A field to fill in the form."""

    selector: str = Field(description="CSS selector for the input element")
    value: str = Field(default=None, description="Value to fill (for text/select/radio)")
    file_key: str = Field(default=None, description="File key: 'resume' to attach user's resume, or 'cover_letter' to attach generated cover letter PDF")
    label: str = Field(default=None, description="Field label (for draft restoration matching)")
    type: str = Field(default=None, description="Field type override for custom components (button_group, combobox). Required for non-standard fields that can't be detected from the DOM element alone.")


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
    - Select dropdowns: Use value= one of the option values from get_form_structure.
      IMPORTANT: You MUST use the exact `value` field from the extracted options,
      NOT arbitrary text. For example, if options are [{"value": "yes", "text": "Yes"},
      {"value": "no", "text": "No"}], use value="yes" (not "Yes" or "Y").
      Getting this wrong prevents conditional fields from appearing.
    - Radio buttons: Use value= one of the option values from get_form_structure.
      Radio options are returned as [{"value": "1", "text": "Yes"}, ...].
      IMPORTANT: Use the exact `value` field, NOT the `text`. For example,
      if options are [{"value": "1", "text": "Yes"}, {"value": "0", "text": "No"}],
      use value="1" (not "Yes").
    - Checkboxes: Use value="true" or value="false"
    - File uploads: Use file_key="resume" (attaches user's uploaded resume)
    - Button groups (type="button_group"): Toggle buttons like Yes/No.
      Use value= the button text (e.g., "Yes" or "No"). MUST include
      type="button_group" so the extension knows to click the button.
    - Comboboxes (type="combobox"): Searchable dropdowns.
      Use value= the text to search/select (e.g., "San Francisco, CA").
      MUST include type="combobox" so the extension types and selects
      from the dropdown results.

    COVER LETTER FIELDS:
    - For file upload fields (type="file"): Use file_key="cover_letter" to attach generated PDF
    - For textarea fields (type="textarea"): Use value="<the text>" from save_cover_letter
    - Always call get_cover_letter_context first, write the letter, then save_cover_letter

    IMPORTANT: Always include the label field from get_form_structure!
    The label is used to restore drafts later when the user returns to the form.

    EXAMPLE:
    ```
    fields = [
        {"selector": "#first_name", "value": "John", "label": "First name"},
        {"selector": "#email", "value": "john@example.com", "label": "Email"},
        {"selector": "[name='gender']", "value": "male", "label": "Gender"},
        {"selector": "#resume", "file_key": "resume", "label": "Resume"},
        {"selector": "#cover_letter", "file_key": "cover_letter", "label": "Cover letter"},
        {"selector": "div.btn-group", "value": "Yes", "type": "button_group", "label": "Visa sponsorship"},
        {"selector": "[role='combobox']", "value": "San Francisco", "type": "combobox", "label": "Location"}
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
async def get_cover_letter_context(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    user_id: str = Depends(get_current_user_id),
) -> CoverLetterContextResult:
    """
    Get context needed to write a cover letter for a job application.

    Returns the user's profile, job details, and any previously saved cover letter.
    If cached_cover_letter is present, show it to the user before writing a new one.

    WORKFLOW:
    1. Call this tool to get context
    2. If cached_cover_letter exists, ask user if they want to use it or write a new one
    3. Write the cover letter using the returned context
    4. Call save_cover_letter to save the text
    5. Use the text in fill_form_fields (textarea) or file_key="cover_letter" (file upload)

    Args:
        job_id: UUID of the tracked job
    """
    result = await cover_letter_manager.get_context(user_id, job_id)
    return CoverLetterContextResult(
        job_title=result["job_title"],
        company_name=result["company_name"],
        job_description=result["job_description"],
        job_requirements=result["job_requirements"],
        user_profile=result["user_profile"],
        cached_cover_letter=result["cached_cover_letter"],
        cached_generated_at=result["cached_generated_at"],
    )


@mcp.tool
async def save_cover_letter(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    text: Annotated[str, Field(description="The cover letter text to save")],
    user_id: str = Depends(get_current_user_id),
) -> SaveCoverLetterResult:
    """
    Save a cover letter for a job application.

    Saves the text to the application draft. Any previously uploaded PDF
    is invalidated and will be regenerated on next use.

    After saving, use the text in fill_form_fields:
    - For file upload fields (type="file"): {"selector": "...", "file_key": "cover_letter", "label": "..."}
    - For textarea fields (type="textarea"): {"selector": "...", "value": "<the saved text>", "label": "..."}

    Args:
        job_id: UUID of the tracked job
        text: The cover letter text to save
    """
    result = await cover_letter_manager.save(user_id, job_id, text)
    return SaveCoverLetterResult(
        success=True,
        text=result["text"],
        generated_at=result["generated_at"],
        job_title=result["job_title"],
        company_name=result["company_name"],
    )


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
