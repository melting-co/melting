# Pipeline Design - Signals Orchestration

## Overview

Two files to create:
1. `upload.py` - Webhook uploader with retry logic
2. `pipeline.py` - Main CLI entry point

**Note:** TLDR generation was considered but deemed unnecessary - signal titles and structured data are already sufficient. Claude/MCP tools can synthesize summaries at query time.

---

## File 1: `upload.py`

### Purpose
Upload signals to production webhook with retry logic.

### Interface

```python
@dataclass
class UploadResult:
    status: str  # "success" or "error"
    inserted: int
    duplicates_skipped: int
    error: Optional[str] = None

@dataclass
class ProcessResult:
    status: str
    processed: int
    linked: int
    unlinked: int
    failed: int
    errors: list[str]

class SignalUploader:
    """Upload signals to production webhook."""

    def __init__(
        self,
        production_url: str = None,  # From env: PRODUCTION_URL
        webhook_secret: str = None,  # From env: SCRAPER_WEBHOOK_SECRET
        timeout: float = 60.0,
    ):
        """Initialize uploader with credentials from environment."""

    async def upload(
        self,
        source: str,
        signals: list[dict],
        dry_run: bool = False,
    ) -> UploadResult:
        """
        Upload signals to webhook.

        Args:
            source: Signal source (e.g., "techcrunch", "builtin_nyc")
            signals: List of signal dicts
            dry_run: If True, log what would be uploaded without POSTing

        Returns:
            UploadResult with inserted/duplicates_skipped counts
        """

    async def trigger_processing(self) -> ProcessResult:
        """
        Trigger processing of uploaded signals.
        POST /api/admin/signals/process
        """
```

### Environment Variables

```bash
PRODUCTION_URL=https://melting.live
SCRAPER_WEBHOOK_SECRET=your_secret_here
```

### Retry Logic
- 3 retries with exponential backoff (1s, 2s, 4s)
- Retry on 5xx errors and connection errors
- Fail fast on 4xx errors (invalid request)

---

## File 2: `pipeline.py`

### Purpose
Main CLI that orchestrates scrape → upload → process.

### CLI Interface

```bash
# Full pipeline: scrape all sources → upload → process
python -m local.signals.pipeline --process

# Just scrape and save locally (no upload)
python -m local.signals.pipeline --scrape-only

# Upload previously scraped signals
python -m local.signals.pipeline --upload-only

# Trigger processing of already-uploaded signals
python -m local.signals.pipeline --process-only

# Options
python -m local.signals.pipeline --source techcrunch  # Only one source
python -m local.signals.pipeline --days 3             # Look back 3 days
python -m local.signals.pipeline --dry-run            # Preview without uploading
```

### Flow

```
┌─────────────────────────────────────────────────────────────────┐
│  pipeline.py                                                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  1. SCRAPE (--scrape-only OR default first step)                │
│     ├── Run enabled scrapers (StartupsGallery, TechCrunch, etc.)│
│     ├── Combine results into signals list                       │
│     └── Save to output/{date}_signals.json                      │
│                                                                  │
│  2. UPLOAD (--upload-only OR default second step)               │
│     ├── Load signals from output/{date}_signals.json            │
│     ├── POST to /api/webhooks/signals                           │
│     └── Log results                                             │
│                                                                  │
│  3. PROCESS (--process-only OR triggered by --process flag)     │
│     ├── POST to /api/admin/signals/process                      │
│     └── Log processing results                                  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Output Directory Structure

```
services/scraper/local/signals/output/
├── 2026-01-17_signals.json    # Scraped signals ready for upload
└── 2026-01-17_results.json    # Upload/processing results
```

### Scraper Configuration

```python
SCRAPERS = {
    "startups_gallery": {
        "class": StartupsGallerySignalScraper,
        "enabled": True,
        "default_kwargs": {"signal_type": "all"},
    },
    "techcrunch": {
        "class": TechCrunchSignalScraper,
        "enabled": True,
        "default_kwargs": {},
    },
    "builtin_nyc": {
        "class": BuiltInSignalScraper,
        "enabled": True,
        "default_kwargs": {"region": "nyc"},
    },
    "venturefizz": {
        "class": VentureFizzSignalScraper,
        "enabled": True,
        "default_kwargs": {},
    },
    "yc": {
        "class": YCombinatorSignalScraper,
        "enabled": True,
        "default_kwargs": {},
    },
}
```

---

## Error Handling

1. **Scraper failures**: Log error, continue with other scrapers
2. **Upload failures**: Retry with backoff, fail if all retries exhausted
3. **Processing failures**: Log detailed error, return partial results

---

## Dependencies

```
httpx>=0.27.0        # Async HTTP client
python-dotenv>=1.0.0 # Environment variable loading
```
