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


config = Config()
