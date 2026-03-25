"""Culture analysis pipeline: scrape company pages and generate culture review via LLM."""

import json
from typing import Dict, List, Optional, Tuple

from src.browser.pool import browser_pool
from src.culture.models import CultureReviewResult
from src.culture.prompts import CULTURE_ANALYSIS_PROMPT
from src.llm.client import get_client, get_semaphore
from src.logging_config import service_logger

# Pages to attempt scraping (in priority order)
ABOUT_PATHS = ["/about", "/about-us", "/company"]
CULTURE_PATHS = ["/culture", "/life", "/values"]


async def analyze_company_culture(
    company_name: str,
    website: str,
    career_page_url: Optional[str] = None,
) -> Dict:
    """Scrape company pages and generate culture review via LLM."""
    pages_content, sources_used, source_urls = await _scrape_company_pages(
        website, career_page_url
    )

    if not pages_content:
        raise ValueError("No public pages found")

    review = await _generate_culture_review(company_name, pages_content)

    # Adjust confidence based on pages scraped
    page_count = len(sources_used)
    confidence_lookup = {1: 0.2, 2: 0.5, 3: 0.8}
    if page_count not in confidence_lookup:
        raise ValueError(f"Unexpected page count: {page_count}")
    confidence_base = confidence_lookup[page_count]
    review["confidence_score"] = min(
        max(review["confidence_score"], confidence_base),
        confidence_base + 0.2,
    )
    review["sources_used"] = sources_used
    review["source_urls"] = source_urls

    # Validate with Pydantic
    result = CultureReviewResult.model_validate(review)
    return result.model_dump()


async def _scrape_company_pages(
    website: str,
    career_page_url: Optional[str] = None,
) -> Tuple[List[str], List[str], List[str]]:
    """Scrape up to 3 company pages. Returns (contents, source_names, source_urls)."""
    contents = []
    sources = []
    urls = []

    # Normalize website URL
    base_url = website.rstrip("/")
    if not base_url.startswith("http"):
        base_url = f"https://{base_url}"

    # 1. Careers page
    if career_page_url:
        content = await _fetch_page(career_page_url)
        if content:
            contents.append(f"=== CAREERS PAGE ===\n{content}")
            sources.append("careers_page")
            urls.append(career_page_url)

    # 2. About page (try multiple paths)
    for path in ABOUT_PATHS:
        url = f"{base_url}{path}"
        content = await _fetch_page(url)
        if content:
            contents.append(f"=== ABOUT PAGE ===\n{content}")
            sources.append("about_page")
            urls.append(url)
            break

    # 3. Culture page (try multiple paths)
    for path in CULTURE_PATHS:
        url = f"{base_url}{path}"
        content = await _fetch_page(url)
        if content:
            contents.append(f"=== CULTURE PAGE ===\n{content}")
            sources.append("culture_page")
            urls.append(url)
            break

    return contents, sources, urls


async def _fetch_page(url: str) -> Optional[str]:
    """Fetch a single page using the browser pool. Returns text content or None."""
    try:
        async with browser_pool.acquire() as browser:
            page = await browser.new_page()
            try:
                response = await page.goto(url, wait_until="domcontentloaded", timeout=15000)
                if not response or response.status >= 400:
                    return None

                # Extract text content
                content = await page.evaluate("() => document.body.innerText")
                if not content or len(content.strip()) < 100:
                    return None

                # Truncate to avoid excessive LLM costs
                return content[:15000]
            finally:
                await page.close()
    except Exception as e:
        service_logger.warning(f"Failed to fetch {url}: {e}")
        return None


async def _generate_culture_review(
    company_name: str,
    pages_content: List[str],
) -> Dict:
    """Send scraped content to LLM for culture analysis."""
    combined_content = "\n\n".join(pages_content)

    prompt = CULTURE_ANALYSIS_PROMPT.format(
        company_name=company_name,
        page_contents=combined_content,
    )

    client = get_client()
    semaphore = get_semaphore()

    async with semaphore:
        response = await client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="gpt-4o-mini",
            temperature=0.2,
        )

    response_text = response.choices[0].message.content.strip()

    # Strip markdown code blocks if present
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        if lines[-1].strip() == "```":
            response_text = "\n".join(lines[1:-1])
        else:
            response_text = "\n".join(lines[1:])

    return json.loads(response_text)
