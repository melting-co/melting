"""Webhook delivery with HMAC signing."""

import asyncio
import hashlib
import hmac
import json
from typing import Any, Dict

import httpx

from src.config import config
from src.logging_config import service_logger


def sign_payload(payload: Dict[str, Any]) -> str:
    """Generate HMAC-SHA256 signature for webhook payload."""
    # Must use separators=(",", ":") to match main app signature verification
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(
        config.WEBHOOK_SECRET.encode(),
        payload_bytes,
        hashlib.sha256,
    ).hexdigest()
    return f"sha256={signature}"


async def send_webhook(
    url: str,
    payload: Dict[str, Any],
    max_retries: int | None = None,
) -> bool:
    """
    Send webhook with signature and retry logic.

    Returns True if successful, False if all retries failed.
    """
    if max_retries is None:
        max_retries = config.WEBHOOK_RETRIES

    signature = sign_payload(payload)
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.WEBHOOK_SECRET}",
        "X-Webhook-Signature": signature,
    }

    async with httpx.AsyncClient(timeout=config.WEBHOOK_TIMEOUT) as client:
        for attempt in range(max_retries + 1):
            try:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                service_logger.info(f"Webhook delivered: {url}")
                return True

            except Exception as e:
                if attempt < max_retries:
                    delay = 2 ** attempt  # Exponential backoff: 1, 2, 4 seconds
                    service_logger.warning(
                        f"Webhook attempt {attempt + 1} failed: {e}, retrying in {delay}s"
                    )
                    await asyncio.sleep(delay)
                else:
                    service_logger.error(f"Webhook failed after {max_retries + 1} attempts: {url}")
                    return False

    return False
