"""
Configuration for the scraper service.

Loads settings from environment variables.
"""

import os


class Config:
    """Simple config from environment variables."""

    def __init__(self):
        self.ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

        # Auth
        self.SCRAPER_AUTH_TOKEN = os.getenv("SCRAPER_AUTH_TOKEN", "dev-token")

        # OpenAI (for LLM extraction)
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

        # Server
        self.PORT = int(os.getenv("PORT", "8080"))

        # Webhook secret for callback authentication
        self.WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
        if not self.WEBHOOK_SECRET and self.ENVIRONMENT not in ("development", "test"):
            raise RuntimeError("WEBHOOK_SECRET environment variable is required in non-development environments")
        if not self.WEBHOOK_SECRET:
            self.WEBHOOK_SECRET = "dev-webhook-secret"

        # Job queue database path
        self.JOB_QUEUE_DB_PATH = os.getenv("JOB_QUEUE_DB_PATH", "/app/data/jobs.db")


config = Config()
