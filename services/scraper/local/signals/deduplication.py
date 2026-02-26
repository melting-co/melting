"""
Signal Deduplication - Remove duplicate signals before upload.

Two levels of deduplication:

1. **Cross-source dedup (within batch)**: When the same event is reported by
   multiple sources in the same scrape run, keeps the best signal.
   - TechCrunch reports "Stripe raises $100M"
   - StartupsGallery also reports the same funding
   - Keep TechCrunch (higher priority), remove StartupsGallery

2. **Historical dedup (against uploaded)**: Filters out signals that match
   already-uploaded signals by (domain, signal_type, date).
   - Day 1: TechCrunch "Stripe raises $100M" → uploaded
   - Day 2: VentureFizz reports same story → filtered out

Deduplication groups signals by:
- company_domain (normalized)
- signal_type (funding, hiring)
- signal_date (same day)

When duplicates exist, keeps the signal with the most data (by field count).
Ties broken by source priority order.

Usage:
    from local.signals.deduplication import (
        deduplicate_signals,
        build_uploaded_keys,
        filter_already_uploaded,
    )

    # Load uploaded history
    uploaded_batches = storage.get_uploaded()
    uploaded_keys = build_uploaded_keys(uploaded_batches)

    # Filter against history
    signals, num_filtered = filter_already_uploaded(signals, uploaded_keys)

    # Dedupe within batch
    deduped, stats = deduplicate_signals(signals)
"""

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

# Source priority order (higher = preferred when data is equal)
# More authoritative/detailed sources first
SOURCE_PRIORITY = {
    "techcrunch": 100,
    "a16z": 90,
    "yc": 85,
    "startups_gallery": 80,
    "welcometothejungle": 75,
    "venturefizz": 70,
    "builtin_nyc": 60,
    "builtin_sf": 60,
    "builtin_chicago": 60,
    "builtin_boston": 60,
    "builtin_la": 60,
    "builtin_austin": 60,
    "builtin_seattle": 60,
    "builtin_colorado": 60,
    "wellfound": 50,
}


@dataclass
class DeduplicationStats:
    """Statistics from deduplication run."""

    total_input: int
    total_output: int
    duplicates_removed: int
    groups_with_duplicates: int

    def __str__(self) -> str:
        return (
            f"Deduplication: {self.total_input} -> {self.total_output} "
            f"({self.duplicates_removed} duplicates removed from {self.groups_with_duplicates} groups)"
        )


def _normalize_domain(domain: Optional[str]) -> str:
    """Normalize domain for grouping."""
    if not domain:
        return ""
    domain = domain.strip().lower()
    if domain.startswith("www."):
        domain = domain[4:]
    return domain


def _get_signal_field(signal: dict, field: str) -> Optional[str]:
    """Get a field from signal, returning None if missing."""
    if field in signal:
        return signal[field]
    return None


def _get_data_field(data: dict, field: str):
    """Get a field from signal data, returning None if missing."""
    if field in data:
        return data[field]
    return None


def _signal_data_score(signal: dict) -> int:
    """
    Score a signal by how much useful data it contains.

    Higher score = more complete signal.
    """
    score = 0
    data = signal["data"] if "data" in signal else {}

    # Base fields
    if "company_domain" in signal and signal["company_domain"]:
        score += 10
    if "company_id" in signal and signal["company_id"]:
        score += 5
    if "title" in signal and signal["title"]:
        score += 2

    # Funding-specific
    if "amount" in data and data["amount"]:
        score += 10
    if "round" in data and data["round"]:
        score += 5
    if "lead_investor" in data and data["lead_investor"]:
        score += 3
    if "valuation" in data and data["valuation"]:
        score += 3

    # Hiring-specific
    if "job_count" in data and data["job_count"]:
        score += 5
    if "job_titles" in data:
        score += len(data["job_titles"]) * 2
    if "salary_ranges" in data and data["salary_ranges"]:
        score += 3

    # General enrichment
    if "employee_count" in data and data["employee_count"]:
        score += 2
    if "industries" in data and data["industries"]:
        score += 1
    if "tech_stack" in data and data["tech_stack"]:
        score += 1

    return score


def _source_priority(source: str) -> int:
    """Get priority for a source (higher = preferred)."""
    if source in SOURCE_PRIORITY:
        return SOURCE_PRIORITY[source]
    return 0


def _pick_best_signal(signals: list[dict]) -> tuple[dict, list[dict]]:
    """
    Pick the best signal from a group of duplicates.

    Returns (best_signal, removed_signals).
    """
    if len(signals) == 1:
        return signals[0], []

    # Score each signal
    scored = []
    for signal in signals:
        data_score = _signal_data_score(signal)
        source = signal["source"] if "source" in signal else ""
        priority = _source_priority(source)
        # Tuple for sorting: (data_score, source_priority, signal)
        scored.append((data_score, priority, signal))

    # Sort by data score (desc), then source priority (desc)
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)

    best = scored[0][2]
    removed = [s[2] for s in scored[1:]]

    return best, removed


