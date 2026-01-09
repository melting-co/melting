"""
Configuration validation for Melting

Validates required environment variables at startup to fail fast
if critical configuration is missing.
"""
import os
from typing import List

from melting_v2.core.exceptions import SystemOperationException


class Config:
    """Validates required environment variables at startup"""

    # Required variables - app cannot start without these
    REQUIRED_VARS = [
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
        "JWT_SECRET_KEY",
        "OPENAI_API_KEY",
        "APOLLO_API_KEY",
        "FRONTEND_URL",
    ]

    # System email configuration (for password reset emails)
    # These are optional - password reset will fail gracefully if not configured
    @classmethod
    def get_system_gmail_email(cls) -> str | None:
        """Get the system Gmail account email address"""
        return os.getenv("SYSTEM_GMAIL_EMAIL")

    @classmethod
    def get_system_gmail_refresh_token(cls) -> str | None:
        """Get the encrypted refresh token for the system Gmail account"""
        return os.getenv("SYSTEM_GMAIL_REFRESH_TOKEN_ENCRYPTED")

    @classmethod
    def validate(cls) -> None:
        """
        Validate required environment variables at startup.

        Raises:
            SystemOperationException: If any required environment variables are missing
        """
        from melting_v2.core.infrastructure.logging import app_logger

        missing = cls._get_missing_vars(cls.REQUIRED_VARS)
        if missing:
            error_msg = (
                f"Missing required environment variables: {', '.join(missing)}. "
                f"Application cannot start. Check .env file or environment setup."
            )
            app_logger.error(error_msg)
            raise SystemOperationException(error_msg)

        app_logger.info("Environment configuration validated successfully")

    @classmethod
    def _get_missing_vars(cls, var_list: List[str]) -> List[str]:
        """Get list of missing environment variables"""
        return [var for var in var_list if not os.getenv(var)]

    @classmethod
    def get_environment(cls) -> str:
        """Get current environment (development, test, production)"""
        return os.getenv("ENVIRONMENT", "development").lower()

    @classmethod
    def is_production(cls) -> bool:
        """Check if running in production"""
        return cls.get_environment() in ["production", "prod"]

    @classmethod
    def is_test(cls) -> bool:
        """Check if running in test environment"""
        return cls.get_environment() == "test"

    @classmethod
    def is_development(cls) -> bool:
        """Check if running in development"""
        return cls.get_environment() == "development"

    @classmethod
    def get_scraper_webhook_secret(cls) -> str:
        """Get webhook secret for scraper service callbacks."""
        secret = os.getenv("SCRAPER_WEBHOOK_SECRET")
        if not secret and cls.is_production():
            raise RuntimeError("SCRAPER_WEBHOOK_SECRET is required in production")
        return secret or "dev-webhook-secret"

    @classmethod
    def get_main_app_url(cls) -> str:
        """Get the main app URL for webhook callbacks."""
        url = os.getenv("MAIN_APP_URL")
        if not url and cls.is_production():
            raise RuntimeError("MAIN_APP_URL is required in production")
        return url or "http://localhost:8000"
