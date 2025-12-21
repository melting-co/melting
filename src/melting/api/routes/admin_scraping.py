"""
Admin API Routes - Career Page Scraping

Protected routes for admin scraping operations. Only accessible by users with is_admin=true.
These routes are for internal Melting developers only.
"""
from typing import Any, Dict

from fastapi import APIRouter, Depends

from melting.api.response_handler import handle_exceptions
from melting.core.auth.auth_middleware import require_admin
from melting.core.auth.request_context import RequestContext
from melting.core.company import company_manager
from melting.tasks import career_scraping

router = APIRouter(prefix="/api/admin/scraping", tags=["admin-scraping"])


@handle_exceptions()
@router.get("/pending")
async def get_pending_career_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get companies pending career page scrape."""
    companies = await career_scraping.get_pending_career_scrapes()

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "total": len(companies)
        }
    }


@handle_exceptions()
@router.get("/failed")
async def get_failed_career_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get companies that failed career page scraping."""
    companies = await career_scraping.get_failed_career_scrapes()

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "total": len(companies)
        }
    }


@handle_exceptions()
@router.get("/no-jobs")
async def get_no_jobs_career_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get companies where scrape succeeded but found 0 jobs (may need review)."""
    companies = await career_scraping.get_no_jobs_career_scrapes()

    return {
        "status": "success",
        "data": {
            "companies": companies,
            "total": len(companies)
        }
    }


@handle_exceptions()
@router.post("/{company_id}")
async def run_career_scrape_for_company(
    company_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Manually trigger career page scrape for a single company."""
    result = await company_manager.scrape_company_careers(company_id)

    return {
        "status": "success",
        "message": f"Scraped {result['jobs_found']} jobs from {result['company_name']}",
        "data": result
    }
