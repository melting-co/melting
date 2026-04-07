"""CaptureManager — handles job capture from the Chrome extension."""

from datetime import datetime
from typing import Dict, Optional
from urllib.parse import urlparse

from melting.connectors.apollo_client import apollo_client
from melting.core.company_manager import company_manager
from melting.core.company_tracking_manager import company_tracking_manager
from melting.core.dao.companies_dao import companies_dao
from melting.core.exceptions import ValidationException
from melting.core.job_tracking_manager import job_tracking_manager
from melting.infra.extension_websocket import extension_connection_manager
from melting.infra.logging import app_logger

ATS_DOMAINS = {
    "jobs.ashbyhq.com",
    "jobs.lever.co",
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "apply.workable.com",
    "jobs.dover.com",
    "www.linkedin.com",
    "linkedin.com",
    "www.workatastartup.com",
    "workatastartup.com",
    "wellfound.com",
    "www.wellfound.com",
    "www.viberoles.com",
    "viberoles.com",
}


class CaptureManager:
    async def capture_job(
        self,
        user_id: str,
        title: str,
        company_name: str,
        application_url: str,
        provider: str,
        company_domain: Optional[str] = None,
    ) -> dict:
        self._validate(title, company_name, application_url)

        company = await self._resolve_company(
            company_name, company_domain, application_url, user_id
        )

        existing_job = await companies_dao.get_job_by_url(company.id, application_url)
        if existing_job:
            is_duplicate = True
            job = existing_job
        else:
            job = await companies_dao.create_job(
                {
                    "company_id": company.id,
                    "title": title,
                    "application_url": application_url,
                    "source": f"extension_capture-{provider}",
                    "discovered_at": datetime.utcnow(),
                }
            )
            is_duplicate = False

        await company_tracking_manager.track_company(
            user_id=user_id, company_id=company.id
        )
        await job_tracking_manager.track_job(user_id=user_id, job_id=job.id)

        app_logger.info(
            f"Captured job '{title}' at '{company.name}' "
            f"(duplicate={is_duplicate}, provider={provider})"
        )

        return {
            "status": "duplicate" if is_duplicate else "created",
            "job": {
                "id": job.id,
                "title": job.title,
                "application_url": job.application_url,
            },
            "company": {
                "id": company.id,
                "name": company.name,
                "domain": company.domain,
            },
        }

    def _validate(self, title: str, company_name: str, application_url: str) -> None:
        if not title or not title.strip():
            raise ValidationException("Title is required")
        if len(title) > 500:
            raise ValidationException("Title must be 500 characters or fewer")
        if not company_name or not company_name.strip():
            raise ValidationException("Company name is required")
        if len(company_name) > 200:
            raise ValidationException("Company name must be 200 characters or fewer")

        parsed = urlparse(application_url)
        if not parsed.scheme or not parsed.netloc:
            raise ValidationException("Invalid application URL")

    async def _resolve_company(
        self,
        company_name: str,
        company_domain: Optional[str],
        application_url: str,
        user_id: str,
    ):
        resolved_domain = None

        # Step 1: company_domain provided (from JSON-LD sameAs)?
        if company_domain:
            resolved_domain = company_domain
            company = await company_manager.get_by_domain(resolved_domain)
            if company:
                return company

        # Step 2: URL domain is NOT a known ATS?
        url_domain = urlparse(application_url).hostname
        if url_domain and url_domain not in ATS_DOMAINS:
            if not resolved_domain:
                resolved_domain = url_domain
            company = await company_manager.get_by_domain(url_domain)
            if company:
                return company

        # Step 3: Search DB by company name (exact case-insensitive)
        results = await company_manager.search(company_name, limit=5)
        for result in results:
            if result.name.lower() == company_name.lower():
                return result

        # Step 4: Search Apollo by company name
        apollo_result = await apollo_client.search_company(company_name)
        if apollo_result and apollo_result.get("domain"):
            company = await company_manager.create(apollo_result["domain"], user_id)
            return company

        # Step 5: resolved_domain set but no match yet?
        if resolved_domain:
            try:
                company = await company_manager.create(resolved_domain, user_id)
                return company
            except ValidationException:
                raise ValidationException(
                    f"Could not resolve company '{company_name}'. Try a different name."
                )

        # Step 6: Nothing worked
        raise ValidationException(
            f"Could not resolve company '{company_name}'. Try a different name."
        )


capture_manager = CaptureManager()


async def _handle_capture_job(user_id: str, data: Dict) -> Dict:
    payload = data["data"]
    try:
        result = await capture_manager.capture_job(
            user_id=user_id,
            title=payload["title"],
            company_name=payload["company"],
            application_url=payload["url"],
            provider=payload["provider"],
            company_domain=payload.get("company_domain"),
        )
        return {
            "type": "capture_job_result",
            "correlation_id": data["correlation_id"],
            "data": result,
        }
    except ValidationException as e:
        return {
            "type": "capture_job_result",
            "correlation_id": data["correlation_id"],
            "error": str(e),
        }


extension_connection_manager.register_handler("capture_job", _handle_capture_job)
