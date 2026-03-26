"""
Signal sources framework for local scraping.

Each source module defines a SOURCE_CONFIG and an async parse(page) function.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SourceConfig:
    """Configuration for a signal source."""

    name: str
    url: str
    category: str  # "company_hiring" or "company_funding"
    signal_type: str  # "hiring", "funding", or "news"
    requires_browser: bool = True


@dataclass
class RawSignal:
    """A single extracted signal, grouped by (company, date)."""

    company_name: str
    title: str
    signal_date: str  # YYYY-MM-DD
    data: dict = field(default_factory=dict)
    company_domain: Optional[str] = None


def make_dedup_key(source_name: str, company_name: str, signal_date: str) -> str:
    """
    Construct a synthetic source_url for deduplication.

    Uses source_url column as a dedup key (not a real URL).
    Tech debt: should be refactored to a proper dedup_key column later.
    """
    slug = company_name.lower().strip().replace(" ", "-")
    return f"{source_name}://{slug}/{signal_date}"


# Registry of available sources — import lazily to avoid circular deps
# Values are either:
#   - str: module path (module must export SOURCE_CONFIG and parse)
#   - tuple[str, str]: (module_path, variant_key) for factory-based sources
SOURCE_REGISTRY: dict[str, str | tuple[str, str]] = {
    "startups_gallery_jobs": "signal_sources.startups_gallery_jobs",
    "startups_gallery_news": "signal_sources.startups_gallery_news",
    "techcrunch": "signal_sources.techcrunch",
    "builtin_nyc": ("signal_sources.builtin", "nyc"),
    "builtin_sf": ("signal_sources.builtin", "sf"),
    "builtin_boston": ("signal_sources.builtin", "boston"),
    "builtin_chicago": ("signal_sources.builtin", "chicago"),
    "builtin_la": ("signal_sources.builtin", "la"),
    "builtin_austin": ("signal_sources.builtin", "austin"),
    "builtin_seattle": ("signal_sources.builtin", "seattle"),
    "builtin_colorado": ("signal_sources.builtin", "colorado"),
    "welcometothejungle": "signal_sources.welcometothejungle",
    "venturefizz": "signal_sources.venturefizz",
}


def get_source(name: str):
    """Load a source module by name from the registry."""
    if name not in SOURCE_REGISTRY:
        available = ", ".join(sorted(SOURCE_REGISTRY.keys()))
        raise ValueError(f"Unknown source: '{name}'. Available: {available}")

    import importlib

    entry = SOURCE_REGISTRY[name]

    if isinstance(entry, tuple):
        module_path, variant_key = entry
        module = importlib.import_module(module_path)
        if not hasattr(module, "get_variant"):
            raise ValueError(f"Factory module '{module_path}' missing get_variant()")
        return module.get_variant(variant_key)

    module = importlib.import_module(entry)

    if not hasattr(module, "SOURCE_CONFIG"):
        raise ValueError(f"Source module '{name}' missing SOURCE_CONFIG")
    if not hasattr(module, "parse"):
        raise ValueError(f"Source module '{name}' missing parse() function")

    return module
