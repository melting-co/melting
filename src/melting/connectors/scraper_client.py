"""
Scraper Service Client

HTTP client for the scraper microservice running on GCE.
Handles career page scraping and job content fetching.
"""

import asyncio
import os
from typing import Any, Dict, Optional

import httpx

from melting.core.exceptions import SystemOperationException
from melting.infra.logging import app_logger


class ScraperClient:
    """HTTP client for the scraper microservice."""

    def __init__(self):
        # Optional - fallback to None if not configured
        self.base_url = os.getenv("SCRAPER_SERVICE_URL")
        self.auth_token = os.getenv("SCRAPER_AUTH_TOKEN")

        self.timeout = httpx.Timeout(
            connect=10.0,
            read=180.0,  # 3 min for batch scrapes
            write=10.0,
            pool=10.0
        )

        # Persistent client for connection reuse
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the persistent HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client

    def _is_configured(self) -> bool:
        """Check if scraper service is configured."""
        return bool(self.base_url and self.auth_token)

    def _get_headers(self) -> Dict[str, str]:
        """Get auth headers for requests."""
        return {
            "Authorization": f"Bearer {self.auth_token}",
            "Content-Type": "application/json"
        }

    async def _request(
        self,
        method: str,
        endpoint: str,
        json: Optional[Dict[str, Any]] = None,
        retries: int = 2
    ) -> Dict[str, Any]:
        """Make HTTP request to scraper service with retries."""
        if not self._is_configured():
            raise SystemOperationException(
                "Scraper service not configured. "
                "Set SCRAPER_SERVICE_URL and SCRAPER_AUTH_TOKEN environment variables."
            )

        url = f"{self.base_url}{endpoint}"

        for attempt in range(retries + 1):
            try:
                client = await self._get_client()
                response = await client.request(
                    method,
                    url,
                    headers=self._get_headers(),
                    json=json
                )

                if response.status_code == 200:
                    return response.json()

                elif response.status_code == 401:
                    raise SystemOperationException(
                        "Scraper service authentication failed"
                    )

                elif response.status_code == 404:
                    # Specific endpoint returned not found (e.g., no careers page)
                    try:
                        data = response.json()
                        raise SystemOperationException(data["message"])
                    except SystemOperationException:
                        raise
                    except Exception:
                        raise SystemOperationException(
                            "Resource not found on scraper service"
                        )

                else:
                    error_body = response.text
                    app_logger.error(
                        f"Scraper service error {response.status_code}: {error_body}"
                    )
                    raise SystemOperationException(
                        f"Scraper service returned error status {response.status_code}"
                    )

            except httpx.TimeoutException:
                if attempt < retries:
                    wait_time = 2 ** attempt
                    app_logger.warning(
                        f"Scraper request timeout (attempt {attempt + 1}/{retries + 1}), "
                        f"retrying in {wait_time}s..."
                    )
                    await asyncio.sleep(wait_time)
                    continue
                raise SystemOperationException("Scraper service request timed out")

            except httpx.HTTPError as e:
                raise SystemOperationException("Scraper service request failed", e)

            except SystemOperationException:
                raise

            except Exception as e:
                raise SystemOperationException("Scraper service request failed", e)

        # Should never reach here, but just in case
        raise SystemOperationException("Scraper service request failed after retries")

    # =========================================================================
    # Career Scraping
    # =========================================================================

    async def queue_career_scrape(
        self,
        company_id: str,
        domain: str,
        company_name: str,
        career_page_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Queue a career scrape for async processing.

        Returns:
            {
                "job_id": "uuid",
                "status": "queued",
                "is_duplicate": false
            }
        """
        from melting.core.config import Config

        main_app_url = Config.get_main_app_url()
        webhook_url = f"{main_app_url}/api/internal/scraper/jobs"

        app_logger.info(f"Queueing career scrape for {company_name} ({company_id})")

        result = await self._request(
            "POST",
            "/queue/career",
            json={
                "company_id": company_id,
                "domain": domain,
                "company_name": company_name,
                "career_page_url": career_page_url,
                "webhook_url": webhook_url,
            }
        )

        return {
            "job_id": result["job_id"],
            "status": result["status"],
            "is_duplicate": result["is_duplicate"],
        }

    # =========================================================================
    # Job Detail Scraping
    # =========================================================================

    async def queue_job_detail_scrape(
        self,
        job_id: str,
        application_url: str,
        scraper_source: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Queue a job detail scrape for async processing.

        Scraper fetches raw job page content and sends via webhook.
        Main app then extracts structured data via LLM.

        Note: user_id is stored in jobs.enrichment_requested_by column,
        not passed to scraper. Webhook handler looks it up when needed.

        Returns:
            {
                "queue_job_id": "uuid",  # Scraper's internal queue ID
                "job_id": "uuid",        # Passthrough of melting job ID
                "status": "queued",
                "is_duplicate": false
            }
        """
        from melting.core.config import Config

        main_app_url = Config.get_main_app_url()
        webhook_url = f"{main_app_url}/api/internal/scraper/job-detail"

        app_logger.info(f"Queueing job detail scrape for job {job_id}")

        result = await self._request(
            "POST",
            "/queue/job-detail",
            json={
                "job_id": job_id,
                "application_url": application_url,
                "scraper_source": scraper_source,
                "webhook_url": webhook_url,
            }
        )

        return {
            "queue_job_id": result["queue_job_id"],
            "job_id": result["job_id"],
            "status": result["status"],
            "is_duplicate": result["is_duplicate"],
        }

    # =========================================================================
    # Site Crawl (News/Blog Discovery)
    # =========================================================================

    async def queue_site_crawl(
        self,
        company_id: str,
        domain: str,
    ) -> Dict[str, Any]:
        """
        Queue a news/blog discovery crawl for a company.

        Discovers the company blog and extracts recent articles.
        Results delivered via webhook.

        Returns:
            {
                "job_id": "uuid",
                "status": "queued",
                "is_duplicate": false
            }
        """
        from melting.core.config import Config

        main_app_url = Config.get_main_app_url()
        webhook_url = f"{main_app_url}/api/internal/scraper/news"

        app_logger.info(f"Queueing news discovery for company {company_id}: {domain}")

        result = await self._request(
            "POST",
            "/queue/site-crawl",
            json={
                "company_id": company_id,
                "domain": domain,
                "webhook_url": webhook_url,
            }
        )

        return {
            "job_id": result["job_id"],
            "status": result["status"],
            "is_duplicate": result["is_duplicate"],
        }

    # =========================================================================
    # Job Content Fetching (Synchronous)
    # =========================================================================

    async def fetch_job_content(
        self,
        url: str,
        scraper_source: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Fetch job posting content with smart ATS routing.

        Automatically detects the job board type from the URL and routes to
        the appropriate fetcher:
        - Ashby, Greenhouse, Lever, Dover, YC -> HTTP API (fast, no browser)
        - Custom career pages -> Playwright browser (handles JS rendering)

        This is a synchronous call - it waits for the content and returns.

        Args:
            url: Job posting URL to fetch
            scraper_source: Optional hint for ATS type ('ashby', 'greenhouse', etc.)

        Returns:
            {
                "content": "Job description text...",
                "content_type": "html" | "text",
                "source": "ashby" | "greenhouse" | "lever" | "dover" | "yc" | "company_site",
                "title": "Software Engineer",  # if available
                "location": "San Francisco, CA"  # if available
            }

        Raises:
            SystemOperationException: If fetch fails
        """
        app_logger.info(f"Fetching job content via scraper service: {url}")

        result = await self._request(
            "POST",
            "/scrape/job",
            json={
                "url": url,
                "scraper_source": scraper_source,
            }
        )

        if result["status"] != "success":
            raise SystemOperationException(
                f"Failed to fetch job content: {result['message']}"
            )

        data = result["data"]
        app_logger.info(
            f"Job content fetched via {data['source']}: "
            f"{data['title']} ({len(data['content'])} chars)"
        )

        return data


scraper_client = ScraperClient()
