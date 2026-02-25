"""
Daily Signal Workflow - Orchestrate daily signal scraping with deduplication.

Runs a curated set of reliable sources, filters out already-seen signals,
resolves companies before upload, and tracks state so each run only processes
new signals.

Usage:
    python -m local.signals.daily_workflow
    python -m local.signals.daily_workflow --dry-run
    python -m local.signals.daily_workflow --source techcrunch --source a16z
    python -m local.signals.daily_workflow --reset-state
    python -m local.signals.daily_workflow --verbose

Environment variables:
    PRODUCTION_URL          - Backend base URL (required)
    SCRAPER_WEBHOOK_SECRET  - Auth token for webhook (required)
    YC_EMAIL                - YC login email (optional, enables YC scraper)
    YC_PASSWORD             - YC login password (optional, enables YC scraper)
"""

import argparse
import asyncio
import logging
import os
import sys
from dataclasses import dataclass, field
from typing import Optional

from .company_resolver import CompanyResolver
from .pipeline import SCRAPERS, run_scraper
from .state_manager import StateManager
from .upload import SignalUploader, UploadError

logger = logging.getLogger(__name__)

DAILY_SOURCES = [
    # Core sources
    "yc",
    "a16z",
    "techcrunch",
    "venturefizz",
    "startups_gallery",
    "welcometothejungle",
    "wellfound",  # Note: may need work
    # BuiltIn (all cities)
    "builtin_nyc",
    "builtin_sf",
    "builtin_chicago",
    "builtin_boston",
    "builtin_la",
    "builtin_austin",
    "builtin_seattle",
    "builtin_colorado",
]


@dataclass
class SourceResult:
    """Result of processing a single source."""

    source: str
    scraped: int = 0
    new_signals: int = 0
    resolved: int = 0
    uploaded: int = 0
    duplicates_skipped: int = 0
    error: Optional[str] = None

    @property
    def succeeded(self) -> bool:
        return self.error is None


@dataclass
class WorkflowResult:
    """Aggregate result of the daily workflow run."""

    source_results: list[SourceResult] = field(default_factory=list)

    @property
    def total_scraped(self) -> int:
        return sum(r.scraped for r in self.source_results)

    @property
    def total_new(self) -> int:
        return sum(r.new_signals for r in self.source_results)

    @property
    def total_uploaded(self) -> int:
        return sum(r.uploaded for r in self.source_results)

    @property
    def failed_sources(self) -> list[str]:
        return [r.source for r in self.source_results if not r.succeeded]

    @property
    def exit_code(self) -> int:
        """0=all ok, 1=partial failure, 2=all failed."""
        total = len(self.source_results)
        if total == 0:
            return 0
        failed = len(self.failed_sources)
        if failed == 0:
            return 0
        if failed == total:
            return 2
        return 1


class DailyWorkflow:
    """
    Orchestrates daily signal scraping with state tracking and company resolution.

    Per-source flow:
      1. Scrape signals
      2. Filter to new signals not in state
      3. Resolve companies (attach company_id)
      4. Upload to webhook
      5. Update state (only on successful upload)
    """

    def __init__(
        self,
        state_manager: StateManager,
        company_resolver: CompanyResolver,
        uploader: SignalUploader,
        dry_run: bool = False,
        days: int = 7,
        headless: bool = True,
    ):
        self.state_manager = state_manager
        self.company_resolver = company_resolver
        self.uploader = uploader
        self.dry_run = dry_run
        self.days = days
        self.headless = headless

    async def run(self, sources: Optional[list[str]] = None) -> WorkflowResult:
        """Run the workflow for the given sources (defaults to DAILY_SOURCES)."""
        sources_to_run = sources or DAILY_SOURCES
        result = WorkflowResult()

        logger.info(f"Daily workflow starting: {len(sources_to_run)} sources, dry_run={self.dry_run}")

        for source in sources_to_run:
            source_result = await self.run_source(source)
            result.source_results.append(source_result)

            if source_result.succeeded:
                logger.info(
                    f"{source}: scraped={source_result.scraped}, "
                    f"new={source_result.new_signals}, "
                    f"uploaded={source_result.uploaded}"
                )
            else:
                logger.error(f"{source}: FAILED — {source_result.error}")

        logger.info(
            f"Daily workflow complete: "
            f"scraped={result.total_scraped}, "
            f"new={result.total_new}, "
            f"uploaded={result.total_uploaded}, "
            f"failed={len(result.failed_sources)}"
        )
        return result

    async def run_source(self, source: str) -> SourceResult:
        """Run the full workflow for a single source, catching all errors."""
        result = SourceResult(source=source)

        config = SCRAPERS.get(source)
        if config is None:
            result.error = f"Unknown source: {source}"
            return result

        if source == "yc" and not (os.getenv("YC_EMAIL") and os.getenv("YC_PASSWORD")):
            logger.warning(f"Skipping {source}: YC_EMAIL/YC_PASSWORD not set")
            result.error = "YC credentials not set"
            return result

        try:
            signals = await run_scraper(source, config, days=self.days, headless=self.headless)
        except Exception as e:
            result.error = f"Scrape failed: {e}"
            logger.error(f"{source}: scrape error: {e}")
            return result

        result.scraped = len(signals)

        new_signals = self.state_manager.get_new_signals(source, signals)
        result.new_signals = len(new_signals)

        if not new_signals:
            logger.info(f"{source}: no new signals")
            return result

        enriched = await self.company_resolver.resolve_batch(new_signals)
        result.resolved = sum(1 for s in enriched if s.get("company_id"))

        try:
            upload_result = await self.uploader.upload(
                source=source,
                signals=enriched,
                dry_run=self.dry_run,
            )
        except UploadError as e:
            result.error = f"Upload failed: {e}"
            logger.error(f"{source}: upload error: {e}")
            return result

        result.uploaded = upload_result.inserted
        result.duplicates_skipped = upload_result.duplicates_skipped

        if not self.dry_run:
            self.state_manager.mark_seen(source, new_signals)

        return result


