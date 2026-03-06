"""
Configuration for the scraper service.

Loads settings from environment variables, with GCP Secret Manager fallback in production.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load scraper's own .env (overrides inherited env vars from parent process)
_env_path = Path(__file__).parent.parent / ".env"
if _env_path.exists():
    load_dotenv(_env_path, override=True)


def _get_secret(secret_name: str, required: bool = True) -> str:
    """
    Get secret from environment variable, or GCP Secret Manager in production.

    In production on GCE, the VM's service account can access Secret Manager directly.

    Args:
        secret_name: Name of the secret (env var name and Secret Manager secret name)
        required: If True, raises RuntimeError if secret not found in production

    Returns:
        Secret value

    Raises:
        RuntimeError: If required secret not found in production
    """
    # First check environment variable
    value = os.getenv(secret_name)
    if value:
        return value

    # In production, try GCP Secret Manager
    environment = os.getenv("ENVIRONMENT", "development")
    if environment == "production":
        from google.cloud import secretmanager

        client = secretmanager.SecretManagerServiceClient()
        project_id = "melting-479219"
        name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8")

    # In development, return empty string for optional secrets
    if required:
        raise RuntimeError(f"{secret_name} not found in environment (required in production)")

    return ""


class Config:
    """Scraper service configuration from environment variables with Secret Manager fallback."""

    def __init__(self):
        self.ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

        # Auth - pull from Secret Manager in production
        if self.ENVIRONMENT == "production":
            self.SCRAPER_AUTH_TOKEN = _get_secret("SCRAPER_AUTH_TOKEN")
            self.OPENAI_API_KEY = _get_secret("OPENAI_API_KEY")
            self.WEBHOOK_SECRET = _get_secret("SCRAPER_WEBHOOK_SECRET")
        else:
            # Development defaults
            self.SCRAPER_AUTH_TOKEN = os.getenv("SCRAPER_AUTH_TOKEN", "dev-token")
            self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
            self.WEBHOOK_SECRET = os.getenv("SCRAPER_WEBHOOK_SECRET", "dev-webhook-secret")

        # Server
        self.PORT = int(os.getenv("PORT", "8080"))

        # LLM
        self.LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.LLM_MAX_CONCURRENT = int(os.getenv("LLM_MAX_CONCURRENT", "5"))

        # Workers
        self.MAX_WORKERS = int(os.getenv("MAX_WORKERS", "4"))
        self.JOB_TIMEOUT = float(os.getenv("JOB_TIMEOUT", "600"))  # 10 minutes

        # Browser
        self.MAX_BROWSERS = int(os.getenv("MAX_BROWSERS", "4"))
        self.BROWSER_TIMEOUT = float(os.getenv("BROWSER_TIMEOUT", "30"))

        # Pagination (cost control)
        self.MAX_PAGINATION_PAGES = int(os.getenv("MAX_PAGINATION_PAGES", "20"))

        # Webhook
        self.WEBHOOK_TIMEOUT = float(os.getenv("WEBHOOK_TIMEOUT", "30"))
        self.WEBHOOK_RETRIES = int(os.getenv("WEBHOOK_RETRIES", "3"))

        # Backend
        self.BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

        # Residential proxy for bot-protected sites (optional)
        self.RESIDENTIAL_PROXY_URL = _get_secret("RESIDENTIAL_PROXY_URL", required=False)


config = Config()
