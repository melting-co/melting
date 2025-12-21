"""
Exceptions for the scraper service.

Keep it simple - one exception type for scraper errors.
"""


class ScraperException(Exception):
    """
    Base exception for scraper errors.

    Used when scraping fails (timeout, page not found, etc.)
    """

    def __init__(self, message: str, original_error: Exception = None):
        self.message = message
        self.original_error = original_error
        super().__init__(message)

    def __str__(self):
        if self.original_error:
            return f"{self.message}: {str(self.original_error)}"
        return self.message
