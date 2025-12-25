"""
System Health Monitoring

Monitors memory, CPU, and browser slot usage for observability.
Used by /health/detailed endpoint for monitoring dashboards.
"""

import psutil

from scrapers.infrastructure import browser_pool


def get_system_health() -> dict:
    """
    Get system health metrics for monitoring.

    Returns:
        {
            "memory_percent": 45.2,
            "memory_available_gb": 8.5,
            "cpu_percent": 23.1,
            "browser_slots": {"active": 1, "max": 4, "queued": 0, "available": 3}
        }
    """
    memory = psutil.virtual_memory()
    return {
        "memory_percent": round(memory.percent, 1),
        "memory_available_gb": round(memory.available / (1024**3), 2),
        "cpu_percent": round(psutil.cpu_percent(), 1),
        "browser_slots": browser_pool.get_status(),
    }


def is_healthy() -> bool:
    """
    Check if system is healthy enough to accept new jobs.

    Returns False if:
    - Memory usage > 85%
    - Available memory < 1 GB
    """
    health = get_system_health()
    return (
        health["memory_percent"] < 85 and
        health["memory_available_gb"] > 1.0
    )
