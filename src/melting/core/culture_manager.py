"""
CultureManager - manages culture review lifecycle.

Handles triggering analysis via scraper, processing webhooks,
retrieving reviews, and refreshing stale reviews.
"""

from typing import Any, Dict, Optional

from melting.connectors.scraper_client import scraper_client
from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.culture_dao import culture_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException
from melting.core.models.common import AsyncOperationStatus, WebhookProcessingResult
from melting.core.models.schemas import CultureReview
from melting.infra.logging import app_logger


class CultureManager:

    async def get_review(self, company_id: str) -> Optional[CultureReview]:
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        review_data = await culture_dao.get_review(company_id)
        if not review_data:
            return None

        review = review_data["review"]
        return CultureReview(
            company_id=company_id,
            vibe_tags=review["vibe_tags"],
            summary=review["summary"],
            pros=review["pros"],
            cons=review["cons"],
            confidence_score=review["confidence_score"],
            sources_used=review["sources_used"],
            source_urls=review["source_urls"],
            generated_at=review_data["generated_at"],
            status=review_data["status"],
        )

    async def trigger_analysis(self, company_id: str) -> AsyncOperationStatus:
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        if not company.website:
            raise ValidationException("Company does not have a website configured")

        if company.culture_review_status in ("queued", "processing"):
            return AsyncOperationStatus(
                status="pending",
                company_id=company_id,
                message="Culture analysis already in progress.",
            )

        await companies_dao.update(company_id, {"culture_review_status": "queued"})

        queue_result = await scraper_client.queue_culture_analysis(
            company_id=company_id,
            company_name=company.name,
            website=company.website,
            career_page_url=company.career_page_url,
        )

        app_logger.info(f"Queued culture analysis for company: {company_id}")

        return AsyncOperationStatus(
            status="queued",
            company_id=company_id,
            job_id=queue_result.get("job_id"),
        )

    async def get_scraped_content(self, company_id: str) -> Optional[Dict[str, Any]]:
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        return await culture_dao.get_scraped_content(company_id)

    async def save_review(self, company_id: str, review: Dict[str, Any]) -> None:
        """Save a culture review (from MCP tool / Claude analysis)."""
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException("Company not found")

        await culture_dao.save_review(company_id, review)
        app_logger.info(f"Culture review saved for company {company_id}")

    async def process_webhook(
        self,
        company_id: str,
        success: bool,
        scraped_content: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ) -> WebhookProcessingResult:
        if not success:
            await companies_dao.update(company_id, {
                "culture_review_status": "failed",
                "culture_review_error": error,
            })
            app_logger.warning(f"Culture scraping failed for company {company_id}: {error}")
            return WebhookProcessingResult(status="failed", error=error or "Culture scraping failed")

        await culture_dao.save_scraped_content(company_id, scraped_content)
        app_logger.info(f"Culture pages scraped for company {company_id}")
        return WebhookProcessingResult(status="success")

    async def refresh_reviews(self, max_age_days: int = 90, limit: int = 50) -> int:
        companies = await culture_dao.get_companies_needing_refresh(
            max_age_days=max_age_days,
            limit=limit,
        )

        queued_count = 0
        for company in companies:
            try:
                await companies_dao.update(company.id, {"culture_review_status": "queued"})
                await scraper_client.queue_culture_analysis(
                    company_id=company.id,
                    company_name=company.name,
                    website=company.website,
                    career_page_url=company.career_page_url,
                )
                queued_count += 1
            except Exception as e:
                app_logger.warning(f"Failed to queue culture refresh for {company.id}: {e}")

        app_logger.info(f"Queued {queued_count} companies for culture review refresh")
        return queued_count

    async def queue_for_company(self, company_id: str, company_name: str, website: str, career_page_url: Optional[str] = None) -> None:
        """Queue culture analysis for a newly created company. Best-effort — failures are logged, not raised."""
        try:
            await scraper_client.queue_culture_analysis(
                company_id=company_id,
                company_name=company_name,
                website=website,
                career_page_url=career_page_url,
            )
            await companies_dao.update(company_id, {"culture_review_status": "queued"})
            app_logger.info(f"Auto-queued culture analysis for new company {company_id}")
        except Exception as e:
            app_logger.warning(f"Failed to auto-queue culture analysis for {company_id}: {e}")


culture_manager = CultureManager()
