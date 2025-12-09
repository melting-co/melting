"""
Ashby job board HTTP client.
Handles fetching job listings from Ashby job boards.
"""
import asyncio
import json
import re
from datetime import datetime
from typing import Dict

import httpx

from melting.core.infrastructure.logging import app_logger
from melting.core.exceptions import SystemOperationException, ValidationException


class AshbyClient:
    """HTTP client for scraping Ashby job boards"""

    def __init__(self):
        self.timeout = 30.0
        self.user_agent = "Melting Job Aggregator (contact: support@melting.io)"
        self._last_request_time = None
        self._min_delay_between_requests = 1.0  # 1 second - be respectful

    async def _rate_limit(self):
        """Ensure minimum 1 second delay between requests"""
        if self._last_request_time:
            now = datetime.now()
            elapsed = (now - self._last_request_time).total_seconds()
            if elapsed < self._min_delay_between_requests:
                await asyncio.sleep(self._min_delay_between_requests - elapsed)
        self._last_request_time = datetime.now()

    async def fetch_jobs(self, ashby_url: str, page: int = 1) -> Dict:
        """
        Fetch jobs from an Ashby job board.

        Note: Ashby returns ALL jobs in a single request (no pagination),
        but we maintain the same API signature as GreenhouseClient for consistency.
        The page parameter is ignored.

        Args:
            ashby_url: Full Ashby URL (e.g., 'https://jobs.ashbyhq.com/company-slug')
            page: Page number (ignored for Ashby, always returns page 1)

        Returns:
            Dict with:
                - total_jobs: Total number of jobs
                - total_pages: Number of pages (always 1 for Ashby)
                - current_page: Current page number (always 1 for Ashby)
                - jobs: List of job dictionaries
                - company_slug: Company slug extracted from URL (for building job URLs)

        Raises:
            ValidationException: If Ashby board not found (404)
            SystemOperationException: On HTTP errors or parsing failures
        """
        await self._rate_limit()

        try:
            # Fetch HTML (Ashby doesn't paginate - all jobs in one response)
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    ashby_url,
                    headers={'User-Agent': self.user_agent},
                    follow_redirects=True
                )
                response.raise_for_status()
                html = response.text

            # Extract JSON from window.__appData
            match = re.search(
                r'window\.__appData = ({.*?});',
                html,
                re.DOTALL
            )

            if not match:
                raise SystemOperationException(
                    f"Could not extract job data from Ashby page at {ashby_url}. "
                    f"The page structure may have changed.",
                    None
                )

            # Parse JSON
            data = json.loads(match.group(1))

            # Navigate to job postings
            organization = data['organization']
            job_board = data['jobBoard']
            job_postings = job_board['jobPostings']

            # Filter to only listed jobs
            listed_jobs = [job for job in job_postings if job.get('isListed', True)]

            # Extract company slug from organization data
            company_slug = organization.get('hostedJobsPageSlug', '')

            app_logger.info(
                f"Fetched {len(listed_jobs)} jobs from Ashby: {ashby_url}"
            )

            return {
                'total_jobs': len(listed_jobs),
                'total_pages': 1,  # Ashby doesn't paginate
                'current_page': 1,
                'jobs': listed_jobs,
                'company_slug': company_slug  # Needed for building job URLs
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValidationException(
                    f"Ashby job board not found at {ashby_url}. "
                    f"Please verify the URL is correct and the job board still exists."
                )
            elif e.response.status_code == 429:
                # Rate limited - provide clear message with retry-after if available
                retry_after = e.response.headers.get('Retry-After', 'unknown')
                raise SystemOperationException(
                    f"Rate limited by Ashby job board at {ashby_url}. "
                    f"Retry after {retry_after} seconds. "
                    f"Consider reducing scraping frequency or adding delays between requests.",
                    e
                )
            raise SystemOperationException(
                f"HTTP {e.response.status_code} error while fetching Ashby jobs from {ashby_url}",
                e
            )
        except json.JSONDecodeError as e:
            raise SystemOperationException(
                f"Failed to parse Ashby job data from {ashby_url}. The page structure may have changed.",
                e
            )
        except KeyError as e:
            raise SystemOperationException(
                f"Unexpected JSON structure in Ashby response from {ashby_url}. "
                f"Missing expected key: {e}. The API structure may have changed.",
                e
            )
        except ValidationException:
            raise  # Re-raise validation exceptions (like 404)
        except SystemOperationException:
            raise  # Re-raise our own exceptions
        except Exception as e:
            raise SystemOperationException(
                f"Unexpected error fetching Ashby jobs from {ashby_url}",
                e
            )


# Singleton instance
ashby_client = AshbyClient()
