"""Scraper Microservice — stateless browser automation service for web scraping."""

import functools
import ipaddress
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Callable, List, Literal, Optional
from urllib.parse import urlparse

import psutil
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from playwright.async_api import async_playwright
from pydantic import BaseModel

from ats.registry import close_all as close_all_clients
from browser import browser_pool
from browser.pool import MAX_CONCURRENT_BROWSERS
from config import config
from exceptions import ScraperException
from health import get_system_health, is_healthy
from logging_config import logger
from jobs.detail import fetch_job_content
from worker import worker_pool


WEBHOOK_API_VERSION = "1.0"


class QueueCareerRequest(BaseModel):
    company_id: str
    domain: str
    company_name: str
    career_page_url: Optional[str] = None
    webhook_url: str


class QueueCareerResponse(BaseModel):
    job_id: str
    status: str
    is_duplicate: bool


class ScrapeJobWebhookPayload(BaseModel):
    webhook_api_version: str = WEBHOOK_API_VERSION
    job_id: str
    company_id: str
    status: Literal["completed", "failed"]
    jobs: Optional[List[dict]] = None
    ats_type: Optional[str] = None
    career_page_url: Optional[str] = None
    error: Optional[str] = None


class QueueJobDetailRequest(BaseModel):
    job_id: str
    application_url: str
    scraper_source: Optional[str] = None
    webhook_url: str


class QueueJobDetailResponse(BaseModel):
    queue_job_id: str
    job_id: str
    status: str
    is_duplicate: bool


class JobDetailWebhookPayload(BaseModel):
    webhook_api_version: str = WEBHOOK_API_VERSION
    queue_job_id: str
    job_id: str
    status: Literal["completed", "failed"]
    raw_content: Optional[str] = None
    content_type: Optional[Literal["markdown", "html", "text"]] = None
    scraper_source: Optional[str] = None
    error: Optional[str] = None


class FetchJobRequest(BaseModel):
    url: str
    scraper_source: str | None = None


def _get_allowed_webhook_hosts() -> set:
    env_hosts = os.getenv("ALLOWED_WEBHOOK_HOSTS", "")
    if env_hosts:
        return {h.strip().lower() for h in env_hosts.split(",") if h.strip()}

    return {
        "localhost",
        "127.0.0.1",
        "melting.live",
        "api.melting.live",
    }


def _is_valid_ip(hostname: str) -> bool:
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def _is_private_ip(hostname: str) -> bool:
    ip = ipaddress.ip_address(hostname)
    return ip.is_private or ip.is_loopback or ip.is_reserved


def _validate_webhook_url(url: str) -> bool:
    if not url:
        return False

    try:
        parsed = urlparse(url)
    except Exception:
        return False

    if parsed.scheme not in ("http", "https"):
        return False

    hostname = parsed.hostname
    if not hostname:
        return False

    hostname = hostname.lower()
    allowed_hosts = _get_allowed_webhook_hosts()

    if hostname in allowed_hosts:
        return True

    for allowed in allowed_hosts:
        if hostname.endswith(f".{allowed}"):
            return True

    if hostname not in ("localhost", "127.0.0.1"):
        if _is_valid_ip(hostname) and _is_private_ip(hostname):
            logger.warning(f"Rejected webhook URL with private IP: {hostname}")
            return False

    logger.warning(f"Rejected webhook URL with non-allowed host: {hostname}")
    return False


def validate_webhook_url(webhook_url_field: str = "webhook_url") -> Callable:
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            request = kwargs.get("request")
            if request is None:
                for arg in args:
                    if hasattr(arg, webhook_url_field):
                        request = arg
                        break

            if request is not None:
                webhook_url = getattr(request, webhook_url_field, None)
                if webhook_url and not _validate_webhook_url(webhook_url):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid webhook URL. Must be an allowed host."
                    )

            return await func(*args, **kwargs)
        return wrapper
    return decorator


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Scraper service starting...")
    logger.info(f"Environment: {config.ENVIRONMENT}")
    logger.info(f"Max concurrent browsers: {MAX_CONCURRENT_BROWSERS}")

    await worker_pool.start()

    yield

    logger.info("Scraper service shutting down...")
    await worker_pool.stop()
    await close_all_clients()
    logger.info("Scraper service shutdown complete")