def _build_workflow(args: argparse.Namespace) -> DailyWorkflow:
    """Construct DailyWorkflow from parsed CLI args and environment."""
    production_url = os.getenv("PRODUCTION_URL")
    webhook_secret = os.getenv("SCRAPER_WEBHOOK_SECRET")

    if not production_url:
        print("ERROR: PRODUCTION_URL environment variable is not set", file=sys.stderr)
        sys.exit(3)
    if not webhook_secret:
        print("ERROR: SCRAPER_WEBHOOK_SECRET environment variable is not set", file=sys.stderr)
        sys.exit(3)

    state_manager = StateManager()
    company_resolver = CompanyResolver(
        api_base_url=production_url,
        api_token=webhook_secret,
    )
    uploader = SignalUploader(
        production_url=production_url,
        webhook_secret=webhook_secret,
    )

    return DailyWorkflow(
        state_manager=state_manager,
        company_resolver=company_resolver,
        uploader=uploader,
        dry_run=args.dry_run,
        days=args.days,
        headless=not args.no_headless,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Daily signal workflow — scrape, deduplicate, resolve, upload",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m local.signals.daily_workflow
  python -m local.signals.daily_workflow --dry-run --verbose
  python -m local.signals.daily_workflow --source techcrunch --source a16z
  python -m local.signals.daily_workflow --reset-state
        """,
    )

    parser.add_argument("--dry-run", action="store_true", help="Preview without uploading or updating state")
    parser.add_argument("--source", action="append", dest="sources", metavar="NAME", help="Run specific source (repeatable)")
    parser.add_argument("--reset-state", action="store_true", help="Clear seen URLs before running")
    parser.add_argument("--verbose", "-v", action="store_true", help="Detailed logging")
    parser.add_argument("--no-headless", action="store_true", help="Show browser windows (debugging)")
    parser.add_argument("--days", type=int, default=7, help="Lookback period in days (default: 7)")

    args = parser.parse_args()

    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    workflow = _build_workflow(args)

    if args.reset_state:
        sources = args.sources or None
        if sources:
            for s in sources:
                workflow.state_manager.reset_state(s)
        else:
            workflow.state_manager.reset_state()
        logger.info("State reset complete")

    try:
        result = asyncio.run(workflow.run(sources=args.sources))
    except KeyboardInterrupt:
        print("\nInterrupted", file=sys.stderr)
        sys.exit(1)

    print(f"\nSources run:  {len(result.source_results)}")
    print(f"Total scraped: {result.total_scraped}")
    print(f"New signals:   {result.total_new}")
    print(f"Uploaded:      {result.total_uploaded}")

    if result.failed_sources:
        print(f"Failed ({len(result.failed_sources)}): {', '.join(result.failed_sources)}")

    sys.exit(result.exit_code)


if __name__ == "__main__":
    main()
