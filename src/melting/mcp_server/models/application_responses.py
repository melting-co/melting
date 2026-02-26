"""
MCP Response Models for Application Tools

Response models for browser extension and auto-apply operations.
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ExtensionStatusResult(BaseModel):
    """Result from checking extension connection status."""

    connected: bool
    error: Optional[str] = None


class FormInput(BaseModel):
    """A single form input extracted from an application page."""

    selector: str  # CSS selector to target this input
    type: str  # text, email, tel, select, textarea, file, checkbox, radio, button_group, combobox
    id: Optional[str] = None
    value: Optional[Any] = None
    label: Optional[str] = None  # Immediate label text for this field (e.g., "First name*")
    context: Optional[str] = None  # Additional context (question text for radio/checkbox, section for file)
    options: Optional[List[Any]] = None  # For select/radio/checkbox: [{value, text}] dicts


class SubmitButton(BaseModel):
    """Submit button information."""

    id: Optional[str] = None
    text: str
    selector: Optional[str] = None


class FormExtractionResult(BaseModel):
    """Result from extracting form structure from a job application page."""

    found: bool
    error: Optional[str] = None
    navigated: bool = False  # Whether Apply button was clicked to reach form
    draft_restored: bool = False  # Whether existing draft was auto-filled
    tab_id: Optional[int] = None  # Chrome tab ID for subsequent operations
    initial_url: str  # Original job listing URL
    final_url: Optional[str] = None  # Actual form URL (may differ)
    inputs: List[FormInput] = []
    submit_button: Optional[SubmitButton] = None

    @classmethod
    def from_manager_result(cls, result: Dict[str, Any]) -> "FormExtractionResult":
        """Create from AutoApplyManager.extract_form_structure result."""
        inputs = []
        raw_inputs = result["inputs"] if "inputs" in result else []
        for inp in raw_inputs:
            inputs.append(FormInput(
                selector=inp["selector"],
                type=inp["type"],
                id=inp.get("id"),
                value=inp.get("value"),
                label=inp.get("label"),
                context=inp.get("context"),
                options=inp.get("options"),
            ))

        submit_button = None
        if result.get("submit_button"):
            sb = result["submit_button"]
            submit_button = SubmitButton(
                id=sb.get("id"),
                text=sb["text"],
                selector=sb.get("selector"),
            )

        return cls(
            found=result["found"],
            error=result.get("error"),
            navigated=result["navigated"] if "navigated" in result else False,
            draft_restored=result["draft_restored"] if "draft_restored" in result else False,
            tab_id=result.get("tab_id"),
            initial_url=result["initial_url"],
            final_url=result.get("final_url"),
            inputs=inputs,
            submit_button=submit_button,
        )


class FieldFillResult(BaseModel):
    """Result of filling a single form field."""

    selector: str
    success: bool
    error: Optional[str] = None


class FormFillResult(BaseModel):
    """Result from filling form fields."""

    success: bool  # True if all fields filled successfully
    results: List[FieldFillResult] = []  # Per-field results
    new_fields: List[FormInput] = []  # Conditional fields that appeared after filling
    error: Optional[str] = None  # Overall error message if failed

    @classmethod
    def from_manager_result(cls, result: Dict[str, Any]) -> "FormFillResult":
        """Create from AutoApplyManager.fill_form_fields result."""
        results = []
        raw_results = result["results"] if "results" in result else []
        for r in raw_results:
            results.append(FieldFillResult(
                selector=r["selector"],
                success=r["success"],
                error=r.get("error"),
            ))

        new_fields = []
        for inp in result.get("new_fields") or []:
            new_fields.append(FormInput(
                selector=inp["selector"],
                type=inp["type"],
                id=inp.get("id"),
                value=inp.get("value"),
                label=inp.get("label"),
                context=inp.get("context"),
                options=inp.get("options"),
            ))

        return cls(
            success=result["success"] if "success" in result else False,
            results=results,
            new_fields=new_fields,
            error=result.get("error"),
        )


class CoverLetterContextResult(BaseModel):
    """Context for Claude to write a cover letter."""

    job_title: str
    company_name: str
    job_description: Optional[str] = None
    job_requirements: Optional[List[str]] = None
    user_profile: Optional[Dict[str, Any]] = None
    cached_cover_letter: Optional[str] = None
    cached_generated_at: Optional[str] = None


class SaveCoverLetterResult(BaseModel):
    """Result from saving a cover letter."""

    success: bool
    text: str
    generated_at: str
    job_title: str
    company_name: str


class ResumeContextResult(BaseModel):
    """Context for Claude to tailor a resume."""

    job_title: str
    company_name: str
    job_description: Optional[str] = None
    job_requirements: Optional[List[str]] = None
    job_skills: Optional[List[str]] = None
    user_profile: Optional[Dict[str, Any]] = None
    resume_text: Optional[str] = None
    cached_resume: Optional[Dict[str, Any]] = None
    cached_style: Optional[Dict[str, Any]] = None
    cached_generated_at: Optional[str] = None
    available_presets: Optional[List[str]] = None
    profile_preset: Optional[str] = None


class SaveTailoredResumeResult(BaseModel):
    """Result from saving a tailored resume."""

    success: bool
    generated_at: str
    job_title: str
    company_name: str
    section_count: int


class SubmitResult(BaseModel):
    """Result from submitting a job application."""

    success: bool  # True if application submitted successfully
    confirmation_url: Optional[str] = None  # Confirmation page URL if successful
    error: Optional[str] = None  # Error message if failed

    @classmethod
    def from_manager_result(cls, result: Dict[str, Any]) -> "SubmitResult":
        """Create from AutoApplyManager.submit_application result."""
        return cls(
            success=result["success"],
            confirmation_url=result.get("confirmation_url"),
            error=result.get("error"),
        )
