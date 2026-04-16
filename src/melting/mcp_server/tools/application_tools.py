"""MCP Tools for Application Operations"""

from typing import Annotated, List

from fastmcp.dependencies import Depends
from fastmcp.tools.tool import ToolResult
from fastmcp.utilities.types import Image
from mcp.types import TextContent
from pydantic import BaseModel, Field

from melting.core.application_manager import application_manager
from melting.core.cover_letter_manager import cover_letter_manager
from melting.core.resume_generator_manager import resume_generator_manager
from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id


def _parse_form_inputs(raw_inputs: list) -> list:
    """Convert raw input dicts to structured form field dicts."""
    return [
        {
            "selector": inp["selector"],
            "type": inp["type"],
            "id": inp.get("id"),
            "value": inp.get("value"),
            "label": inp.get("label"),
            "context": inp.get("context"),
            "options": inp.get("options"),
        }
        for inp in raw_inputs
    ]


@mcp.tool
async def get_extension_status(
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """
    Check if the Chrome extension is connected.

    The extension must be installed and the user must be logged into
    the Melting web UI with Chrome open for auto-apply features to work.

    Returns:
        connected: Whether extension is connected
        error: Helpful message if not connected
    """
    result = await application_manager.get_extension_status(user_id)
    return {
        "connected": result["connected"],
        "error": result.get("error"),
    }


@mcp.tool
async def get_form_structure(
    job_id: Annotated[str, Field(description="UUID of the tracked job to apply to")],
    url: Annotated[str, Field(description="Override URL to open instead of the stored application URL. Use this when you have a direct application link (e.g. Ashby, Greenhouse) that differs from the tracked job URL.")] = None,
    user_id: str = Depends(get_current_user_id),
) -> dict:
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
    result = await application_manager.extract_form_structure(user_id, job_id, url_override=url)

    if not result["found"]:
        return {
            "found": False,
            "error": result.get("error"),
            "initial_url": result.get("initial_url"),
            "final_url": result.get("final_url"),
        }

    submit_button = None
    if result.get("submit_button"):
        sb = result["submit_button"]
        submit_button = {
            "id": sb.get("id"),
            "text": sb["text"],
            "selector": sb.get("selector"),
        }

    return {
        "found": True,
        "error": None,
        "navigated": result["navigated"],
        "draft_restored": result["draft_restored"],
        "tab_id": result.get("tab_id"),
        "initial_url": result["initial_url"],
        "final_url": result.get("final_url"),
        "inputs": _parse_form_inputs(result["inputs"]),
        "submit_button": submit_button,
    }


class FormFieldValue(BaseModel):
    """A field to fill in the form."""

    selector: str = Field(description="CSS selector for the input element")
    value: str | list[str] = Field(default=None, description="Value to fill. String for text/select/radio, or array of strings for multi-select checkbox groups (e.g., ['US', 'UK'])")
    file_key: str = Field(default=None, description="File key: 'resume' to attach user's resume, or 'cover_letter' to attach generated cover letter PDF")
    label: str = Field(default=None, description="Field label (for draft restoration matching)")
    type: str = Field(default=None, description="Field type override for custom components (button_group, combobox). Required for non-standard fields that can't be detected from the DOM element alone.")


@mcp.tool
async def fill_form_fields(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    tab_id: Annotated[int, Field(description="Chrome tab ID from get_form_structure")],
    fields: Annotated[List[FormFieldValue], Field(description="List of fields to fill")],
    user_id: str = Depends(get_current_user_id),
) -> dict:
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
    - Radio buttons: The `label` field is CRITICAL for radio matching.
      The extension uses the field's `label` to find the correct radio option.
      For value: If options have UNIQUE values, use the `value` field.
      If all options have the SAME value (e.g., all "on" on Ashby forms), the
      extension ignores `value` and matches by `label` instead.
      ALWAYS set `label` to the exact text of the option you want to select.
      Example: [{"value": "on", "text": "5-8 years"}, ...]
        -> use value="on", label="5-8 years" (label does the matching)
    - Checkboxes (single): Use value="true" or value="false"
    - Checkboxes (multi-select group): Use an ARRAY of label texts to check.
      Use the `text` field from options, NOT the `value` field (often numeric IDs).
      Example: options=[{"value": "283743727", "text": "US"}, ...]
        -> use value=["US", "UK", "Canada"] (the text labels, not numeric values)
      The extension matches by label text case-insensitively.
    - File uploads: Use file_key="resume" (attaches user's uploaded resume)
    - Button groups (type="button_group"): Toggle buttons like Yes/No.
      Use value= the button text (e.g., "Yes" or "No"). MUST include
      type="button_group" so the extension knows to click the button.
    - Comboboxes (type="combobox"): Searchable dropdowns with extracted options.
      If options are returned from get_form_structure (e.g., Gender, Race/Ethnicity),
      you MUST use the exact option text from the options array.
      For example, if options are [{"value": "Female", "text": "Female"}, ...],
      use value="Female" exactly. For location/city fields where options load
      dynamically based on search, use a reasonable search term.
      MUST include type="combobox" so the extension types and selects.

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
        {"selector": "[role='combobox']", "value": "San Francisco", "type": "combobox", "label": "Location"},
        {"selector": "#countries", "value": ["US", "UK"], "label": "Work countries"}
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
    fields_data = [
        f if isinstance(f, dict) else f.model_dump(exclude_none=True)
        for f in fields
    ]

    result = await application_manager.fill_form_fields(
        user_id=user_id,
        job_id=job_id,
        tab_id=tab_id,
        fields=fields_data,
    )

    results = [
        {"selector": r["selector"], "success": r["success"], "error": r.get("error")}
        for r in result["results"]
    ]

    return {
        "success": result["success"],
        "results": results,
        "new_fields": _parse_form_inputs(result.get("new_fields") or []),
        "error": result.get("error"),
    }


@mcp.tool
async def get_cover_letter_context(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    user_id: str = Depends(get_current_user_id),
) -> dict:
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
    return {
        "job_title": result["job_title"],
        "company_name": result["company_name"],
        "job_description": result["job_description"],
        "job_requirements": result["job_requirements"],
        "user_profile": result["user_profile"],
        "cached_cover_letter": result["cached_cover_letter"],
        "cached_generated_at": result["cached_generated_at"],
    }


@mcp.tool
async def save_cover_letter(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    text: Annotated[str, Field(description="The cover letter text to save")],
    user_id: str = Depends(get_current_user_id),
) -> dict:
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
    return {
        "success": True,
        "text": result["text"],
        "generated_at": result["generated_at"],
        "job_title": result["job_title"],
        "company_name": result["company_name"],
    }


@mcp.tool
async def get_resume_context(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """
    Get context needed to tailor a resume for a job application.

    Returns the user's profile, raw resume text, job details, and any previously
    saved tailored resume. If cached_resume exists, show it to the user before
    generating a new one.

    WORKFLOW:
    1. Call this tool to get context (job details + raw resume + profile)
    2. If cached_resume exists, ask user if they want to use it or tailor a new one
    3. Parse the raw resume_text into structured sections, then tailor content
       to emphasize experience relevant to this job's description and requirements
    4. Call save_tailored_resume to save the structured sections
    5. Call get_tailored_resume_preview to view the rendered PDF
    6. Iterate if needed (re-save and re-preview)
    7. The tailored resume auto-attaches when filling file_key="resume" fields

    SECTIONS SCHEMA (for save_tailored_resume):
    {
        "header": {"name": str, "email": str, "phone": str?, "location": str?,
                   "linkedin_url": str?, "github_url": str?, "website_url": str?},
        "summary": str?,
        "experience": [{"company": str, "title": str, "subtitle": str?,
                        "start_date": str, "end_date": str?, "location": str?,
                        "bullets": [str]}],
        "education": [{"institution": str, "degree": str, "minor": str?,
                       "graduation_date": str?, "location": str?,
                       "gpa": str?, "honors": str?}]?,
        "skills": [{"category": str?, "items": [str]}]?,
        "projects": [{"name": str, "description": str, "url": str?,
                      "technologies": [str]?}]?,
        "certifications": [{"name": str, "issuer": str?, "date": str?}]?
    }

    Args:
        job_id: UUID of the tracked job
    """
    result = await resume_generator_manager.get_context(user_id, job_id)
    return {
        "job_title": result["job_title"],
        "company_name": result["company_name"],
        "job_description": result["job_description"],
        "job_requirements": result["job_requirements"],
        "job_skills": result["job_skills"],
        "user_profile": result["user_profile"],
        "resume_text": result["resume_text"],
        "cached_resume": result["cached_resume"],
        "cached_style": result["cached_style"],
        "cached_generated_at": result["cached_generated_at"],
        "available_presets": result["available_presets"],
        "profile_preset": result["profile_preset"],
    }


@mcp.tool
async def save_tailored_resume(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    sections: Annotated[dict, Field(description="Structured resume sections (header, experience required; summary, education, skills, projects, certifications optional)")],
    style: Annotated[dict, Field(description="Style overrides (font_family, font_size_body, margin_top, compact, section_order, etc.)")] = None,
    preset: Annotated[str, Field(description="Style preset name: 'default' or 'compact'. The preset provides base styles; any style overrides are merged on top.")] = "default",
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """
    Save a tailored resume for a job application.

    Saves structured resume sections to the application draft. Any previously
    rendered PDF is invalidated and will be regenerated on next preview/attach.

    After saving, the tailored resume auto-attaches when filling file_key="resume"
    fields via fill_form_fields. You can also call get_tailored_resume_preview to
    view the rendered PDF.

    PRESETS:
    - "default": Standard layout with generous spacing
    - "compact": Tighter margins and smaller fonts for fitting more content

    STYLE OVERRIDES (all optional, merged on top of preset):
    - font_family: default "Helvetica, Arial, sans-serif"
    - font_size_body: default "9pt"
    - font_size_name: default "24pt"
    - font_size_section_heading: default "14pt"
    - font_size_entry_title: default "11pt"
    - font_size_header_contact: default "8pt"
    - margin_top/bottom/left/right
    - line_height: default "1.15"
    - bullet_line_height: default "1.25"
    - section_spacing: default "4pt"
    - entry_spacing: default "3pt"
    - compact: default false (tighter margins/spacing when true)
    - section_order: default [header, summary, skills, experience, projects, education, certifications]

    SECTIONS SCHEMA:
    {
        "header": {"name": str, "email": str, "phone": str?, "location": str?,
                   "linkedin_url": str?, "github_url": str?, "website_url": str?},
        "summary": str?,
        "experience": [{"company": str, "title": str, "subtitle": str?,
                        "start_date": str, "end_date": str?, "location": str?,
                        "bullets": [str]}],
        "education": [{"institution": str, "degree": str, "minor": str?,
                       "graduation_date": str?, "location": str?,
                       "gpa": str?, "honors": str?}]?,
        "skills": [{"category": str?, "items": [str]}]?,
        "projects": [{"name": str, "description": str, "url": str?,
                      "technologies": [str]?}]?,
        "certifications": [{"name": str, "issuer": str?, "date": str?}]?
    }

    Args:
        job_id: UUID of the tracked job
        sections: Structured resume sections dict
        style: Optional style overrides dict
        preset: Style preset name (default "default")
    """
    result = await resume_generator_manager.save(user_id, job_id, sections, style, preset=preset)
    return {
        "success": True,
        "generated_at": result["generated_at"],
        "job_title": result["job_title"],
        "company_name": result["company_name"],
        "section_count": result["section_count"],
    }


@mcp.tool
async def get_tailored_resume_preview(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    user_id: str = Depends(get_current_user_id),
) -> ToolResult:
    """
    Preview the tailored resume as formatted text and a rendered image.

    Returns two content blocks: plain text (for reasoning about content) and
    a PNG image (for visual layout review). Use this to verify the resume
    looks correct before submitting the application.

    Requires save_tailored_resume to have been called first.

    Args:
        job_id: UUID of the tracked job
    """
    preview = await resume_generator_manager.get_resume_preview(user_id, job_id)
    return ToolResult(content=[
        TextContent(type="text", text=preview["text"]),
        Image(data=preview["image_bytes"], format="png"),
    ])


@mcp.tool
async def submit_application(
    job_id: Annotated[str, Field(description="UUID of the tracked job")],
    tab_id: Annotated[int, Field(description="Chrome tab ID from get_form_structure")],
    user_id: str = Depends(get_current_user_id),
) -> dict:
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
    result = await application_manager.submit_application(
        user_id=user_id,
        job_id=job_id,
        tab_id=tab_id,
    )
    return {
        "success": result["success"],
        "confirmation_url": result.get("confirmation_url"),
        "error": result.get("error"),
    }
