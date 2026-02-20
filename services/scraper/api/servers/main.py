"""
Scraper Microservice

Stateless browser automation service for web scraping.
Runs on GCE VM with Playwright/Chromium.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ats.registry import close_all as close_all_clients
from core.infrastructure.config import config
from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from core.queue.job_queue import job_queue
from core.queue.worker import background_worker
from scrapers.playwright.browser_pool import MAX_CONCURRENT_BROWSERS


# =============================================================================
# App Lifecycle
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """App startup and shutdown with job queue and background worker."""
    from contextlib import suppress

    logger.info("Scraper service starting...")
    logger.info(f"Environment: {config.ENVIRONMENT}")
    logger.info(f"Max concurrent browsers: {MAX_CONCURRENT_BROWSERS}")

    # Initialize job queue
    await job_queue.initialize()

    # Recover any stale jobs from previous crash
    recovered = await job_queue.recover_stale_jobs()
    if recovered > 0:
        logger.info(f"Recovered {recovered} stale jobs on startup")

    # Start background worker
    await background_worker.start()

    # Schedule daily cleanup task
    cleanup_task = None

    async def cleanup_loop():
        while True:
            # Run cleanup immediately on startup, then every 24 hours
            deleted = await job_queue.cleanup_old_jobs(days=7)
            if deleted > 0:
                logger.info(f"Cleaned up {deleted} old jobs from queue")
            await asyncio.sleep(86400)  # 24 hours

    cleanup_task = asyncio.create_task(cleanup_loop())

    yield

    # Shutdown
    logger.info("Scraper service shutting down...")

    if cleanup_task:
        cleanup_task.cancel()
        with suppress(asyncio.CancelledError):
            await cleanup_task

    await background_worker.stop()
    await close_all_clients()

    logger.info("Scraper service shutdown complete")


app = FastAPI(
    title="Melting Scraper Service",
    description="Stateless browser automation for web scraping",
    version="1.0.0",
    lifespan=lifespan,
)


# =============================================================================
# Middleware Stack
# =============================================================================

# CORS - Allow requests from main app only
# Tightened to specific methods/headers for security
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",      # Local main app
        "https://api.melting.live",   # Production main app
        "https://melting.live",       # Production frontend
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


# Paths that don't require authentication
PUBLIC_PATHS = {"/health", "/health/status", "/health/browser", "/health/detailed", "/docs", "/openapi.json"}


@app.middleware("http")
async def auth_and_logging_middleware(request: Request, call_next):
    """
    Combined middleware for:
    1. Request logging
    2. Token authentication (except public paths)
    """
    start_time = datetime.now()
    path = request.url.path

    # Auth check (skip for public paths)
    if path not in PUBLIC_PATHS:
        auth_header = request.headers.get("Authorization", "")

        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"status": "failed", "message": "Missing or invalid Authorization header"}
            )

        token = auth_header.replace("Bearer ", "")
        if token != config.SCRAPER_AUTH_TOKEN:
            return JSONResponse(
                status_code=401,
                content={"status": "failed", "message": "Invalid authentication token"}
            )

    # Process request
    response = await call_next(request)

    # Log request
    duration_ms = (datetime.now() - start_time).total_seconds() * 1000
    logger.info(f"{request.method} {path} - {response.status_code} - {duration_ms:.0f}ms")

    return response


# =============================================================================
# Exception Handler
# =============================================================================

@app.exception_handler(ScraperException)
async def scraper_exception_handler(request: Request, exc: ScraperException):
    """Handle scraper errors with consistent response format."""
    logger.error(f"Scraper error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "status": "failed",
            "message": exc.message,
            "error": str(exc.original_error) if exc.original_error else None
        }
    )


# =============================================================================
# Router Includes
# =============================================================================

from api.routes import health, scraping, queue

# Health endpoints (public)
app.include_router(health.router)

# Scraping endpoints (authenticated)
app.include_router(scraping.router)
app.include_router(scraping.test_router)

# Queue endpoints (authenticated)
app.include_router(queue.router)
