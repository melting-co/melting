"""
Signal Uploader - Upload signals to production webhook.

This module handles uploading scraped signals to the production webhook
with retry logic and error handling.

Usage:
    from local.signals.upload import SignalUploader

    uploader = SignalUploader()

    # Upload signals
    result = await uploader.upload(source="techcrunch", signals=signals)
    print(f"Inserted: {result.inserted}, Duplicates: {result.duplicates_skipped}")

    # Trigger processing
    process_result = await uploader.trigger_processing()
    print(f"Processed: {process_result.processed}, Linked: {process_result.linked}")

Environment variables:
    PRODUCTION_URL - Base URL for production (e.g., https://melting.live)
    SCRAPER_WEBHOOK_SECRET - Secret for webhook authentication
"""

import asyncio
import logging
import os
from dataclasses import dataclass, field
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


class UploadError(Exception):
    """Raised when signal upload fails after all retries."""

    pass


@dataclass
class UploadResult:
    """Result of uploading signals to webhook."""

    status: str  # "success" or "error"
    inserted: int = 0
    duplicates_skipped: int = 0
    error: Optional[str] = None


@dataclass
class ProcessResult:
    """Result of triggering signal processing."""

    status: str  # "success" or "error"
    processed: int = 0
    linked: int = 0
    unlinked: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)
    error: Optional[str] = None


