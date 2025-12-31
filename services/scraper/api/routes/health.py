"""
Health Check Routes

Public endpoints for monitoring service health.
"""

from fastapi import APIRouter, HTTPException
from playwright.async_api import async_playwright

from core.infrastructure.health import get_system_health, is_healthy
from core.infrastructure.logging import logger
from core.queue.job_queue import job_queue
from scrapers.playwright import browser_pool

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
async def health():
    """Basic health check."""
    return {"status": "ok", "version": "1.0.0"}


@router.get("/status")
async def health_status():
    """
    Get browser concurrency status.

    Returns current active browsers, queued requests, and max capacity.
    """
    return {
        "status": "ok",
        "browser_concurrency": browser_pool.get_status()
    }


@router.get("/browser")
async def health_browser():
    """
    Deep health check - verify browser can launch.

    This is slower (~2-3 seconds) but proves Playwright works.
    Respects browser concurrency limits.
    """
    async with browser_pool.acquire():
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=True,
                    args=[
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu",
                        "--single-process",
                    ]
                )
                version = browser.version
                await browser.close()

            return {
                "status": "ok",
                "browser": "healthy",
                "chromium_version": version
            }
        except Exception as e:
            logger.error(f"Browser health check failed: {e}")
            raise HTTPException(status_code=503, detail=f"Browser unhealthy: {str(e)}")


@router.get("/detailed")
async def health_detailed():
    """
    Detailed health check with system metrics.

    Returns memory, CPU, browser slot, and queue status.
    Use for monitoring dashboards.

    Response:
        {
            "status": "ok" | "degraded",
            "system": {
                "memory_percent": 45.2,
                "memory_available_gb": 8.5,
                "cpu_percent": 23.1,
                "browser_slots": {"active": 1, "max": 4, "queued": 0, "available": 3}
            },
            "queue": {...queue stats...}
        }
    """
    health = get_system_health()
    queue_stats = await job_queue.get_queue_stats()

    return {
        "status": "ok" if is_healthy() else "degraded",
        "system": health,
        "queue": queue_stats,
    }
