"""
Handles inbound callbacks from the scraper microservice.

Processes results from:
- Career page scraping (job discovery)
- Job detail scraping (job enrichment)
- Site crawling (news discovery)

Symmetric with connectors/scraper_client.py (outbound calls).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from melting.core.infrastructure.logging import app_logger

# =============================================================================
# CAREER SCRAPING (Job Discovery)
# =============================================================================


async def handle_career_scrape_result(
    company_id: str,
    jobs: Optional[List[Dict[str, Any]]],
    ats_type: Optional[str],
    career_page_url: Optional[str],
) -> None:
    """
    Process successful career scrape.

    Updates company with ats_type/career_page_url, upserts jobs,
    deactivates missing jobs, publishes SSE event.
    """
    from melting.api.routes.companies import publish_job_event
    from melting.core.dao.companies_dao import companies_dao
    from melting.core.dao.jobs_dao import jobs_dao

    company_update: Dict[str, Any] = {
        "job_scrape_status": "completed",
        "scrape_job_id": None,
        "scrape_started_at": None,  # Clear lock
        "last_job_scrape_at": datetime.now(timezone.utc),
    }
    if ats_type:
        company_update["ats_type"] = ats_type
        # When ATS is detected, career_page_url is the job board URL
        if career_page_url:
            company_update["job_board_url"] = career_page_url
    elif career_page_url:
        # Custom career page (no ATS) - store as career_page_url only
        company_update["career_page_url"] = career_page_url

    await companies_dao.update(company_id, company_update)

    if jobs:
        jobs_with_company = [
            {**job, "company_id": company_id, "scraper_source": ats_type or "company_site"}
            for job in jobs
        ]
        await jobs_dao.bulk_upsert(jobs_with_company)

        active_urls = [job["application_url"] for job in jobs if job.get("application_url")]
        if active_urls:
            await jobs_dao.deactivate_missing_jobs(company_id, active_urls)

    app_logger.info(f"Processed career scrape for company {company_id}: {len(jobs or [])} jobs")

    # Notify frontend via SSE
    await publish_job_event(company_id, {
        "status": "success",
        "job_count": len(jobs or []),
    })


async def handle_career_scrape_failure(
    company_id: str,
    error: Optional[str],
) -> None:
    """
    Process failed career scrape.

    Updates company status, publishes SSE event.
    """
    from melting.api.routes.companies import publish_job_event
    from melting.core.dao.companies_dao import companies_dao

    await companies_dao.update(company_id, {
        "job_scrape_status": "failed",
        "scrape_job_id": None,
        "scrape_started_at": None,  # Clear lock
        "job_scrape_error": error,
    })
    app_logger.warning(f"Career scrape failed for company {company_id}: {error}")

    # Notify frontend via SSE
    await publish_job_event(company_id, {
        "status": "failed",
        "error": error or "Scrape failed",
    })


# =============================================================================
# JOB DETAIL SCRAPING (Job Enrichment)
# =============================================================================


async def handle_job_detail_result(
    job_id: str,
    raw_content: str,
    scraper_source: Optional[str] = None,
) -> None:
    """
    Process successful job detail scrape.

    Extracts structured data via LLM, updates job,
    increments user stats, publishes SSE event.
    """
    from melting.api.routes.companies import publish_job_enrich_event
    from melting.core.dao.jobs_dao import jobs_dao
    from melting.core.dao.users_dao import users_dao
    from melting.core.job_extractor import extract_job_details

    # Look up user_id from jobs table (stored when enrichment was queued)
    user_id = await jobs_dao.get_enrichment_requested_by(job_id)
    if not user_id:
        app_logger.error(f"No enrichment_requested_by found for job {job_id}")
        await jobs_dao.fail_enrichment(job_id, "No user_id found for enrichment request")
        await publish_job_enrich_event(job_id, {
            "status": "failed",
            "error": "No user_id found for enrichment request",
        })
        return

    try:
        # Extract structured data (via LLM for playwright, direct parsing for known ATS)
        app_logger.info(
            f"Calling extract_job_details for job {job_id}, "
            f"content length: {len(raw_content)}, source: {scraper_source}"
        )
        job_details = await extract_job_details(
            raw_content=raw_content,
            user_id=user_id,
            scraper_source=scraper_source,
        )
        app_logger.info(f"extract_job_details completed for job {job_id}")

        # Update job with extracted details
        updated_job = await jobs_dao.complete_enrichment(
            job_id=job_id,
            job_details=job_details
        )

        # Increment user's enrichment count
        await users_dao.increment_jobs_enriched(user_id)

        app_logger.info(f"Job detail extraction complete for job {job_id}")

        # Notify frontend via SSE
        await publish_job_enrich_event(job_id, {
            "status": "success",
            "job": updated_job.model_dump() if updated_job else None,
        })

    except Exception as e:
        # LLM extraction failed
        app_logger.error(f"Job detail extraction failed for job {job_id}: {e}")
        await jobs_dao.fail_enrichment(
            job_id=job_id,
            error="Failed to extract job details"
        )

        # Notify frontend via SSE
        await publish_job_enrich_event(job_id, {
            "status": "failed",
            "error": "Failed to extract job details",
        })
        raise


async def handle_job_detail_failure(
    job_id: str,
    error: Optional[str],
) -> None:
    """
    Process failed job detail scrape.

    Updates job enrichment_status, publishes SSE event.
    """
    from melting.api.routes.companies import publish_job_enrich_event
    from melting.core.dao.jobs_dao import jobs_dao

    error_msg = error or "Scraper failed to fetch job content"

    await jobs_dao.fail_enrichment(
        job_id=job_id,
        error=error_msg
    )
    app_logger.warning(f"Job detail scrape failed for job {job_id}: {error}")

    # Notify frontend via SSE
    await publish_job_enrich_event(job_id, {
        "status": "failed",
        "error": error_msg,
    })


# =============================================================================
# SITE CRAWLING (News Discovery)
# =============================================================================


async def handle_news_crawl_result(
    company_id: str,
    blog_url: Optional[str],
    articles: List[Dict[str, Any]],
) -> None:
    """
    Process successful news crawl.

    Summarizes articles with LLM, stores in DB,
    updates company status, publishes SSE event.
    """
    from melting.api.routes.companies import publish_news_event
    from melting.core.dao.companies_dao import companies_dao

    # Get the user who initiated the request for LLM billing
    company = await companies_dao.get_by_id(company_id)
    requesting_user_id = company.news_requested_by_user_id if company else None

    for article in articles:
        # Try LLM summary, fallback to raw content preview
        summary = await _summarize_article(
            article["title"],
            article["content_preview"],
            user_id=requesting_user_id,
        )

        await companies_dao.upsert_news_article(
            company_id=company_id,
            url=article["url"],
            title=article["title"],
            summary=summary,
            summary_raw=article["content_preview"][:500] if article.get("content_preview") else None,
            published_date=article.get("published_date"),
        )

    # Update company status
    await companies_dao.update_news_status(
        company_id=company_id,
        status="completed",
        blog_url=blog_url,
    )

    app_logger.info(f"Processed news crawl for company {company_id}: {len(articles)} articles")

    # Publish SSE event
    await publish_news_event(company_id, {
        "status": "completed",
        "article_count": len(articles),
    })


async def handle_news_crawl_failure(
    company_id: str,
    error: Optional[str],
) -> None:
    """
    Process failed news crawl.

    Updates company status, records failure for admin,
    publishes SSE event.
    """
    from melting.api.routes.companies import publish_news_event
    from melting.core.dao.companies_dao import companies_dao

    # Update company status
    await companies_dao.update_news_status(
        company_id=company_id,
        status="failed",
        error=error,
    )

    # Record failure for admin tracking
    company = await companies_dao.get_by_id(company_id)
    if company and company.domain:
        await companies_dao.record_news_discovery_failure(
            company_id=company_id,
            domain=company.domain,
            error_reason=error or "unknown",
        )

    app_logger.warning(f"News crawl failed for company {company_id}: {error}")

    # Publish SSE event
    await publish_news_event(company_id, {
        "status": "failed",
        "error": error or "News discovery failed",
    })


# =============================================================================
# PRIVATE HELPERS
# =============================================================================


async def _summarize_article(
    title: str,
    content: str,
    user_id: Optional[str],
) -> Optional[str]:
    """
    Generate 4-5 sentence summary using cheap LLM model.

    Returns None if summarization fails (caller should use summary_raw fallback).
    """
    from melting.core.llm.llm_manager import LLMMessage, get_llm_manager

    if not content or len(content.strip()) < 50:
        return None

    if not user_id:
        app_logger.warning(f"No user_id for article summarization, skipping LLM: {title}")
        return None

    try:
        llm_manager = get_llm_manager()
        response = await llm_manager.chat(
            user_id=user_id,
            messages=[
                LLMMessage(
                    role="user",
                    content=f"""Summarize this article in 4-5 sentences for a job seeker researching this company:

Title: {title}
Content: {content[:2000]}""",
                )
            ],
            model="gpt-4o-mini",
            context_label="NEWS_SUMMARY",
        )
        return response.message.content
    except Exception as e:
        app_logger.warning(f"LLM summarization failed for article '{title}': {e}")
        return None
