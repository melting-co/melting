"""
Local Signal Storage - Store and track signals before production upload.

Signals are stored locally with resolution status, enabling:
- Batch resolution after scraping
- Manual linking of unresolved signals
- Upload of pre-linked signals to production

Storage structure:
  signals/storage/
    pending/           # Scraped but not yet resolved
      {date}_{source}.json
    resolved/          # Ready for upload (with company_id)
      {date}_{source}.json
    uploaded/          # Already uploaded to production
      {date}_{source}.json

Usage:
    storage = LocalSignalStorage()

    # Store scraped signals
    storage.store_pending("techcrunch", signals)

    # After resolution
    storage.store_resolved("techcrunch", resolved_signals)

    # Query unlinked
    unlinked = storage.get_unlinked()

    # After upload
    storage.mark_uploaded("techcrunch", signals)
"""

import json
import logging
import os
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Iterator, Literal, Optional

logger = logging.getLogger(__name__)

_DEFAULT_STORAGE_DIR = Path(__file__).parent / "storage"

SignalStatus = Literal["pending", "resolved", "uploaded"]


@dataclass
class StoredSignal:
    """A signal with storage metadata."""

    signal: dict
    status: SignalStatus
    source: str
    stored_at: str
    company_id: Optional[str] = None

    @property
    def is_linked(self) -> bool:
        return self.company_id is not None

    def to_dict(self) -> dict:
        return {
            "signal": self.signal,
            "status": self.status,
            "source": self.source,
            "stored_at": self.stored_at,
            "company_id": self.company_id,
        }


@dataclass
class StorageBatch:
    """A batch of signals from a single source/date."""

    source: str
    date: str
    status: SignalStatus
    signals: list[StoredSignal] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.signals)

    @property
    def linked(self) -> int:
        return sum(1 for s in self.signals if s.is_linked)

    @property
    def unlinked(self) -> int:
        return self.total - self.linked


