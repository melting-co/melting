"""
Job Detail Extractor

Extracts structured data from raw job listing content using LLM.

Uses LLM to parse all job content (from any source) for rich structured
data extraction including requirements, salary, experience, benefits, skills, etc.
"""

import json
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ValidationError

from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger
from melting.core.llm.llm_manager import LLMMessage, get_llm_manager
from melting.core.security.llm_sanitizer import sanitize_scraped_content

# =============================================================================
# Extraction Schema
# =============================================================================


class SalaryInfo(BaseModel):
    """Salary information extracted from job listing."""
    min: Optional[int] = Field(None, description="Minimum salary in local currency")
    max: Optional[int] = Field(None, description="Maximum salary in local currency")
    currency: str = Field("USD", description="Currency code (e.g., USD, EUR, GBP)")


class ExperienceYears(BaseModel):
    """Experience requirements in years."""
    min: Optional[int] = Field(None, description="Minimum years of experience required")
    max: Optional[int] = Field(None, description="Maximum years of experience (if range given)")


class JobDetailsExtraction(BaseModel):
    """
    Structured extraction result from a job listing.

    Core fields are explicitly defined for consistent matching.
    Additional data captures everything else the LLM finds relevant.
    """
    description: str = Field(
        ...,
        description="Full job description text, cleaned of HTML/formatting artifacts"
    )
    requirements: List[str] = Field(
        default_factory=list,
        description="List of job requirements (skills, qualifications, experience)"
    )
    salary: Optional[SalaryInfo] = Field(
        None,
        description="Salary information if mentioned"
    )
    experience_years: Optional[ExperienceYears] = Field(
        None,
        description="Years of experience required if mentioned"
    )
    additional_data: Dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Additional structured data extracted from the listing. "
            "May include: employment_type, department, equity, benefits, "
            "visa_sponsorship, remote_policy, reports_to, team_size, etc."
        )
    )


# =============================================================================
# Extraction Prompt
# =============================================================================

EXTRACTION_PROMPT_TEMPLATE = """You are a job listing data extractor. Extract structured information from the following job listing content and return it as JSON.

Required JSON structure:
{{
  "description": "Full job description text, cleaned of HTML/formatting artifacts",
  "requirements": ["requirement 1", "requirement 2", ...],
  "salary": {{"min": 100000, "max": 150000, "currency": "USD"}} or null,
  "experience_years": {{"min": 3, "max": 5}} or null,
  "additional_data": {{...}}
}}

Guidelines:
- Extract the full job description, cleaning up any HTML artifacts or formatting issues
- List all requirements as individual items (skills, qualifications, experience)
- Extract salary if mentioned (convert to numeric values, note the currency)
- Extract years of experience if mentioned (min and/or max)
- Put any other useful structured data in additional_data with appropriate keys

For additional_data, use these keys when applicable:
- employment_type: "Full-time", "Part-time", "Contract", etc.
- department: The department or team
- equity: true/false if equity compensation is offered
- benefits: List of benefits mentioned
- visa_sponsorship: true/false if mentioned
- remote_policy: "Remote", "Hybrid", "On-site", or specific details
- reports_to: Job title this role reports to
- team_size: Size of the team if mentioned
- company_funding: Funding stage or amount if mentioned
- skills: List of specific technical or soft skills required
- education: Required education level or degrees
- travel: Travel requirements if mentioned
- start_date: Expected start date if mentioned

Only include keys in additional_data if the information is actually present in the listing.
Return ONLY valid JSON, no markdown code blocks or other text.

Job Listing Content:
"""


# =============================================================================
# Content Size Limits
# =============================================================================

MAX_CONTENT_SIZE = 100_000  # 100KB max for raw content
ESTIMATED_TOKENS = 4000     # Approximate tokens for quota check


# =============================================================================
# Extractor Function
# =============================================================================


async def extract_job_details(
    raw_content: str,
    user_id: str,
    scraper_source: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Extract structured job details from raw content using LLM.

    Uses LLM to parse all job content for rich structured data extraction
    including requirements, salary, experience, benefits, skills, etc.

    Args:
        raw_content: Raw job listing content (markdown, HTML, or text)
        user_id: User ID for LLM quota tracking
        scraper_source: Source identifier (for logging only)

    Returns:
        Dict with extracted job details matching JobDetailsExtraction schema

    Raises:
        ValidationException: If content fails sanitization
        SystemOperationException: If LLM extraction fails
    """
    app_logger.info(
        f"Extracting job details via LLM for source={scraper_source}, "
        f"content length: {len(raw_content)}"
    )
    return await _extract_via_llm(raw_content, user_id)


async def _extract_via_llm(raw_content: str, user_id: str) -> Dict[str, Any]:
    """
    Extract job details using LLM for Playwright/custom page content.

    Uses regular chat completion with JSON parsing to allow flexible
    additional_data extraction.

    Args:
        raw_content: Raw job listing content
        user_id: User ID for LLM quota tracking

    Returns:
        Dict with extracted job details

    Raises:
        SystemOperationException: If LLM extraction fails
    """
    # Sanitize scraped content (checks size, hidden chars - NOT injection patterns)
    # Job descriptions may legitimately contain phrases like "You are now a..."
    sanitized_content = sanitize_scraped_content(
        raw_content,
        field_name="job_content",
        max_size=MAX_CONTENT_SIZE
    )

    # Build extraction prompt using concatenation (not .format()) to avoid
    # issues with curly braces in job content being interpreted as placeholders
    prompt = EXTRACTION_PROMPT_TEMPLATE + sanitized_content

    # Get LLM manager and extract using regular completion
    llm_manager = get_llm_manager()

    app_logger.info(f"Starting LLM extraction for job, content length: {len(sanitized_content)}")

    try:
        response = await llm_manager.chat(
            user_id=user_id,
            messages=[LLMMessage(role="user", content=prompt)],
            model="gpt-4o",  # Sufficient for extraction, much cheaper
            temperature=0.0,      # Deterministic extraction
            context_label="JOB_EXTRACTION",
            estimated_tokens=ESTIMATED_TOKENS,
        )

        # Parse JSON from response message content
        result_dict = _parse_json_response(response.message.content)

        # Validate with Pydantic model
        result = JobDetailsExtraction.model_validate(result_dict)

        additional_count = len(result.additional_data) if result.additional_data else 0
        app_logger.info(
            f"Extracted job details: {len(result.requirements)} requirements, "
            f"salary={'yes' if result.salary else 'no'}, "
            f"{additional_count} additional fields"
        )

        # Return as dict for database storage
        return result.model_dump()

    except ValidationError as e:
        app_logger.error(f"Job extraction validation failed: {e}")
        raise SystemOperationException("Failed to validate extracted job details", e)
    except Exception as e:
        app_logger.error(f"Job extraction failed: {e}")
        raise SystemOperationException("Failed to extract job details", e)


def _parse_json_response(response: str) -> Dict[str, Any]:
    """
    Parse JSON from LLM response, handling common formatting issues.

    Args:
        response: Raw LLM response text

    Returns:
        Parsed JSON as dict

    Raises:
        SystemOperationException: If JSON parsing fails
    """
    text = response.strip()

    # Remove markdown code blocks if present
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]

    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        app_logger.error(f"Failed to parse JSON from LLM response: {e}")
        app_logger.error(f"Raw response first 500 chars: {response[:500]}")
        raise SystemOperationException(f"Failed to parse job extraction JSON: {e}", e)
