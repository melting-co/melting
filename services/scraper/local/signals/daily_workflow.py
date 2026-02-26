"""
Daily Signal Workflow - Orchestrate daily signal scraping with local resolution.

Runs a curated set of reliable sources, filters out already-seen signals,
resolves companies locally (cache + Apollo), and uploads pre-linked signals
to production.

Local Resolution Flow:
1. Scrape signals from sources
2. Filter to new signals not in state
3. Resolve companies using local cache (synced from prod) + Apollo fallback
4. Upload pre-linked signals to production
5. Update state (only on successful upload)

Usage:
    python -m local.signals.daily_workflow
    python -m local.signals.daily_workflow --dry-run
    python -m local.signals.daily_workflow --source techcrunch --source a16z
    python -m local.signals.daily_workflow --sync-companies
    python -m local.signals.daily_workflow --reset-state
    python -m local.signals.daily_workflow --verbose

Environment variables:
    PRODUCTION_URL          - Backend base URL (required for upload/sync)
    SCRAPER_WEBHOOK_SECRET  - Auth token for webhook (required for upload/sync)
    APOLLO_API_KEY          - Apollo API key (required for new company resolution)
    YC_EMAIL                - YC login email (optional, enables YC scraper)
    YC_PASSWORD             - YC login password (optional, enables YC scraper)
"""

import argparse
import asyncio
import logging
import os
import sys
from dataclasses import dataclass, field
from typing import Optional, Protocol

from .apollo_client import LocalApolloClient
from .company_cache import CompanyCache
from .deduplication import build_uploaded_keys, deduplicate_signals, filter_already_uploaded
from .local_resolver import LocalResolver
from .local_storage import LocalSignalStorage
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


