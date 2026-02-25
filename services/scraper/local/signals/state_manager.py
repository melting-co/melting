"""
State Manager - Track seen signal URLs per source.

Manages per-source JSON state files so the daily workflow only processes
new signals (not ones already uploaded in previous runs).

State files live in services/scraper/local/signals/state/ (gitignored).

Usage:
    manager = StateManager()
    new_signals = manager.get_new_signals("techcrunch", all_signals)
    manager.mark_seen("techcrunch", new_signals)
"""

import json
import logging
import os
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Default state directory: colocated with this file
_DEFAULT_STATE_DIR = Path(__file__).parent / "state"


@dataclass
class SourceState:
    """State for a single signal source."""

    source: str
    last_run_at: Optional[str] = None  # ISO-8601 UTC string or None
    seen_urls: dict[str, str] = field(default_factory=dict)  # url -> "YYYY-MM-DD"


class StateManager:
    """
    Manages per-source JSON state files for tracking seen signal URLs.

    State file format (state/{source}.json):
    {
        "source": "techcrunch",
        "last_run_at": "2026-02-24T08:00:00Z",
        "seen_urls": {
            "https://techcrunch.com/article-1": "2026-02-20",
            "https://techcrunch.com/article-2": "2026-02-21"
        }
    }

    Key behaviours:
    - State saved *after* successful upload only (crash-safe)
    - 90-day URL retention prevents unbounded growth
    - Atomic writes via tempfile rename to avoid corruption
    """

    def __init__(self, state_dir: Optional[Path] = None):
        self.state_dir = state_dir or _DEFAULT_STATE_DIR
        self.state_dir.mkdir(parents=True, exist_ok=True)
        logger.debug(f"StateManager using state_dir={self.state_dir}")

    def load_state(self, source: str) -> SourceState:
        """Load state for a source from disk. Returns empty state if missing or corrupt."""
        path = self._state_path(source)
        if not path.exists():
            logger.debug(f"No state file for {source}, starting fresh")
            return SourceState(source=source)

        try:
            with open(path) as f:
                data = json.load(f)
            return SourceState(
                source=data["source"],
                last_run_at=data.get("last_run_at"),
                seen_urls=data["seen_urls"],
            )
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.error(f"State file corrupted for {source}, resetting: {e}")
            return SourceState(source=source)

    def save_state(self, source: str, state: SourceState) -> None:
        """Persist state to disk atomically (write to temp, then rename)."""
        path = self._state_path(source)
        data = {
            "source": state.source,
            "last_run_at": state.last_run_at,
            "seen_urls": state.seen_urls,
        }

        # Atomic write: write to temp file in same dir, then rename
        dir_ = path.parent
        fd, tmp_path = tempfile.mkstemp(dir=dir_, suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, path)
            logger.debug(f"Saved state for {source}: {len(state.seen_urls)} URLs")
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError as cleanup_err:
                logger.warning(f"Could not clean up temp file {tmp_path}: {cleanup_err}")
            raise

    def get_new_signals(self, source: str, signals: list[dict]) -> list[dict]:
        """
        Filter signals to only those whose source_url is not in seen_urls.

        Signals without a source_url are always treated as new.
        """
        state = self.load_state(source)
        seen = state.seen_urls

        new_signals = []
        for signal in signals:
            url = signal.get("source_url")
            if not url or url not in seen:
                new_signals.append(signal)

        skipped = len(signals) - len(new_signals)
        logger.info(
            f"{source}: {len(signals)} total, {len(new_signals)} new, {skipped} already seen"
        )
        return new_signals

    def mark_seen(self, source: str, signals: list[dict], max_age_days: int = 90) -> None:
        """
        Add signal URLs to seen_urls for this source and persist state.

        Also prunes entries older than max_age_days and records last_run_at.
        """
        state = self.load_state(source)
        today = date.today().isoformat()

        for signal in signals:
            url = signal.get("source_url")
            if url:
                state.seen_urls[url] = today

        state = self.prune_old_entries(state, max_age_days=max_age_days)
        state.last_run_at = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")

        self.save_state(source, state)
        logger.debug(f"Marked {len(signals)} signals as seen for {source}")

    def reset_state(self, source: Optional[str] = None) -> None:
        """
        Delete state file(s).

        If source is None, deletes all state files in the state directory.
        """
        if source is not None:
            path = self._state_path(source)
            if path.exists():
                path.unlink()
                logger.info(f"Reset state for {source}")
            else:
                logger.info(f"No state to reset for {source}")
        else:
            deleted = 0
            for path in self.state_dir.glob("*.json"):
                path.unlink()
                deleted += 1
            logger.info(f"Reset state for all sources ({deleted} files deleted)")

    def prune_old_entries(self, state: SourceState, max_age_days: int = 90) -> SourceState:
        """
        Remove seen_url entries older than max_age_days.

        Returns a new SourceState with pruned seen_urls.
        """
        cutoff = (date.today() - timedelta(days=max_age_days)).isoformat()
        original_count = len(state.seen_urls)

        pruned = {url: d for url, d in state.seen_urls.items() if d >= cutoff}
        removed = original_count - len(pruned)

        if removed > 0:
            logger.debug(f"Pruned {removed} old entries from {state.source} state")

        return SourceState(
            source=state.source,
            last_run_at=state.last_run_at,
            seen_urls=pruned,
        )

    def _state_path(self, source: str) -> Path:
        """Return the JSON file path for a given source."""
        # Sanitise source name to avoid path traversal
        safe_source = source.replace("/", "_").replace("..", "_")
        return self.state_dir / f"{safe_source}.json"
