"""
Scraper Service Client

HTTP client for the scraper microservice running on GCE.
Handles career page scraping, startups.gallery scraping, and website scraping.
"""

import asyncio
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger


class ScraperClient:
    """HTTP client for the scraper microservice."""

    def __init__(self):
        # Optional - fallback to None if not configured
        self.base_url = os.getenv("SCRAPER_SERVICE_URL")
        self.auth_token = os.getenv("SCRAPER_AUTH_TOKEN")

        # Long timeout for browser-based scraping operations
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
        """
        Make HTTP request to scraper service with retries.

        Args:
            method: HTTP method (GET, POST)
            endpoint: API endpoint (e.g., '/scrape/career')
            json: Request body
            retries: Number of retries on timeout

        Returns:
            Response data dict

        Raises:
            SystemOperationException: If request fails or service not configured
        """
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

    async def scrape_career(
        self,
        domain: str,
        company_name: str,
        career_page_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Scrape a single company's career page.

        Args:
            domain: Company domain (e.g., 'stripe.com')
            company_name: Company name
            career_page_url: Optional known career page URL

        Returns:
            {
                "career_page_url": "https://stripe.com/jobs",
                "jobs": [...],
                "raw_content_length": 45230
            }

        Raises:
            SystemOperationException: If scrape fails
        """
        app_logger.info(f"Requesting career scrape for {company_name} ({domain})")

        result = await self._request(
            "POST",
            "/scrape/career",
            json={
                "domain": domain,
                "company_name": company_name,
                "career_page_url": career_page_url
            }
        )

        # Extract data from response
        if result["status"] != "success":
            raise SystemOperationException(result["message"])

        return result["data"]

    async def scrape_career_batch(
        self,
        companies: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Scrape multiple companies' career pages.

        The scraper service shares one browser across all companies for efficiency.

        Args:
            companies: List of company dicts with id, domain, name, career_page_url

        Returns:
            {
                "results": [
                    {"company_id": "abc", "status": "success", "jobs": [...], ...},
                    {"company_id": "def", "status": "failed", "error": "..."}
                ],
                "summary": {"total": 2, "success": 1, "failed": 1}
            }

        Raises:
            SystemOperationException: If request fails
        """
        app_logger.info(f"Requesting batch career scrape for {len(companies)} companies")

        # Format companies for the scraper service API
        formatted_companies = [
            {
                "id": c["id"],
                "domain": c["domain"],
                "name": c["name"],
                "career_page_url": c.get("career_page_url")
            }
            for c in companies
        ]

        result = await self._request(
            "POST",
            "/scrape/career/batch",
            json={"companies": formatted_companies}
        )

        if result["status"] != "success":
            raise SystemOperationException(result["message"])

        return result["data"]

    async def queue_career_scrape(
        self,
        company_id: str,
        domain: str,
        company_name: str,
        career_page_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Queue a career scrape for async processing.

        Results delivered via webhook to main app.

        Args:
            company_id: Company UUID
            domain: Company domain (e.g., 'stripe.com')
            company_name: Company name
            career_page_url: Optional known career page URL

        Returns:
            {
                "job_id": "uuid",
                "status": "queued",
                "is_duplicate": false
            }

        If is_duplicate=True, job_id refers to an existing pending/processing job.

        Raises:
            SystemOperationException: If queueing fails
        """
        from melting.core.config import Config

        main_app_url = Config.get_main_app_url()
        webhook_url = f"{main_app_url}/api/webhooks/scraper/job-complete"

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
    # Startups Gallery Scraping
    # =========================================================================

    async def scrape_gallery(self, cutoff_time: datetime) -> List[Dict[str, Any]]:
        """
        Scrape startups.gallery for new companies since cutoff_time.

        Args:
            cutoff_time: Only return items newer than this timestamp

        Returns:
            List of company dicts from startups.gallery

        Raises:
            SystemOperationException: If scrape fails
        """
        app_logger.info(f"Requesting gallery scrape with cutoff: {cutoff_time}")

        result = await self._request(
            "POST",
            "/scrape/gallery",
            json={"cutoff_time": cutoff_time.isoformat()}
        )

        if result["status"] != "success":
            raise SystemOperationException(result["message"])

        items = result["data"]["items"]
        app_logger.info(f"Gallery scrape returned {len(items)} items")

        return items

    # =========================================================================
    # Website Scraping
    # =========================================================================

    async def scrape_website(
        self,
        url: str,
        extract_links: bool = True,
        extract_text: bool = True
    ) -> Dict[str, Any]:
        """
        Scrape a website for SEO analysis.

        Args:
            url: URL to scrape
            extract_links: Include links in response
            extract_text: Include text content in response

        Returns:
            {
                "url": "https://example.com",
                "title": "Example Domain",
                "text": "...",
                "links": [...],
                "html_length": 12345
            }

        Raises:
            SystemOperationException: If scrape fails
        """
        app_logger.info(f"Requesting website scrape: {url}")

        result = await self._request(
            "POST",
            "/scrape/website",
            json={
                "url": url,
                "extract_links": extract_links,
                "extract_text": extract_text
            }
        )

        if result["status"] != "success":
            raise SystemOperationException(result["message"])

        return result["data"]

    # =========================================================================
    # Health Check
    # =========================================================================

    async def health_check(self) -> Dict[str, Any]:
        """
        Check scraper service health.

        Returns:
            {"status": "ok", "version": "1.0.0"}

        Raises:
            SystemOperationException: If health check fails
        """
        if not self.base_url:
            return {"status": "not_configured", "message": "SCRAPER_SERVICE_URL not set"}

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
                response = await client.get(f"{self.base_url}/health")

                if response.status_code == 200:
                    return response.json()

                return {
                    "status": "unhealthy",
                    "error": f"Status code {response.status_code}"
                }

        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}


# Singleton instance
scraper_client = ScraperClient()