app = FastAPI(
    title="Melting Scraper Service",
    description="Stateless browser automation for web scraping",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8000",
        "https://api.melting.live",
        "https://melting.live",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

PUBLIC_PATHS = {"/health", "/health/status", "/health/browser", "/health/detailed", "/docs", "/openapi.json"}


@app.middleware("http")
async def auth_and_logging_middleware(request: Request, call_next):
    start_time = datetime.now()
    path = request.url.path

    if path not in PUBLIC_PATHS:
        auth_header = request.headers.get("Authorization")

        if not auth_header or not auth_header.startswith("Bearer "):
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

    response = await call_next(request)

    duration_ms = (datetime.now() - start_time).total_seconds() * 1000
    logger.info(f"{request.method} {path} - {response.status_code} - {duration_ms:.0f}ms")

    return response


@app.exception_handler(ScraperException)
async def scraper_exception_handler(request: Request, exc: ScraperException):
    logger.error(f"Scraper error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "status": "failed",
            "message": exc.message,
            "error": str(exc.original_error) if exc.original_error else None
        }
    )


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/health/status", tags=["Health"])
async def health_status():
    return {
        "status": "ok",
        "browser_concurrency": browser_pool.get_status()
    }


@app.get("/health/browser", tags=["Health"])
async def health_browser():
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


@app.get("/health/detailed", tags=["Health"])
async def health_detailed():
    system_health = get_system_health()
    queue_stats = worker_pool.get_stats()

    return {
        "status": "ok" if is_healthy() else "degraded",
        "system": system_health,
        "queue": queue_stats,
    }


@app.post("/queue/career", response_model=QueueCareerResponse, tags=["Queue"])
@validate_webhook_url()
async def queue_career_scrape(request: QueueCareerRequest):
    logger.info(f"Queueing career scrape for {request.company_name} ({request.company_id})")

    result = await worker_pool.enqueue(
        job_type="career",
        company_id=request.company_id,
        payload={
            "domain": request.domain,
            "company_name": request.company_name,
            "career_page_url": request.career_page_url,
        },
        webhook_url=request.webhook_url,
    )

    return QueueCareerResponse(
        job_id=result["job_id"],
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@app.post("/queue/job-detail", response_model=QueueJobDetailResponse, tags=["Queue"])
@validate_webhook_url()
async def queue_job_detail_scrape(request: QueueJobDetailRequest):
    logger.info(f"Queueing job detail scrape for job {request.job_id} ({request.application_url})")

    result = await worker_pool.enqueue(
        job_type="job_detail",
        company_id=request.job_id,
        payload={
            "job_id": request.job_id,
            "application_url": request.application_url,
            "scraper_source": request.scraper_source,
        },
        webhook_url=request.webhook_url,
    )

    return QueueJobDetailResponse(
        queue_job_id=result["job_id"],
        job_id=request.job_id,
        status="queued",
        is_duplicate=result["is_duplicate"],
    )


@app.get("/queue/stats", tags=["Queue"])
async def get_queue_stats():
    return {
        "status": "success",
        "data": {
            "queue_stats": worker_pool.get_stats(),
            "browser_concurrency": browser_pool.get_status(),
        }
    }


@app.post("/scrape/job", tags=["Scraping"])
async def scrape_job(request: FetchJobRequest):
    logger.info(f"Fetching job content: {request.url}")

    try:
        result = await fetch_job_content(
            application_url=request.url,
            scraper_source=request.scraper_source,
        )

        # title is optional in result — not all sources provide it
        title = result["title"] if "title" in result else "Unknown"
        logger.info(
            f"Successfully fetched job via {result['source']}: "
            f"{title} ({len(result['content'])} chars)"
        )

        return {
            "status": "success",
            "data": result,
        }

    except ScraperException as e:
        logger.error(f"Job fetch error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Job fetch error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch job: {str(e)}")


@app.post("/test-browser", tags=["Testing"])
async def test_browser():
    logger.info("Testing browser launch and navigation...")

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

                context = await browser.new_context()
                page = await context.new_page()

                await page.goto("https://example.com", wait_until="domcontentloaded")
                title = await page.title()

                await browser.close()

            logger.info(f"Browser test successful: {title}")
            return {
                "status": "success",
                "title": title,
                "message": "Playwright is working correctly!"
            }

        except Exception as e:
            logger.error(f"Browser test failed: {e}")
            raise HTTPException(status_code=500, detail=f"Browser test failed: {str(e)}")
