"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api import router as api_router
from src.ats import close_all as close_ats_clients
from src.browser import browser_pool
from src.config import config
from src.llm import close as close_llm_client
from src.logging_config import service_logger
from src.queue import worker_pool


def _validate_config() -> None:
    """Validate required configuration at startup."""
    if not config.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY environment variable is required")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    _validate_config()
    service_logger.info("Starting scraper service...")
    await browser_pool.start()
    await worker_pool.start()
    service_logger.info("Scraper service started")

    yield

    service_logger.info("Shutting down scraper service...")
    await worker_pool.shutdown()
    await browser_pool.shutdown()
    await close_ats_clients()
    await close_llm_client()
    service_logger.info("Scraper service stopped")


app = FastAPI(
    title="Melting Scraper Service",
    description="Job discovery scraper for career pages",
    version="2.0.0",
    lifespan=lifespan,
)

app.include_router(api_router)
