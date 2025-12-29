"""
ATS Connectors Package

HTTP clients for fetching job listings from ATS job boards:
- Ashby (jobs.ashbyhq.com)
- Dover (app.dover.com)
- Greenhouse (job-boards.greenhouse.io)
- Lever (jobs.lever.co)
- YC (ycombinator.com)

Each client includes rate limiting to avoid hitting API limits.
"""

from connectors.ashby_client import ashby_client
from connectors.dover_client import dover_client
from connectors.greenhouse_client import greenhouse_client
from connectors.lever_client import lever_client
from connectors.yc_client import yc_client

# All client instances for cleanup
_ALL_CLIENTS = [
    ashby_client,
    dover_client,
    greenhouse_client,
    lever_client,
    yc_client,
]


async def close_all_clients() -> None:
    """Close all HTTP client connections. Call on shutdown."""
    for client in _ALL_CLIENTS:
        await client.close()


__all__ = [
    "ashby_client",
    "dover_client",
    "greenhouse_client",
    "lever_client",
    "yc_client",
    "close_all_clients",
]
