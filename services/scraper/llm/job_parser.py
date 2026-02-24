"""
LLM-based job extraction from career page content.

Takes pre-scraped page content (text + links) and uses OpenAI structured output
to extract job listings. Returns token usage for cost tracking.
"""
from typing import Dict, List, Optional

from openai import AsyncOpenAI
from pydantic import BaseModel

from config import config
from exceptions import ScraperException
from logging_config import logger
from jobs.models import ExtractedJob, LLMExtractionResult, LLMUsage

LLM_PRICING_PER_1M = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}


def _calculate_cost_cents(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    for prefix, (input_price, output_price) in LLM_PRICING_PER_1M.items():
        if model.startswith(prefix):
            input_cost = (prompt_tokens / 1_000_000) * input_price * 100
            output_cost = (completion_tokens / 1_000_000) * output_price * 100
            return round(input_cost + output_cost, 4)
    return 0.0


class JobExtractionJob(BaseModel):
    """Single job for structured output parsing."""

    title: str
    application_url: str
    location: Optional[str] = None
    department: Optional[str] = None
    employment_type: Optional[str] = None
    remote_status: Optional[str] = None


class JobExtractionResult(BaseModel):
    """Wrapper for OpenAI structured output parsing."""

    jobs: List[JobExtractionJob]


async def extract_jobs_from_page_content(
    page_content: Dict,
    base_url: str,
    company_name: str,
    model: str = "gpt-4o-mini"
) -> LLMExtractionResult:
    """
    Extract job listings from pre-scraped page content using LLM.

    Args:
        page_content: Output from extract_page_content() - has 'text', 'links', 'url'
        base_url: Base URL for making relative links absolute
        company_name: Company name for context
        model: OpenAI model to use (default: gpt-4o-mini for cost efficiency)

    Returns:
        LLMExtractionResult with jobs list and token usage data

    Raises:
        ScraperException: If extraction fails
    """
    client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)

    # Truncate content if too long (50KB limit)
    text = page_content["text"][:50000]

    # Format links for the prompt
    links_text = ""
    if page_content.get("links"):
        links_text = "\n".join(
            f"- {link['text']}: {link['href']}"
            for link in page_content["links"][:100]  # Limit to 100 links
        )

    prompt = f"""Extract all job listings from this careers page content.

For each job, extract:
- title (REQUIRED): The job title/position name
- application_url (REQUIRED): Direct link to apply for this job
- location: Where the job is located
- department: Team or department
- employment_type: Full-time, Part-time, Contract, or Internship
- remote_status: Remote, Hybrid, or On-site

Rules:
1. Only include jobs where you can find BOTH title AND application_url
2. If application_url is relative, make it absolute using base URL: {base_url}
3. Skip navigation links, social media links, and non-job content

Company: {company_name}
Page URL: {page_content['url']}

Page content:
{text}

Links on page:
{links_text}
"""

    try:
        # Use OpenAI's built-in Pydantic support for cleaner structured output
        response = await client.beta.chat.completions.parse(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "Extract job listings from the provided career page content. Return structured data with job titles and application URLs."
                },
                {"role": "user", "content": prompt}
            ],
            response_format=JobExtractionResult
        )

        # Capture token usage
        usage = response.usage
        llm_usage = None
        if usage:
            llm_usage = LLMUsage(
                model=model,
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
                total_tokens=usage.total_tokens,
                cost_cents=_calculate_cost_cents(model, usage.prompt_tokens, usage.completion_tokens),
            )

        # Response is already parsed and validated as a Pydantic object
        result = response.choices[0].message.parsed

        # Handle refusal (if model refuses to extract)
        if response.choices[0].message.refusal:
            logger.warning(f"OpenAI refused to extract jobs: {response.choices[0].message.refusal}")
            return LLMExtractionResult(llm_usage=llm_usage)

        if not result:
            return LLMExtractionResult(llm_usage=llm_usage)

        # Convert to ExtractedJob models
        extracted_jobs = [
            ExtractedJob(
                title=job.title,
                application_url=job.application_url,
                location=job.location,
                department=job.department,
                employment_type=job.employment_type,
                remote_status=job.remote_status
            )
            for job in result.jobs
        ]

        logger.info(f"Extracted {len(extracted_jobs)} jobs from {company_name} career page")
        return LLMExtractionResult(jobs=extracted_jobs, llm_usage=llm_usage)

    except Exception as e:
        raise ScraperException("Failed to extract jobs from page content", e)
