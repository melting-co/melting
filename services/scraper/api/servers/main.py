"""Scraper Microservice — stateless browser automation service for web scraping."""

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ats.registry import close_all as close_all_clients
from core.infrastructure.config import config
from core.infrastructure.exceptions import ScraperException
from core.infrastructure.logging import logger
from worker import worker_pool
from browser.pool import MAX_CONCURRENT_BROWSERS


@asynccontextmanager
async def lifespan(app: FastAPI):
    """App startup and shutdown with worker pool."""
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


from api.routes import health, scraping, queue

app.include_router(health.router)
app.include_router(scraping.router)
app.include_router(scraping.test_router)
app.include_router(queue.router)
