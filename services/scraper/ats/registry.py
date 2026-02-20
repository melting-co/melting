"""
ATS Registry.

Central routing for URL detection, on-page detection, type lookup, and cleanup.
Iterates all ATS modules to find the right handler for a given URL.
"""

from typing import Optional

from core.infrastructure.logging import logger

from . import ashby, dover, greenhouse, lever, yc
from .base import AtsMatch

_ATS_MODULES = [ashby, greenhouse, lever, yc, dover]

_ATS_BY_TYPE = {
    "ashby": ashby,
    "greenhouse": greenhouse,
    "lever": lever,
    "yc": yc,
    "dover": dover,
}


def detect(url: str) -> Optional[AtsMatch]:
    """Detect ATS type from URL pattern. Returns AtsMatch or None."""
    for module in _ATS_MODULES:
        match = module.detect(url)
        if match:
            return match
    return None


async def detect_on_page(page) -> Optional[AtsMatch]:
    """
    Detect ATS from iframes and links on a loaded Playwright page.

    Checks iframe src attributes first (embedded ATS boards),
    then checks link hrefs (links to ATS job boards).
    """
    try:
        iframes = await page.eval_on_selector_all("iframe", "els => els.map(e => e.src)")
        for src in iframes:
            match = detect(src)
            if match:
                logger.info(f"Detected ATS from iframe: {match.ats_type} ({match.url})")
                return match
    except Exception as e:
        logger.debug(f"Failed to check iframes: {e}")

    try:
        links = await page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
        for href in links:
            match = detect(href)
            if match:
                logger.info(f"Detected ATS from link: {match.ats_type} ({match.url})")
                return match
    except Exception as e:
        logger.debug(f"Failed to check links: {e}")

    return None


def get_by_type(ats_type: str):
    """Get ATS module by type name. Returns the module or None."""
    return _ATS_BY_TYPE.get(ats_type)


async def close_all() -> None:
    """Close all ATS HTTP client connections."""
    for module in _ATS_MODULES:
        await module.client.close()
