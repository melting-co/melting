"""Custom exceptions for scraper service."""


class ScraperException(Exception):
    """Base exception for scraper errors."""

    pass


class AtsException(ScraperException):
    """ATS client error (rate limit, not found, etc.)."""

    pass


class BrowserException(ScraperException):
    """Browser error (timeout, navigation failed, etc.)."""

    pass


class LLMException(ScraperException):
    """LLM extraction error."""

    pass


class WebhookException(ScraperException):
    """Webhook delivery error."""

    pass