class LocalSignalStorage:
    """
    Persistent local storage for signals during the resolution workflow.

    Signals flow through: pending → resolved → uploaded
    """

    def __init__(self, storage_dir: Optional[Path] = None):
        self.storage_dir = storage_dir or _DEFAULT_STORAGE_DIR
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        """Create storage directory structure."""
        for subdir in ["pending", "resolved", "uploaded"]:
            (self.storage_dir / subdir).mkdir(parents=True, exist_ok=True)

    def _batch_path(self, status: SignalStatus, source: str, batch_date: Optional[str] = None) -> Path:
        """Get path for a batch file."""
        d = batch_date or date.today().isoformat()
        safe_source = source.replace("/", "_").replace("..", "_")
        return self.storage_dir / status / f"{d}_{safe_source}.json"

    def _load_batch(self, path: Path) -> Optional[StorageBatch]:
        """Load a batch from disk."""
        if not path.exists():
            return None

        try:
            with open(path) as f:
                data = json.load(f)

            signals = [
                StoredSignal(
                    signal=s["signal"],
                    status=s["status"],
                    source=s["source"],
                    stored_at=s["stored_at"],
                    company_id=s.get("company_id"),
                )
                for s in data["signals"]
            ]

            return StorageBatch(
                source=data["source"],
                date=data["date"],
                status=data["status"],
                signals=signals,
            )
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to load batch {path}: {e}")
            return None

    def _save_batch(self, batch: StorageBatch) -> None:
        """Save a batch to disk atomically."""
        path = self._batch_path(batch.status, batch.source, batch.date)
        data = {
            "source": batch.source,
            "date": batch.date,
            "status": batch.status,
            "count": batch.total,
            "linked": batch.linked,
            "signals": [s.to_dict() for s in batch.signals],
        }

        # Atomic write
        dir_ = path.parent
        fd, tmp_path = tempfile.mkstemp(dir=dir_, suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, path)
            logger.debug(f"Saved batch: {path.name} ({batch.total} signals)")
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError as cleanup_err:
                logger.warning(f"Could not clean up temp file {tmp_path}: {cleanup_err}")
            raise

    def store_pending(self, source: str, signals: list[dict]) -> int:
        """
        Store newly scraped signals as pending.

        Returns the number of signals stored.
        """
        if not signals:
            return 0

        now = datetime.utcnow().isoformat() + "Z"
        today = date.today().isoformat()

        stored = [
            StoredSignal(
                signal=s,
                status="pending",
                source=source,
                stored_at=now,
                company_id=s.get("company_id"),
            )
            for s in signals
        ]

        batch = StorageBatch(
            source=source,
            date=today,
            status="pending",
            signals=stored,
        )

        self._save_batch(batch)
        logger.info(f"Stored {len(stored)} pending signals for {source}")
        return len(stored)

    def store_resolved(self, source: str, signals: list[dict], batch_date: Optional[str] = None) -> int:
        """
        Store resolved signals (with company_id attached where possible).

        Returns the number of signals stored.
        """
        if not signals:
            return 0

        now = datetime.utcnow().isoformat() + "Z"
        d = batch_date or date.today().isoformat()

        stored = [
            StoredSignal(
                signal=s,
                status="resolved",
                source=source,
                stored_at=now,
                company_id=s.get("company_id"),
            )
            for s in signals
        ]

        batch = StorageBatch(
            source=source,
            date=d,
            status="resolved",
            signals=stored,
        )

        self._save_batch(batch)
        linked = sum(1 for s in stored if s.is_linked)
        logger.info(f"Stored {len(stored)} resolved signals for {source} ({linked} linked)")
        return len(stored)

    def mark_uploaded(self, source: str, signals: list[dict], batch_date: Optional[str] = None) -> int:
        """
        Move signals to uploaded status after successful upload.

        Returns the number of signals marked.
        """
        if not signals:
            return 0

        now = datetime.utcnow().isoformat() + "Z"
        d = batch_date or date.today().isoformat()

        stored = [
            StoredSignal(
                signal=s,
                status="uploaded",
                source=source,
                stored_at=now,
                company_id=s.get("company_id"),
            )
            for s in signals
        ]

        batch = StorageBatch(
            source=source,
            date=d,
            status="uploaded",
            signals=stored,
        )

        self._save_batch(batch)

        # Remove from resolved if exists
        resolved_path = self._batch_path("resolved", source, d)
        if resolved_path.exists():
            resolved_path.unlink()
            logger.debug(f"Removed resolved batch: {resolved_path.name}")

        logger.info(f"Marked {len(stored)} signals as uploaded for {source}")
        return len(stored)

    def get_pending(self, source: Optional[str] = None) -> list[StorageBatch]:
        """Get all pending batches, optionally filtered by source."""
        return self._list_batches("pending", source)

    def get_resolved(self, source: Optional[str] = None) -> list[StorageBatch]:
        """Get all resolved batches, optionally filtered by source."""
        return self._list_batches("resolved", source)

    def get_uploaded(self, source: Optional[str] = None) -> list[StorageBatch]:
        """Get all uploaded batches, optionally filtered by source."""
        return self._list_batches("uploaded", source)

    def _list_batches(self, status: SignalStatus, source: Optional[str] = None) -> list[StorageBatch]:
        """List all batches with given status."""
        dir_ = self.storage_dir / status
        batches = []

        for path in sorted(dir_.glob("*.json")):
            batch = self._load_batch(path)
            if batch is None:
                continue
            if source is not None and batch.source != source:
                continue
            batches.append(batch)

        return batches

    def get_unlinked(self, status: SignalStatus = "resolved") -> list[tuple[str, StoredSignal]]:
        """
        Get all unlinked signals across batches.

        Returns list of (batch_key, signal) tuples where batch_key is "{date}_{source}".
        """
        unlinked = []
        for batch in self._list_batches(status):
            batch_key = f"{batch.date}_{batch.source}"
            for signal in batch.signals:
                if not signal.is_linked:
                    unlinked.append((batch_key, signal))
        return unlinked

    def link_signal(
        self,
        source: str,
        source_url: str,
        company_id: str,
        batch_date: Optional[str] = None,
    ) -> bool:
        """
        Manually link a signal to a company.

        Returns True if signal was found and linked.
        """
        d = batch_date or date.today().isoformat()
        path = self._batch_path("resolved", source, d)
        batch = self._load_batch(path)

        if batch is None:
            logger.warning(f"No batch found for {source} on {d}")
            return False

        found = False
        for signal in batch.signals:
            if signal.signal.get("source_url") == source_url:
                signal.company_id = company_id
                signal.signal["company_id"] = company_id
                found = True
                break

        if found:
            self._save_batch(batch)
            logger.info(f"Linked signal {source_url} to company {company_id}")

        return found

    def get_stats(self) -> dict:
        """Get storage statistics."""
        stats = {
            "pending": {"batches": 0, "total": 0, "linked": 0},
            "resolved": {"batches": 0, "total": 0, "linked": 0},
            "uploaded": {"batches": 0, "total": 0, "linked": 0},
        }

        for status in ["pending", "resolved", "uploaded"]:
            for batch in self._list_batches(status):  # type: ignore[arg-type]
                stats[status]["batches"] += 1
                stats[status]["total"] += batch.total
                stats[status]["linked"] += batch.linked

        return stats

    def clear(self, status: Optional[SignalStatus] = None) -> int:
        """
        Clear storage. If status is None, clears all.

        Returns the number of files deleted.
        """
        deleted = 0
        statuses = [status] if status else ["pending", "resolved", "uploaded"]

        for s in statuses:
            dir_ = self.storage_dir / s  # type: ignore[operator]
            for path in dir_.glob("*.json"):
                path.unlink()
                deleted += 1

        logger.info(f"Cleared {deleted} batch files")
        return deleted
