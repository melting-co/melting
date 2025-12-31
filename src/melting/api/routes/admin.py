"""
Admin API Routes

Protected routes for admin operations. Only accessible by users with is_admin=true.
These routes are for internal Melting developers only.
"""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.admin import get_admin_manager
from melting.core.auth.auth_middleware import require_admin
from melting.core.auth.request_context import RequestContext

router = APIRouter(prefix="/api/admin")


class UpdateUserRequest(BaseModel):
    """Request model for updating user"""
    is_active: bool | None = None
    is_admin: bool | None = None


# ============================================
# USER MANAGEMENT
# ============================================


@handle_exceptions()
@router.get("/users")
async def list_users(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """List all users (admin only)"""
    admin_manager = get_admin_manager()
    users = await admin_manager.get_all_users()

    return {
        "status": "success",
        "data": {
            "users": users,
            "total": len(users)
        }
    }


@handle_exceptions()
@router.get("/users/{user_id}")
async def get_user(
    user_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Get user details (admin only)"""
    admin_manager = get_admin_manager()
    user_details = await admin_manager.get_user_details(user_id)

    return {
        "status": "success",
        "data": user_details
    }


@handle_exceptions()
@router.put("/users/{user_id}")
async def update_user(
    user_id: str,
    request: UpdateUserRequest,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Modify user status flags like is_active or is_admin"""
    admin_manager = get_admin_manager()

    # Build update dict from non-None fields
    update_data = {}
    if request.is_active is not None:
        update_data["is_active"] = request.is_active
    if request.is_admin is not None:
        update_data["is_admin"] = request.is_admin

    updated_user = await admin_manager.update_user(
        user_id=user_id,
        admin_user_id=user.user_id,
        data=update_data
    )

    return {
        "status": "success",
        "message": "User updated successfully",
        "data": updated_user
    }


@handle_exceptions()
@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Hard delete user and cascade to all related data"""
    admin_manager = get_admin_manager()
    result = await admin_manager.delete_user(
        user_id=user_id,
        admin_user_id=user.user_id
    )

    return {
        "status": "success",
        "message": result["message"]
    }


@handle_exceptions()
@router.post("/users/{user_id}/reset-password")
async def reset_user_password(
    user_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """Generate temporary password and require change on next login"""
    admin_manager = get_admin_manager()
    result = await admin_manager.reset_user_password(
        user_id=user_id,
        admin_user_id=user.user_id
    )

    return {
        "status": "success",
        "message": result["message"],
        "data": {
            "temporary_password": result["temporary_password"]
        }
    }


# ============================================
# USAGE STATS
# ============================================


@handle_exceptions()
@router.get("/usage")
async def get_platform_usage(
    period: str = "month",
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get platform-wide usage stats for all services (admin only).

    Query params:
        period: 'month' or 'day' (default: 'month')

    Returns:
        {
            "status": "success",
            "data": {
                "apollo": {
                    "units_used": 500,
                    "request_count": 50,
                    "user_count": 5,
                    "quota": {"limit": 1000, "remaining": 500}
                },
                "gmail": {
                    "units_used": 200,
                    "request_count": 200,
                    "user_count": 3,
                    "quota": null
                },
                "openai": {
                    "units_used": 50000,
                    "request_count": 100,
                    "user_count": 8,
                    "quota": {"limit": 100000, "remaining": 50000}
                },
                "period": "month",
                "period_value": "2025-12"
            }
        }
    """
    admin_manager = get_admin_manager()
    usage_stats = await admin_manager.get_platform_usage_stats(period=period)

    return {
        "status": "success",
        "data": usage_stats
    }


@handle_exceptions()
@router.get("/usage/{service_type}/by-user")
async def get_usage_by_user(
    service_type: str,
    period: str = "month",
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get per-user breakdown for a specific service (admin only).

    Path params:
        service_type: 'apollo', 'gmail', or 'openai'

    Query params:
        period: 'month' or 'day' (default: 'month')

    Returns:
        {
            "status": "success",
            "data": {
                "service_type": "apollo",
                "period": "month",
                "period_value": "2025-12",
                "users": [
                    {"user_id": "...", "username": "alice", "units_used": 150, "request_count": 15},
                    {"user_id": "...", "username": "bob", "units_used": 100, "request_count": 10}
                ]
            }
        }
    """
    admin_manager = get_admin_manager()
    usage_by_user = await admin_manager.get_usage_by_user(
        service_type=service_type,
        period=period
    )

    return {
        "status": "success",
        "data": usage_by_user
    }


# ============================================
# SCRAPING VISIBILITY
# ============================================


@handle_exceptions()
@router.get("/scraping/problems")
async def get_problematic_scrapes(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get companies with problematic scrape results (admin only).

    Returns:
        {
            "status": "success",
            "data": {
                "failed": {
                    "companies": [...],
                    "total": 5
                },
                "no_jobs": {
                    "companies": [...],
                    "total": 12
                }
            }
        }
    """
    admin_manager = get_admin_manager()
    result = await admin_manager.get_problematic_scrapes()

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.get("/scraping/undelivered")
async def get_undelivered_scrape_results(
    since_hours: int = 24,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get scraper job results that weren't delivered via webhook (admin only).

    Used to diagnose and recover from webhook delivery failures.

    Args:
        since_hours: Look at jobs completed within this many hours (default: 24)

    Returns:
        List of undelivered job results with full data
    """
    from melting.connectors.scraper_client import scraper_client

    if not scraper_client._is_configured():
        return {
            "status": "success",
            "data": {
                "message": "Scraper service not configured",
                "count": 0,
                "jobs": []
            }
        }

    jobs = await scraper_client.get_undelivered_results(since_hours=since_hours)

    return {
        "status": "success",
        "data": {
            "count": len(jobs),
            "jobs": jobs
        }
    }


@handle_exceptions()
@router.post("/scraping/recover")
async def recover_undelivered_results(
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Manually recover undelivered scraper results (admin only).

    Fetches all undelivered job results from scraper and processes them
    as if the webhook had succeeded.
    """
    from melting.connectors.scraper_client import scraper_client
    from melting.core.company.company_manager import company_manager

    if not scraper_client._is_configured():
        return {
            "status": "success",
            "data": {
                "message": "Scraper service not configured",
                "recovered": 0,
                "failed": 0
            }
        }

    jobs = await scraper_client.get_undelivered_results(since_hours=24)

    if not jobs:
        return {
            "status": "success",
            "data": {
                "message": "No undelivered results to recover",
                "recovered": 0,
                "failed": 0
            }
        }

    recovered = 0
    failed = 0

    for job in jobs:
        company_id = job["company_id"]
        status = job["status"]

        try:
            if status == "completed" and job.get("result"):
                result = job["result"]
                await company_manager.process_career_scrape_result(
                    company_id=company_id,
                    jobs=result.get("jobs"),
                    ats_type=result.get("source"),
                    career_page_url=result.get("career_page_url"),
                )
                recovered += 1
            elif status == "failed":
                await company_manager.handle_career_scrape_failure(
                    company_id=company_id,
                    error=job["error"],
                )
                recovered += 1
        except Exception:
            failed += 1

    return {
        "status": "success",
        "data": {
            "message": f"Recovered {recovered} results",
            "recovered": recovered,
            "failed": failed
        }
    }


# ============================================
# NEWS DISCOVERY FAILURES
# ============================================


class ResolveNewsFailureRequest(BaseModel):
    """Request model for resolving a news discovery failure"""
    blog_url: str | None = None  # Optional manual blog URL override


@handle_exceptions()
@router.get("/news-failures")
async def get_news_discovery_failures(
    limit: int = 100,
    include_resolved: bool = False,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Get companies where news discovery failed (admin only).

    Returns companies where the scraper couldn't find a blog/news page.
    Admins can review these and either:
    - Resolve them (mark as not having a blog)
    - Set a manual blog URL
    - Retry the discovery

    Query params:
        limit: Max failures to return (default: 100)
        include_resolved: Include already-resolved failures (default: False)

    Returns:
        {
            "status": "success",
            "data": {
                "failures": [
                    {
                        "id": "...",
                        "company_id": "...",
                        "company_name": "Acme Corp",
                        "domain": "acme.com",
                        "error_reason": "no_blog_found",
                        "attempted_paths": ["/blog", "/news", ...],
                        "created_at": "2024-12-30T...",
                        "resolved_at": null,
                        "blog_url": null
                    }
                ],
                "total": 5
            }
        }
    """
    from melting.core.company.company_manager import company_manager

    result = await company_manager.get_news_discovery_failures(
        limit=limit,
        include_resolved=include_resolved,
    )

    return {
        "status": "success",
        "data": result
    }


@handle_exceptions()
@router.post("/news-failures/{company_id}/resolve")
async def resolve_news_discovery_failure(
    company_id: str,
    request: ResolveNewsFailureRequest,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Mark a news discovery failure as resolved (admin only).

    Use this when:
    - Company genuinely doesn't have a blog (resolve without blog_url)
    - Admin manually found the blog URL (resolve with blog_url)

    If blog_url is provided, it will be set on the company and
    news_status will be marked as 'completed'.

    Path params:
        company_id: Company UUID

    Body:
        blog_url: Optional manual blog URL to set
    """
    from melting.core.company.company_manager import company_manager

    result = await company_manager.resolve_news_discovery_failure(
        company_id=company_id,
        blog_url_override=request.blog_url,
    )

    return {
        "status": "success",
        "message": "News discovery failure resolved",
        "data": result
    }


@handle_exceptions()
@router.post("/news-failures/{company_id}/retry")
async def retry_news_discovery(
    company_id: str,
    user: RequestContext = Depends(require_admin)
) -> Dict[str, Any]:
    """
    Clear failure and re-queue news discovery (admin only).

    Use this when:
    - The scraper may have been improved since the failure
    - You want to retry after a transient error

    Deletes the failure record and queues a new discovery job.

    Path params:
        company_id: Company UUID
    """
    from melting.core.company.company_manager import company_manager

    result = await company_manager.retry_news_discovery(company_id)

    return {
        "status": "success",
        "message": "News discovery retry queued",
        "data": result
    }
