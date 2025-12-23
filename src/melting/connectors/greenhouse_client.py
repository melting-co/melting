"""
Greenhouse job board HTTP client.
Handles fetching job listings from Greenhouse job boards.
"""
import json
import re
from typing import Dict, Optional

import httpx

from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.client_rate_limiter import InMemoryRateLimiter
from melting.core.infrastructure.logging import app_logger


class GreenhouseClient:
    """HTTP client for scraping Greenhouse job boards"""

    def __init__(self):
        self.timeout = 30.0
        self.user_agent = "Melting Job Aggregator (contact: support@melting.live)"

        # Thread-safe rate limiting (1 second min delay between requests)
        self._rate_limiter = InMemoryRateLimiter(min_delay_seconds=1.0)

        # Persistent client for connection reuse
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the persistent HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    async def fetch_jobs(self, greenhouse_url: str, page: int = 1) -> Dict:
        """
        Fetch jobs from a Greenhouse job board page.

        Args:
            greenhouse_url: Full Greenhouse URL (e.g., 'https://job-boards.greenhouse.io/company')
            page: Page number (default 1)

        Returns:
            Dict with:
                - total_jobs: Total number of jobs
                - total_pages: Number of pages
                - current_page: Current page number
                - jobs: List of job dictionaries

        Raises:
            SystemOperationException: On HTTP errors (except 404) or parsing failures

        Note:
            Returns empty result on 404 (company doesn't use Greenhouse)
        """
        await self._rate_limiter.acquire()

        try:
            # Add page parameter if not first page
            url = greenhouse_url
            if page > 1:
                separator = '&' if '?' in greenhouse_url else '?'
                url = f"{greenhouse_url}{separator}page={page}"

            # Fetch HTML
            client = await self._get_client()
            response = await client.get(
                url,
                headers={'User-Agent': self.user_agent},
                follow_redirects=True
            )
            response.raise_for_status()
            html = response.text

            # Extract JSON from window.__remixContext
            match = re.search(
                r'window\.__remixContext = ({.*?});</script>',
                html,
                re.DOTALL
            )

            if not match:
                raise SystemOperationException(
                    f"Could not extract job data from Greenhouse page at {url}. "
                    f"The page structure may have changed.",
                    None
                )

            # Parse JSON
            data = json.loads(match.group(1))

            # Navigate to job posts
            job_posts = data['state']['loaderData']['routes/$url_token']['jobPosts']

            app_logger.info(f"Fetched page {page} from {greenhouse_url}: {len(job_posts['data'])} jobs")

            return {
                'total_jobs': job_posts['total'],
                'total_pages': job_posts['total_pages'],
                'current_page': job_posts['page'],
                'jobs': job_posts['data']
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                app_logger.info(f"No Greenhouse job board found at {greenhouse_url}")
                return {
                    'total_jobs': 0,
                    'total_pages': 0,
                    'current_page': page,
                    'jobs': []
                }
            elif e.response.status_code == 429:
                # Rate limited - provide clear message with retry-after if available
                retry_after = e.response.headers.get('Retry-After', 'unknown')
                raise SystemOperationException(
                    f"Rate limited by Greenhouse job board at {url}. "
                    f"Retry after {retry_after} seconds. "
                    f"Consider reducing scraping frequency or adding delays between requests.",
                    e
                )
            raise SystemOperationException(
                f"HTTP {e.response.status_code} error while fetching Greenhouse jobs from {url}",
                e
            )
        except json.JSONDecodeError as e:
            raise SystemOperationException(
                f"Failed to parse Greenhouse job data from {url}. The page structure may have changed.",
                e
            )
        except KeyError as e:
            raise SystemOperationException(
                f"Unexpected JSON structure in Greenhouse response from {url}. "
                f"Missing expected key: {e}. The API structure may have changed.",
                e
            )
        except SystemOperationException:
            raise  # Re-raise our own exceptions
        except Exception as e:
            raise SystemOperationException(
                f"Unexpected error fetching Greenhouse jobs from {url} (page {page})",
                e
            )

    async def fetch_all_jobs(self, greenhouse_url: str) -> Dict:
        """
        Fetch all jobs from a Greenhouse job board, handling pagination.

        Args:
            greenhouse_url: Full Greenhouse URL (e.g., 'https://job-boards.greenhouse.io/company')

        Returns:
            Dict with:
                - jobs: List of all job dicts from Greenhouse
                - total_jobs: Total job count

        Raises:
            SystemOperationException: On HTTP errors (except 404) or parsing failures

        Note:
            Returns empty result on 404 (company doesn't use Greenhouse)
        """
        all_jobs = []
        first_page = await self.fetch_jobs(greenhouse_url, page=1)
        all_jobs.extend(first_page['jobs'])

        for page_num in range(2, first_page['total_pages'] + 1):
            page_data = await self.fetch_jobs(greenhouse_url, page=page_num)
            all_jobs.extend(page_data['jobs'])

        app_logger.info(f"Fetched all {len(all_jobs)} jobs from {greenhouse_url}")

        return {"jobs": all_jobs, "total_jobs": len(all_jobs)}


# Singleton instance
greenhouse_client = GreenhouseClient()
