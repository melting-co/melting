"""
Singleton LLM client with global rate limiting.

All workers share the same client and semaphore.
"""

import asyncio
from typing import Optional

from openai import AsyncOpenAI

from src.config import config

_client: Optional[AsyncOpenAI] = None
_semaphore: Optional[asyncio.Semaphore] = None


def get_client() -> AsyncOpenAI:
    """Get or create the singleton OpenAI client."""
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)
    return _client


def get_semaphore() -> asyncio.Semaphore:
    """Get or create the global LLM rate limiting semaphore."""
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(config.LLM_MAX_CONCURRENT)
    return _semaphore


async def close() -> None:
    """Close the OpenAI client."""
    global _client
    if _client is not None:
        await _client.close()
        _client = None