class SignalUploader:
    """
    Upload signals to production webhook with retry logic.

    Handles:
    - POST /api/internal/signals - Upload new signals
    - POST /api/admin/signals/process - Trigger processing
    """

    # Retry configuration
    MAX_RETRIES = 3
    RETRY_BACKOFF_BASE = 1.0  # seconds

    def __init__(
        self,
        production_url: Optional[str] = None,
        webhook_secret: Optional[str] = None,
        timeout: float = 60.0,
    ):
        """
        Initialize the uploader.

        Args:
            production_url: Base URL for production. Defaults to PRODUCTION_URL env var.
            webhook_secret: Webhook secret. Defaults to SCRAPER_WEBHOOK_SECRET env var.
            timeout: HTTP request timeout in seconds.

        Raises:
            ValueError: If required credentials are not provided.
        """
        self.production_url = production_url or os.getenv("PRODUCTION_URL")
        self.webhook_secret = webhook_secret or os.getenv("SCRAPER_WEBHOOK_SECRET")
        self.timeout = timeout

        if not self.production_url:
            raise ValueError(
                "PRODUCTION_URL not set. Provide via constructor or environment variable."
            )
        if not self.webhook_secret:
            raise ValueError(
                "SCRAPER_WEBHOOK_SECRET not set. Provide via constructor or environment variable."
            )

        # Remove trailing slash from URL
        self.production_url = self.production_url.rstrip("/")

    async def upload(
        self,
        source: str,
        signals: list[dict],
        companies: Optional[list[dict]] = None,
        dry_run: bool = False,
        run_id: Optional[str] = None,
        run_type: str = "manual",
        client_metadata: Optional[dict] = None,
    ) -> UploadResult:
        """
        Upload signals to the webhook endpoint.

        Args:
            source: Signal source identifier (e.g., "techcrunch", "builtin_nyc")
            signals: List of signal dictionaries to upload
            companies: List of company dictionaries to upsert (from resolver)
            dry_run: If True, log what would be uploaded without making the request
            run_id: Optional run ID for tracking
            run_type: Type of run (manual, scheduled)
            client_metadata: Optional metadata from the client

        Returns:
            UploadResult with counts of inserted/skipped signals

        Raises:
            UploadError: If upload fails after all retries
        """
        if not signals:
            logger.info("No signals to upload")
            return UploadResult(status="success", inserted=0, duplicates_skipped=0)

        if dry_run:
            logger.info(f"[DRY RUN] Would upload {len(signals)} signals from {source}")
            if companies:
                logger.info(f"[DRY RUN] Would upsert {len(companies)} companies")
            for i, signal in enumerate(signals[:5]):
                logger.info(f"  [{i+1}] {signal['company_name']}: {signal['title'][:60]}")
            if len(signals) > 5:
                logger.info(f"  ... and {len(signals) - 5} more")
            return UploadResult(status="success", inserted=len(signals), duplicates_skipped=0)

        url = f"{self.production_url}/api/internal/signals"
        payload: dict = {
            "source": source,
            "signals": signals,
        }
        if companies:
            payload["companies"] = companies
        if run_id:
            payload["run_id"] = run_id
            payload["run_type"] = run_type
            if client_metadata:
                payload["client_metadata"] = client_metadata

        logger.info(f"Uploading {len(signals)} signals from {source} to {url}")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(1, self.MAX_RETRIES + 1):
                try:
                    response = await client.post(
                        url,
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {self.webhook_secret}",
                            "Content-Type": "application/json",
                        },
                    )

                    # Check for client errors (4xx) - don't retry these
                    if 400 <= response.status_code < 500:
                        error_msg = f"Client error {response.status_code}: {response.text}"
                        logger.error(error_msg)
                        return UploadResult(status="error", error=error_msg)

                    # Check for server errors (5xx) - retry these
                    if response.status_code >= 500:
                        error_msg = f"Server error {response.status_code}: {response.text}"
                        if attempt < self.MAX_RETRIES:
                            wait_time = self.RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                            logger.warning(
                                f"Attempt {attempt}/{self.MAX_RETRIES} failed: {error_msg}. "
                                f"Retrying in {wait_time}s..."
                            )
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            logger.error(f"All {self.MAX_RETRIES} attempts failed: {error_msg}")
                            raise UploadError(error_msg)

                    # Success
                    response.raise_for_status()
                    data = response.json()

                    result = UploadResult(
                        status=data["status"],
                        inserted=data["inserted"],
                        duplicates_skipped=data["duplicates_skipped"],
                    )

                    logger.info(
                        f"Upload successful: {result.inserted} inserted, "
                        f"{result.duplicates_skipped} duplicates skipped"
                    )
                    return result

                except httpx.ConnectError as e:
                    error_msg = f"Connection error: {e}"
                    if attempt < self.MAX_RETRIES:
                        wait_time = self.RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                        logger.warning(
                            f"Attempt {attempt}/{self.MAX_RETRIES} failed: {error_msg}. "
                            f"Retrying in {wait_time}s..."
                        )
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"All {self.MAX_RETRIES} attempts failed: {error_msg}")
                        raise UploadError(error_msg) from e

                except httpx.TimeoutException as e:
                    error_msg = f"Request timeout: {e}"
                    if attempt < self.MAX_RETRIES:
                        wait_time = self.RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                        logger.warning(
                            f"Attempt {attempt}/{self.MAX_RETRIES} failed: {error_msg}. "
                            f"Retrying in {wait_time}s..."
                        )
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"All {self.MAX_RETRIES} attempts failed: {error_msg}")
                        raise UploadError(error_msg) from e

            # Should not reach here, but just in case
            raise UploadError("Upload failed for unknown reason")

    async def trigger_processing(
        self,
        dry_run: bool = False,
        run_id: Optional[str] = None,
    ) -> ProcessResult:
        """
        Trigger processing of uploaded signals.

        This calls the admin endpoint to match signals to companies.

        Args:
            dry_run: If True, log what would happen without making the request
            run_id: Optional run ID for tracking

        Returns:
            ProcessResult with processing statistics

        Raises:
            UploadError: If processing trigger fails after all retries
        """
        if dry_run:
            logger.info("[DRY RUN] Would trigger signal processing")
            return ProcessResult(status="success")

        url = f"{self.production_url}/api/internal/signals/process"

        logger.info(f"Triggering signal processing at {url} (run_id={run_id})")

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(1, self.MAX_RETRIES + 1):
                try:
                    # Build payload with optional run_id
                    payload = {"run_id": run_id} if run_id else None
                    response = await client.post(
                        url,
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {self.webhook_secret}",
                            "Content-Type": "application/json",
                        },
                    )

                    # Check for client errors (4xx) - don't retry these
                    if 400 <= response.status_code < 500:
                        error_msg = f"Client error {response.status_code}: {response.text}"
                        logger.error(error_msg)
                        return ProcessResult(status="error", error=error_msg)

                    # Check for server errors (5xx) - retry these
                    if response.status_code >= 500:
                        error_msg = f"Server error {response.status_code}: {response.text}"
                        if attempt < self.MAX_RETRIES:
                            wait_time = self.RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                            logger.warning(
                                f"Attempt {attempt}/{self.MAX_RETRIES} failed: {error_msg}. "
                                f"Retrying in {wait_time}s..."
                            )
                            await asyncio.sleep(wait_time)
                            continue
                        else:
                            logger.error(f"All {self.MAX_RETRIES} attempts failed: {error_msg}")
                            raise UploadError(error_msg)

                    # Success
                    response.raise_for_status()
                    data = response.json()

                    result = ProcessResult(
                        status=data["status"],
                        processed=data["processed"],
                        linked=data["linked"],
                        unlinked=data["unlinked"],
                        failed=data["failed"],
                        errors=data["errors"],
                    )

                    logger.info(
                        f"Processing complete: {result.processed} processed, "
                        f"{result.linked} linked, {result.unlinked} unlinked"
                    )

                    if result.failed > 0:
                        logger.warning(f"Processing had {result.failed} failures")
                        for error in result.errors[:5]:
                            logger.warning(f"  - {error}")

                    return result

                except httpx.ConnectError as e:
                    error_msg = f"Connection error: {e}"
                    if attempt < self.MAX_RETRIES:
                        wait_time = self.RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                        logger.warning(
                            f"Attempt {attempt}/{self.MAX_RETRIES} failed: {error_msg}. "
                            f"Retrying in {wait_time}s..."
                        )
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"All {self.MAX_RETRIES} attempts failed: {error_msg}")
                        raise UploadError(error_msg) from e

                except httpx.TimeoutException as e:
                    error_msg = f"Request timeout: {e}"
                    if attempt < self.MAX_RETRIES:
                        wait_time = self.RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
                        logger.warning(
                            f"Attempt {attempt}/{self.MAX_RETRIES} failed: {error_msg}. "
                            f"Retrying in {wait_time}s..."
                        )
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"All {self.MAX_RETRIES} attempts failed: {error_msg}")
                        raise UploadError(error_msg) from e

            # Should not reach here, but just in case
            raise UploadError("Processing trigger failed for unknown reason")