class Resolver(Protocol):
    """Protocol for company resolvers."""

    async def resolve_batch(self, signals: list[dict]) -> list[dict]: ...

    def get_resolved_companies(self) -> list[dict]: ...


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
    def total_resolved(self) -> int:
        return sum(r.resolved for r in self.source_results)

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
    Orchestrates daily signal scraping with local resolution.

    Per-source flow:
      1. Scrape signals
      2. Filter to new signals not in state
      3. Resolve companies (local cache + Apollo)
      4. Upload to webhook
      5. Update state (only on successful upload)
    """

    def __init__(
        self,
        state_manager: StateManager,
        resolver: Resolver,
        uploader: SignalUploader,
        storage: LocalSignalStorage,
        dry_run: bool = False,
        days: int = 7,
        headless: bool = True,
    ):
        self.state_manager = state_manager
        self.resolver = resolver
        self.uploader = uploader
        self.storage = storage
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
                    f"resolved={source_result.resolved}, "
                    f"uploaded={source_result.uploaded}"
                )
            else:
                logger.error(f"{source}: FAILED — {source_result.error}")

        logger.info(
            f"Daily workflow complete: "
            f"scraped={result.total_scraped}, "
            f"new={result.total_new}, "
            f"resolved={result.total_resolved}, "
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

        # Resolve companies locally (cache + Apollo)
        enriched = await self.resolver.resolve_batch(new_signals)
        result.resolved = sum(1 for s in enriched if s.get("company_id"))

        # Get resolved companies for upsert
        companies = self.resolver.get_resolved_companies()

        # Store resolved signals locally
        self.storage.store_resolved(source, enriched)

        try:
            upload_result = await self.uploader.upload(
                source=source,
                signals=enriched,
                companies=companies,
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
            self.storage.mark_uploaded(source, enriched)

        return result


def _build_workflow(args: argparse.Namespace) -> DailyWorkflow:
    """Construct DailyWorkflow from parsed CLI args and environment."""
    production_url = os.getenv("PRODUCTION_URL")
    webhook_secret = os.getenv("SCRAPER_WEBHOOK_SECRET")
    apollo_key = os.getenv("APOLLO_API_KEY")

    if not production_url:
        print("ERROR: PRODUCTION_URL environment variable is not set", file=sys.stderr)
        sys.exit(3)
    if not webhook_secret:
        print("ERROR: SCRAPER_WEBHOOK_SECRET environment variable is not set", file=sys.stderr)
        sys.exit(3)
    if not apollo_key:
        print("WARNING: APOLLO_API_KEY not set, new companies won't be resolved", file=sys.stderr)

    # Local components
    company_cache = CompanyCache()
    apollo_client = LocalApolloClient(api_key=apollo_key)
    resolver = LocalResolver(
        cache=company_cache,
        apollo=apollo_client,
        create_local_companies=bool(apollo_key),
    )
    storage = LocalSignalStorage()

    state_manager = StateManager()
    uploader = SignalUploader(
        production_url=production_url,
        webhook_secret=webhook_secret,
    )

    return DailyWorkflow(
        state_manager=state_manager,
        resolver=resolver,
        uploader=uploader,
        storage=storage,
        dry_run=args.dry_run,
        days=args.days,
        headless=not args.no_headless,
    )


async def sync_companies() -> int:
    """Sync company cache from production."""
    production_url = os.getenv("PRODUCTION_URL")
    webhook_secret = os.getenv("SCRAPER_WEBHOOK_SECRET")

    if not production_url or not webhook_secret:
        print("ERROR: PRODUCTION_URL and SCRAPER_WEBHOOK_SECRET required", file=sys.stderr)
        return 1

    cache = CompanyCache()
    try:
        count = await cache.sync_from_prod(production_url, webhook_secret)
        print(f"Synced {count} companies from production")
        return 0
    except Exception as e:
        print(f"ERROR: Failed to sync companies: {e}", file=sys.stderr)
        return 1


def show_status() -> int:
    """Show storage and cache status."""
    storage = LocalSignalStorage()
    cache = CompanyCache()

    storage_stats = storage.get_stats()
    cache_stats = cache.get_stats()

    print("\n=== Signal Storage ===")
    for status in ["pending", "resolved", "uploaded"]:
        s = storage_stats[status]
        print(f"  {status}: {s['batches']} batches, {s['total']} signals ({s['linked']} linked)")

    print("\n=== Company Cache ===")
    print(f"  Companies: {cache_stats['total_companies']}")
    print(f"  Indexed domains: {cache_stats['indexed_domains']}")
    print(f"  Indexed names: {cache_stats['indexed_names']}")

    return 0


def show_unlinked() -> int:
    storage = LocalSignalStorage()
    unlinked = storage.get_unlinked()

    if not unlinked:
        print("No unlinked signals")
        return 0

    print(f"\n=== {len(unlinked)} Unlinked Signals ===\n")
    for batch_key, signal in unlinked:
        name = signal.signal["company_name"]
        domain = signal.signal["company_domain"]
        url = signal.signal["source_url"]
        print(f"  [{batch_key}] {name}")
        print(f"    domain: {domain}")
        print(f"    url: {url}")
        print()

    return 0


async def upload_resolved(dry_run: bool = False) -> int:
    """Upload resolved signals with company data from local cache."""
    storage = LocalSignalStorage()
    cache = CompanyCache()

    resolved_batches = storage.get_resolved()
    if not resolved_batches:
        print("No resolved signals to upload")
        return 0

    # Collect signals from resolved batches
    all_signals: list[dict] = []
    for batch in resolved_batches:
        for stored in batch.signals:
            all_signals.append(stored.signal)

    print(f"Collected {len(all_signals)} signals from {len(resolved_batches)} batches")

    # Filter out signals already in uploaded batches
    uploaded_batches = storage.get_uploaded()
    if uploaded_batches:
        uploaded_keys = build_uploaded_keys(uploaded_batches)
        all_signals, num_filtered = filter_already_uploaded(all_signals, uploaded_keys)
        if num_filtered > 0:
            print(f"Filtered {num_filtered} signals already uploaded")

    # Deduplicate signals across sources (within this batch)
    deduped_signals, dedup_stats = deduplicate_signals(all_signals)
    if dedup_stats.duplicates_removed > 0:
        print(f"Deduplication: removed {dedup_stats.duplicates_removed} duplicates within batch")
    all_signals = deduped_signals

    # Rebuild domains_seen after dedup
    domains_seen = set()
    for signal in all_signals:
        if "company_domain" in signal and signal["company_domain"]:
            domains_seen.add(signal["company_domain"].lower())

    # Build company payloads from cache
    companies: list[dict] = []
    for domain in domains_seen:
        company = cache.lookup_by_domain(domain)
        if company:
            payload: dict = {
                "name": company["name"],
                "domain": company["domain"],
            }
            # Add optional fields if present
            if "apollo_id" in company:
                payload["apollo_id"] = company["apollo_id"]
            if "industry" in company:
                payload["industry"] = company["industry"]
            if "employee_count" in company:
                payload["employee_count"] = company["employee_count"]
            if "city" in company:
                payload["city"] = company["city"]
            if "state" in company:
                payload["state"] = company["state"]
            if "country" in company:
                payload["country"] = company["country"]
            if "logo_url" in company:
                payload["logo_url"] = company["logo_url"]
            companies.append(payload)

    print(f"Uploading {len(all_signals)} signals with {len(companies)} companies")

    if dry_run:
        print("[DRY RUN] Would upload:")
        print(f"  Signals: {len(all_signals)}")
        print(f"  Companies: {len(companies)}")
        return 0

    production_url = os.getenv("PRODUCTION_URL")
    webhook_secret = os.getenv("SCRAPER_WEBHOOK_SECRET")
    if not production_url or not webhook_secret:
        print("ERROR: PRODUCTION_URL and SCRAPER_WEBHOOK_SECRET required", file=sys.stderr)
        return 1

    uploader = SignalUploader(production_url=production_url, webhook_secret=webhook_secret)

    # Group by source
    signals_by_source: dict[str, list[dict]] = {}
    for signal in all_signals:
        source = signal["source"]
        if source not in signals_by_source:
            signals_by_source[source] = []
        signals_by_source[source].append(signal)

    total_uploaded = 0
    for source, signals in signals_by_source.items():
        try:
            result = await uploader.upload(source=source, signals=signals, companies=companies)
            total_uploaded += result.inserted
            print(f"  {source}: {result.inserted} inserted, {result.duplicates_skipped} duplicates")
        except UploadError as e:
            print(f"  {source}: FAILED - {e}", file=sys.stderr)

    # Trigger processing for any signals without company_id
    try:
        proc = await uploader.trigger_processing()
        print(f"Processing: {proc.processed} processed, {proc.linked} linked")
    except UploadError as e:
        print(f"Processing failed: {e}", file=sys.stderr)

    # Mark uploaded
    for batch in resolved_batches:
        storage.mark_uploaded(batch.source, [s.signal for s in batch.signals], batch.date)

    print(f"\nTotal uploaded: {total_uploaded}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Daily signal workflow — scrape, resolve locally, upload",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m local.signals.daily_workflow
  python -m local.signals.daily_workflow --dry-run --verbose
  python -m local.signals.daily_workflow --source techcrunch --source a16z
  python -m local.signals.daily_workflow --sync-companies
  python -m local.signals.daily_workflow --status
  python -m local.signals.daily_workflow --unlinked
  python -m local.signals.daily_workflow --reset-state
        """,
    )

    parser.add_argument("--dry-run", action="store_true", help="Preview without uploading or updating state")
    parser.add_argument("--source", action="append", dest="sources", metavar="NAME", help="Run specific source (repeatable)")
    parser.add_argument("--reset-state", action="store_true", help="Clear seen URLs before running")
    parser.add_argument("--verbose", "-v", action="store_true", help="Detailed logging")
    parser.add_argument("--no-headless", action="store_true", help="Show browser windows (debugging)")
    parser.add_argument("--days", type=int, default=7, help="Lookback period in days (default: 7)")

    # New local workflow commands
    parser.add_argument("--sync-companies", action="store_true", help="Sync company cache from production")
    parser.add_argument("--status", action="store_true", help="Show storage and cache status")
    parser.add_argument("--unlinked", action="store_true", help="Show unlinked signals")
    parser.add_argument("--upload-resolved", action="store_true", help="Upload resolved signals with companies")

    args = parser.parse_args()

    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    # Handle special commands
    if args.sync_companies:
        sys.exit(asyncio.run(sync_companies()))

    if args.status:
        sys.exit(show_status())

    if args.unlinked:
        sys.exit(show_unlinked())

    if args.upload_resolved:
        sys.exit(asyncio.run(upload_resolved(dry_run=args.dry_run)))

    # Build and run workflow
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

    print(f"\nSources run:   {len(result.source_results)}")
    print(f"Total scraped: {result.total_scraped}")
    print(f"New signals:   {result.total_new}")
    print(f"Resolved:      {result.total_resolved}")
    print(f"Uploaded:      {result.total_uploaded}")

    if result.failed_sources:
        print(f"Failed ({len(result.failed_sources)}): {', '.join(result.failed_sources)}")

    sys.exit(result.exit_code)


if __name__ == "__main__":
    main()
