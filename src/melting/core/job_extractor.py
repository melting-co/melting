"""
Job Detail Extractor - V2

Extracts structured data from raw job listing content using LLM.

V2 Notes:
- Uses chat_untracked() with record_as_user_id for usage tracking without quota enforcement
- Usage recorded under first admin user for cost monitoring
"""

import json
from typing import Any, Dict, Optional

from pydantic import ValidationError

from melting.core.exceptions import SystemOperationException
from melting.core.llm_sanitizer import sanitize_scraped_content
from melting.core.models.schemas import JobDetailsExtraction
from melting.infra.logging import app_logger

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


# =============================================================================
# Extractor Function
# =============================================================================


async def extract_job_details(
    raw_content: str,
    scraper_source: Optional[str] = None,
) -> JobDetailsExtraction:
    """
    Extract structured job details from raw content using LLM.

    V2: Uses chat_untracked() with usage recording but no quota enforcement.
    """
    app_logger.info(
        f"Extracting job details via LLM for source={scraper_source}, "
        f"content length: {len(raw_content)}"
    )
    return await _extract_via_llm(raw_content)


async def _get_system_user_id() -> str:
    """Get an admin user ID for recording system-initiated LLM usage."""
    from melting.core.dao.users_dao import users_dao

    admins = await users_dao.get_admin_users()
    if admins:
        return admins[0].id
    app_logger.warning("No admin user found for LLM usage tracking, usage will not be recorded")
    return ""


async def _extract_via_llm(raw_content: str) -> JobDetailsExtraction:
    """Extract job details using LLM."""
    from melting.core.llm.llm_manager import LLMMessage, get_llm_manager

    # Sanitize scraped content (checks size, hidden chars)
    sanitized_content = sanitize_scraped_content(
        raw_content,
        field_name="job_content",
        max_size=MAX_CONTENT_SIZE
    )

    # Build extraction prompt
    prompt = EXTRACTION_PROMPT_TEMPLATE + sanitized_content

    llm_manager = get_llm_manager()
    system_user_id = await _get_system_user_id()

    app_logger.info(f"Starting LLM extraction for job, content length: {len(sanitized_content)}")

    try:
        response = await llm_manager.chat_untracked(
            messages=[LLMMessage(role="user", content=prompt)],
            model="gpt-4o",
            temperature=0.0,
            context_label="JOB_EXTRACTION",
            record_as_user_id=system_user_id or None,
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

        return result

    except ValidationError as e:
        app_logger.error(f"Job extraction validation failed: {e}")
        raise SystemOperationException("Failed to validate extracted job details", e)
    except Exception as e:
        app_logger.error(f"Job extraction failed: {e}")
        raise SystemOperationException("Failed to extract job details", e)


def _parse_json_response(response: str) -> Dict[str, Any]:
    """Parse JSON from LLM response, handling common formatting issues."""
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
