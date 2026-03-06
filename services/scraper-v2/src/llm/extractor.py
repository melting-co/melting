"""
LLM-based job extraction from career page content.

Single approach: extract jobs from filtered links, chunked for large pages.
"""

import asyncio
from typing import Dict, List, Optional

from openai import AsyncOpenAI

from src.discovery.models import ExtractedJob, LLMExtractionResult, LLMUsage
from src.exceptions import LLMException
from src.logging_config import service_logger

from .models import JobExtractionResult

LLM_PRICING_PER_1M = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}

CHUNK_SIZE = 50

# Blocklist: URLs to filter OUT (not job links)
URL_BLOCKLIST = [
    'facebook.com', 'twitter.com', 'linkedin.com/company', 'instagram.com',
    'youtube.com', 'tiktok.com', 'threads.com', 'x.com',
    '/privacy', '/terms', '/cookie', '/legal', '/contact', '/about',
    '/blog', '/news', '/press', '/media', '/faq', '/help', '/support',
    'mailto:', 'tel:', 'javascript:', '#',
]

# Navigation link text to filter out
NAV_TEXT_BLOCKLIST = [
    'home', 'careers', 'jobs', 'open positions', 'see careers', 'view all',
    'apply now', 'culture', 'benefits', 'about', 'about us', 'contact',
    'contact us', 'privacy', 'terms', 'login', 'sign in', 'sign up',
]


def _calculate_cost_cents(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    for prefix, (input_price, output_price) in LLM_PRICING_PER_1M.items():
        if model.startswith(prefix):
            input_cost = (prompt_tokens / 1_000_000) * input_price * 100
            output_cost = (completion_tokens / 1_000_000) * output_price * 100
            return round(input_cost + output_cost, 4)
    return 0.0


def _is_blocked_link(link: Dict) -> bool:
    """Check if link should be filtered out (blocklist approach)."""
    href_lower = (link.get('href') or '').lower()
    text_lower = (link.get('text') or '').strip().lower()

    # Block by URL pattern
    for pattern in URL_BLOCKLIST:
        if pattern in href_lower:
            return True

    # Block nav text (exact match)
    if text_lower in NAV_TEXT_BLOCKLIST:
        return True

    return False


def _filter_job_links(links: List[Dict]) -> List[Dict]:
    """Filter links using blocklist approach — keep everything except known non-job links."""
    filtered = []
    for link in links:
        text = (link.get('text') or '').strip()

        # Skip empty or very short text
        if len(text) < 5:
            continue

        # Skip very long text (likely not a job title)
        if len(text) > 300:
            continue

        # Skip blocked links
        if _is_blocked_link(link):
            continue

        filtered.append(link)

    return filtered


async def _extract_chunk(
    client: AsyncOpenAI,
    semaphore: asyncio.Semaphore,
    links: List[Dict],
    base_url: str,
    company_name: str,
    model: str,
    chunk_num: int,
    total_chunks: int,
) -> tuple[List[ExtractedJob], Optional[LLMUsage]]:
    """Extract jobs from a single chunk of links."""
    links_text = "\n".join(
        f"- {link['text'][:120]}: {link['href']}"
        for link in links
    )

    prompt = f"""Extract job listings from these links.

For each link, extract:
- title: Job title (from link text)
- application_url: The href URL
- location: Location if in link text
- department: Department if mentioned
- employment_type: Full-time/Part-time/Contract/Internship if mentioned
- remote_status: Remote/Hybrid/On-site if mentioned

Company: {company_name}
Base URL: {base_url}

Links (chunk {chunk_num}/{total_chunks}):
{links_text}
"""

    async with semaphore:
        response = await client.beta.chat.completions.parse(
            model=model,
            messages=[
                {"role": "system", "content": "Extract job listings from links. Return structured data."},
                {"role": "user", "content": prompt}
            ],
            response_format=JobExtractionResult
        )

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

    result = response.choices[0].message.parsed
    if response.choices[0].message.refusal or not result:
        return [], llm_usage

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

    return extracted_jobs, llm_usage


async def extract_jobs_from_pages(
    client: AsyncOpenAI,
    semaphore: asyncio.Semaphore,
    pages: List[Dict],
    base_url: str,
    company_name: str,
    model: str = "gpt-4o-mini",
) -> LLMExtractionResult:
    """
    Extract jobs from collected page content.

    Filters to job links, chunks them (50/batch), processes concurrently.
    """
    # Collect all links from all pages
    all_links = []
    for page in pages:
        all_links.extend(page.get("links") or [])

    job_links = _filter_job_links(all_links)
    service_logger.info(f"Found {len(job_links)} job links out of {len(all_links)} total")

    if not job_links:
        return LLMExtractionResult(jobs=[], llm_usage=None)

    # Chunk links
    chunks = [job_links[i:i + CHUNK_SIZE] for i in range(0, len(job_links), CHUNK_SIZE)]
    total_chunks = len(chunks)

    service_logger.info(f"Processing {len(job_links)} links in {total_chunks} chunks")

    # Process chunks concurrently
    tasks = [
        _extract_chunk(client, semaphore, chunk, base_url, company_name, model, i + 1, total_chunks)
        for i, chunk in enumerate(chunks)
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Aggregate results
    all_jobs: List[ExtractedJob] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_cost_cents = 0.0

    for i, result in enumerate(results):
        if isinstance(result, Exception):
            service_logger.warning(f"Chunk {i + 1} failed: {result}")
            continue
        jobs, usage = result
        all_jobs.extend(jobs)
        if usage:
            total_prompt_tokens += usage.prompt_tokens
            total_completion_tokens += usage.completion_tokens
            total_cost_cents += usage.cost_cents
        service_logger.info(f"Chunk {i + 1}/{total_chunks}: {len(jobs)} jobs")

    # Deduplicate by URL
    seen_urls = set()
    unique_jobs = []
    for job in all_jobs:
        if job.application_url not in seen_urls:
            seen_urls.add(job.application_url)
            unique_jobs.append(job)

    duplicates = len(all_jobs) - len(unique_jobs)
    service_logger.info(f"Extracted {len(unique_jobs)} unique jobs ({duplicates} duplicates removed)")

    llm_usage = None
    if total_prompt_tokens > 0:
        llm_usage = LLMUsage(
            model=model,
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
            cost_cents=round(total_cost_cents, 4),
        )

    return LLMExtractionResult(jobs=unique_jobs, llm_usage=llm_usage)
