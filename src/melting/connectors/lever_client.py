"""
Lever job board HTTP client.
Handles fetching job listings from Lever job boards (jobs.lever.co).
"""
import asyncio
import re
from datetime import datetime
from typing import Dict

import httpx

from melting.core.exceptions import SystemOperationException, ValidationException
from melting.core.infrastructure.logging import app_logger


class LeverClient:
    """HTTP client for scraping Lever job boards"""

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

    async def fetch_jobs(self, lever_url: str, page: int = 1) -> Dict:
        """
        Fetch jobs from a Lever job board.

        Note: Lever returns ALL jobs in a single request (no pagination),
        but we maintain the same API signature as GreenhouseClient for consistency.
        The page parameter is ignored.

        Args:
            lever_url: Full Lever URL (e.g., 'https://jobs.lever.co/prismic')
            page: Page number (ignored for Lever, always returns page 1)

        Returns:
            Dict with:
                - total_jobs: Total number of jobs
                - total_pages: Number of pages (always 1 for Lever)
                - current_page: Current page number (always 1 for Lever)
                - jobs: List of job dictionaries

        Raises:
            ValidationException: If Lever board not found (404)
            SystemOperationException: On HTTP errors or parsing failures
        """
        await self._rate_limit()

        try:
            # Fetch HTML (Lever doesn't paginate - all jobs in one response)
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    lever_url,
                    headers={'User-Agent': self.user_agent},
                    follow_redirects=True
                )
                response.raise_for_status()
                html = response.text

            # Extract jobs from HTML
            # Lever doesn't embed JSON - parse HTML directly
            jobs = []

            # Find all job postings
            posting_pattern = (
                r'<div class="posting" data-qa-posting-id="([^"]+)">'
                r'(.*?)</div>\s*</div>\s*(?:</div>\s*)?<div class="(?:postings-group|posting)'
            )

            for match in re.finditer(posting_pattern, html, re.DOTALL):
                posting_id = match.group(1)
                posting_html = match.group(2)

                # Extract title (required)
                title_match = re.search(
                    r'<h5[^>]*data-qa="posting-name"[^>]*>([^<]+)</h5>',
                    posting_html
                )
                if not title_match:
                    continue  # Skip jobs without titles

                title = title_match.group(1).strip()

                # Extract URL
                url_match = re.search(
                    r'<a[^>]*href="(https://jobs\.lever\.co/[^"]+)"',
                    posting_html
                )
                absolute_url = url_match.group(1) if url_match else None

                # Extract workplace type (Remote, Hybrid, On-site)
                workplace_match = re.search(
                    r'<span[^>]*class="[^"]*workplaceTypes[^"]*"[^>]*>([^<—]+)',
                    posting_html
                )
                workplace_type = workplace_match.group(1).strip() if workplace_match else None

                # Extract employment type (Full-time, Part-time, etc.)
                commitment_match = re.search(
                    r'<span[^>]*class="[^"]*sort-by-commitment[^"]*"[^>]*>([^<]+)</span>',
                    posting_html
                )
                employment_type = None
                if commitment_match:
                    raw_type = commitment_match.group(1).strip().lower()
                    # Normalize employment type
                    if 'full' in raw_type:
                        employment_type = 'Full-time'
                    elif 'part' in raw_type:
                        employment_type = 'Part-time'
                    elif 'contract' in raw_type:
                        employment_type = 'Contract'
                    elif 'intern' in raw_type:
                        employment_type = 'Internship'
                    else:
                        employment_type = commitment_match.group(1).strip().title()

                # Extract location
                location_match = re.search(
                    r'<span[^>]*class="[^"]*sort-by-location[^"]*"[^>]*>([^<]+)</span>',
                    posting_html
                )
                location = location_match.group(1).strip() if location_match else None

                # Extract team/department (optional)
                team_match = re.search(
                    r'<span[^>]*class="[^"]*sort-by-team[^"]*"[^>]*>([^<]+)</span>',
                    posting_html
                )
                department = team_match.group(1).strip() if team_match else None

                jobs.append({
                    'id': posting_id,
                    'title': title,
                    'location': location,
                    'department': department,
                    'absolute_url': absolute_url,
                    'employment_type': employment_type,
                    'workplace_type': workplace_type,
                    'content': None,  # Not available on listing page
                    'published_at': None,  # Not available on listing page
                })

            app_logger.info(f"Fetched {len(jobs)} jobs from Lever: {lever_url}")

            return {
                'total_jobs': len(jobs),
                'total_pages': 1,  # Lever doesn't paginate
                'current_page': 1,
                'jobs': jobs
            }

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValidationException(
                    f"Lever job board not found at {lever_url}. "
                    f"Please verify the URL is correct and the job board still exists."
                )
            elif e.response.status_code == 429:
                # Rate limited - provide clear message with retry-after if available
                retry_after = e.response.headers.get('Retry-After', 'unknown')
                raise SystemOperationException(
                    f"Rate limited by Lever job board at {lever_url}. "
                    f"Retry after {retry_after} seconds. "
                    f"Consider reducing scraping frequency or adding delays between requests.",
                    e
                )
            raise SystemOperationException(
                f"HTTP {e.response.status_code} error while fetching Lever jobs from {lever_url}",
                e
            )
        except ValidationException:
            raise  # Re-raise validation exceptions (like 404)
        except SystemOperationException:
            raise  # Re-raise system exceptions
        except Exception as e:
            raise SystemOperationException(
                f"Failed to fetch jobs from Lever at {lever_url}. "
                f"The page structure may have changed or there was a parsing error.",
                e
            )


# Singleton instance
lever_client = LeverClient()
