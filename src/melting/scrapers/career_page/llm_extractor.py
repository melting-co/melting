"""
LLM-based job extraction from career page content.

Takes pre-scraped page content (text + links) and uses OpenAI structured output
to extract job listings.
"""
import os
from typing import Dict, List, Optional

from openai import AsyncOpenAI
from pydantic import BaseModel

from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger
from melting.scrapers.career_page.models import ExtractedJob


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
) -> List[ExtractedJob]:
    """
    Extract job listings from pre-scraped page content using LLM.

    Takes already-scraped content from Playwright and uses OpenAI structured output
    to extract job listings.

    Args:
        page_content: Output from extract_page_content() - has 'text', 'links', 'url'
        base_url: Base URL for making relative links absolute
        company_name: Company name for context
        model: OpenAI model to use (default: gpt-4o-mini for cost efficiency)

    Returns:
        List of ExtractedJob with title + application_url (required) + optional fields

    Raises:
        SystemOperationException: If extraction fails
    """
    api_key = os.getenv("OPENAI_API_KEY")
    client = AsyncOpenAI(api_key=api_key)

    # Truncate content if too long (50KB limit)
    text = page_content["text"][:50000]

    # Format links for the prompt
    links_text = ""
    if page_content.get("links"):
        links_text = "\n".join(
            f"- {link['text']}: {link['href']}"  # noqa: external scraper data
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

        # Response is already parsed and validated as a Pydantic object
        result = response.choices[0].message.parsed

        # Handle refusal (if model refuses to extract)
        if response.choices[0].message.refusal:
            app_logger.warning(f"OpenAI refused to extract jobs: {response.choices[0].message.refusal}")
            return []

        if not result:
            return []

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

        app_logger.info(f"Extracted {len(extracted_jobs)} jobs from {company_name} career page")
        return extracted_jobs

    except Exception as e:
        raise SystemOperationException("Failed to extract jobs from page content", e)