async def main():
    """Test the uploader with a simple example."""
    import argparse

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    parser = argparse.ArgumentParser(description="Signal Uploader Test")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview upload without actually sending",
    )
    parser.add_argument(
        "--process",
        action="store_true",
        help="Trigger processing after upload",
    )

    args = parser.parse_args()

    # Test with a sample signal
    test_signals = [
        {
            "company_name": "Test Company",
            "company_domain": "test.com",
            "category": "company_funding",
            "signal_type": "funding",
            "source": "test",
            "source_url": "https://example.com/article",
            "title": "Test Company raises $10M",
            "signal_date": "2026-01-17",
            "data": {"amount": "10M", "round": "Series A"},
        }
    ]

    try:
        uploader = SignalUploader()

        result = await uploader.upload(
            source="test",
            signals=test_signals,
            dry_run=args.dry_run,
        )
        print(f"Upload result: {result}")

        if args.process:
            process_result = await uploader.trigger_processing(dry_run=args.dry_run)
            print(f"Process result: {process_result}")

    except ValueError as e:
        print(f"Configuration error: {e}")
        print("Set PRODUCTION_URL and SCRAPER_WEBHOOK_SECRET environment variables")
    except UploadError as e:
        print(f"Upload failed: {e}")


if __name__ == "__main__":
    asyncio.run(main())