def deduplicate_signals(
    signals: list[dict],
    log_removals: bool = True,
) -> tuple[list[dict], DeduplicationStats]:
    """
    Remove duplicate signals, keeping the best version of each.

    Duplicates are defined as signals with the same:
    - company_domain (normalized)
    - signal_type
    - signal_date

    Args:
        signals: List of signal dictionaries
        log_removals: Whether to log each removed duplicate

    Returns:
        Tuple of (deduplicated_signals, stats)
    """
    if not signals:
        return [], DeduplicationStats(0, 0, 0, 0)

    # Group signals by (domain, signal_type, date)
    groups: dict[tuple[str, str, str], list[dict]] = {}

    for signal in signals:
        domain = _normalize_domain(_get_signal_field(signal, "company_domain"))
        signal_type = signal["signal_type"] if "signal_type" in signal else "unknown"
        signal_date = signal["signal_date"] if "signal_date" in signal else ""

        # Skip signals without domain - can't reliably dedup, use source_url as fallback key
        if not domain:
            source_url = signal["source_url"] if "source_url" in signal else ""
            key = (source_url, signal_type, signal_date)
        else:
            key = (domain, signal_type, signal_date)

        if key not in groups:
            groups[key] = []
        groups[key].append(signal)

    # Process each group
    deduped: list[dict] = []
    total_removed = 0
    groups_with_dupes = 0

    for key, group_signals in groups.items():
        best, removed = _pick_best_signal(group_signals)
        deduped.append(best)

        if removed:
            groups_with_dupes += 1
            total_removed += len(removed)

            if log_removals:
                domain_or_url, signal_type, date = key
                display_key = domain_or_url if domain_or_url else "no-domain"
                best_source = best["source"] if "source" in best else "unknown"
                removed_sources = [s["source"] if "source" in s else "unknown" for s in removed]
                logger.info(
                    f"Dedup: {display_key} {signal_type} {date} - "
                    f"kept {best_source}, removed {removed_sources}"
                )

    stats = DeduplicationStats(
        total_input=len(signals),
        total_output=len(deduped),
        duplicates_removed=total_removed,
        groups_with_duplicates=groups_with_dupes,
    )

    if total_removed > 0:
        logger.info(str(stats))

    return deduped, stats


def deduplicate_batches(
    batches: list,  # list[StorageBatch] but avoiding circular import
    log_removals: bool = True,
) -> tuple[list[dict], DeduplicationStats]:
    """
    Deduplicate signals across multiple storage batches.

    Collects all signals from batches, deduplicates, and returns flat list.
    """
    all_signals: list[dict] = []

    for batch in batches:
        for stored_signal in batch.signals:
            all_signals.append(stored_signal.signal)

    return deduplicate_signals(all_signals, log_removals=log_removals)


def _signal_key(signal: dict) -> tuple[str, str, str]:
    """Generate dedup key for a signal: (domain, signal_type, date)."""
    domain = _normalize_domain(signal["company_domain"] if "company_domain" in signal else "")
    signal_type = signal["signal_type"] if "signal_type" in signal else "unknown"
    signal_date = signal["signal_date"] if "signal_date" in signal else ""

    # For signals without domain, use source_url as fallback
    if not domain:
        source_url = signal["source_url"] if "source_url" in signal else ""
        return (source_url, signal_type, signal_date)

    return (domain, signal_type, signal_date)


def build_uploaded_keys(
    uploaded_batches: list,  # list[StorageBatch]
) -> set[tuple[str, str, str]]:
    """
    Build a set of dedup keys from previously uploaded signals.

    Returns set of (domain, signal_type, date) tuples.
    """
    keys: set[tuple[str, str, str]] = set()

    for batch in uploaded_batches:
        for stored_signal in batch.signals:
            key = _signal_key(stored_signal.signal)
            keys.add(key)

    return keys


def filter_already_uploaded(
    signals: list[dict],
    uploaded_keys: set[tuple[str, str, str]],
    log_filtered: bool = True,
) -> tuple[list[dict], int]:
    """
    Filter out signals that were already uploaded.

    Args:
        signals: List of signals to filter
        uploaded_keys: Set of (domain, signal_type, date) keys from uploaded batches
        log_filtered: Whether to log filtered signals

    Returns:
        Tuple of (filtered_signals, num_filtered)
    """
    if not uploaded_keys:
        return signals, 0

    filtered: list[dict] = []
    num_filtered = 0

    for signal in signals:
        key = _signal_key(signal)
        if key in uploaded_keys:
            num_filtered += 1
            if log_filtered:
                domain_or_url, signal_type, date = key
                source = signal["source"] if "source" in signal else "unknown"
                logger.info(
                    f"Already uploaded: {domain_or_url} {signal_type} {date} (from {source})"
                )
        else:
            filtered.append(signal)

    if num_filtered > 0:
        logger.info(f"Filtered {num_filtered} signals already in uploaded batches")

    return filtered, num_filtered
