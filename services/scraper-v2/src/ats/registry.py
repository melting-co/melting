"""
ATS Registry.

Central routing for URL detection and client lookup.
Two-path routing: URL matches ATS pattern -> use ATS client, else -> browser + LLM.
"""

from typing import Optional

from src.logging_config import service_logger

from . import ashby, dover, greenhouse, lever, workday, wttj, yc
from .base import AtsMatch

_ATS_MODULES = [ashby, greenhouse, lever, yc, dover, wttj, workday]

_ATS_BY_TYPE = {
    "ashby": ashby,
    "greenhouse": greenhouse,
    "lever": lever,
    "yc": yc,
    "dover": dover,
    "wttj": wttj,
    "workday": workday,
}


def detect(url: str) -> Optional[AtsMatch]:
    """Detect ATS type from URL pattern. Returns AtsMatch or None."""
    for module in _ATS_MODULES:
        match = module.detect(url)
        if match:
            service_logger.debug(f"Detected ATS from URL: {match.ats_type} ({match.url})")
            return match
    return None


def get_by_type(ats_type: str):
    """Get ATS module by type name."""
    return _ATS_BY_TYPE.get(ats_type)


async def close_all() -> None:
    """Close all ATS HTTP client connections."""
    for module in _ATS_MODULES:
        await module.client.close()
