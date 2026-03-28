#!/usr/bin/env python3
"""
Local signal scraper — scrapes sources and saves pending signals to the prod database.

Automatically starts Cloud SQL proxy for prod DB connection.

Usage:
    python scripts/scrape_signals.py --source startups_gallery_jobs
    python scripts/scrape_signals.py --source startups_gallery_news --dry-run
    python scripts/scrape_signals.py --source startups_gallery_jobs --days 7
"""

import argparse
import asyncio
import os
import signal
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

# Set up sys.path before any project imports
_project_root = Path(__file__).parent.parent
sys.path.insert(0, str(_project_root / "src"))
sys.path.insert(0, str(_project_root / "scripts"))
sys.path.insert(0, str(_project_root / "services" / "scraper-v2"))

from dotenv import load_dotenv

load_dotenv(_project_root / ".env")

from signal_sources import RawSignal, SourceConfig, get_source, make_dedup_key

# Prod Cloud SQL connection config
CLOUD_SQL_INSTANCE = "melting-479219:us-central1:melting-db"
CLOUD_SQL_PROXY_PORT = 5433
PROD_DB_NAME = "melting_db_v2"
PROD_DB_USER = "postgres"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape signal sources and save pending signals")
    parser.add_argument(
        "--source",
        required=True,
        help="Source to scrape (e.g., startups_gallery_jobs, startups_gallery_news)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Extract and print signals without saving to DB",
    )
    parser.add_argument(
        "--days",
        type=int,
        help="Only include signals from the last N days",
    )
    return parser.parse_args()


def _is_port_open(port: int) -> bool:
    """Check if a port is listening on localhost."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("localhost", port)) == 0


def start_cloud_sql_proxy() -> subprocess.Popen | None:
    """Start Cloud SQL proxy if not already running. Returns process to clean up, or None if reusing existing."""
    if _is_port_open(CLOUD_SQL_PROXY_PORT):
        print(f"Cloud SQL proxy already running on port {CLOUD_SQL_PROXY_PORT}")
        return None

    print(f"Starting Cloud SQL proxy on port {CLOUD_SQL_PROXY_PORT}...")
    proc = subprocess.Popen(
        [
            "cloud-sql-proxy",
            CLOUD_SQL_INSTANCE,
            f"--port={CLOUD_SQL_PROXY_PORT}",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    # Wait for proxy to be ready
    for _ in range(10):
        time.sleep(0.5)
        if proc.poll() is not None:
            stderr = proc.stderr.read().decode()
            raise RuntimeError(f"Cloud SQL proxy exited unexpectedly: {stderr}")

        if _is_port_open(CLOUD_SQL_PROXY_PORT):
            print("Cloud SQL proxy ready")
            return proc

    proc.kill()
    raise RuntimeError("Cloud SQL proxy failed to start within 5 seconds")


def configure_prod_db():
    """Override env vars to point at prod DB via Cloud SQL proxy."""
    # Get prod password from GCP Secret Manager
    result = subprocess.run(
        [
            "gcloud", "secrets", "versions", "access", "latest",
            "--secret=DB_PASSWORD", "--project=melting-479219",
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Failed to get DB_PASSWORD from Secret Manager: {result.stderr}")

    os.environ["DB_HOST"] = "localhost"
    os.environ["DB_PORT"] = str(CLOUD_SQL_PROXY_PORT)
    os.environ["DB_NAME"] = PROD_DB_NAME
    os.environ["DB_USER"] = PROD_DB_USER
    os.environ["DB_PASSWORD"] = result.stdout.strip()


def print_signals_table(signals: list[RawSignal]) -> None:
    """Print signals in a readable table format."""
    if not signals:
        print("  (no signals)")
        return

    for i, s in enumerate(signals, 1):
        print(f"  {i:3d}. {s.company_name}")
        print(f"       {s.title}")
        print(f"       date={s.signal_date}  domain={s.company_domain or '?'}")
        if s.data:
            data_preview = {k: v for k, v in s.data.items() if k != "jobs"}
            if "jobs" in s.data:
                data_preview["job_count"] = len(s.data["jobs"])
            print(f"       data={data_preview}")
        print()


async def scrape_and_save(args: argparse.Namespace) -> None:
    # Load source module
    source_module = get_source(args.source)
    config: SourceConfig = source_module.SOURCE_CONFIG

    print(f"Scraping: {config.name}")
    print(f"URL: {config.url}")
    print(f"Method: {'browser' if config.requires_browser else 'HTTP'}")
    print()

    if config.requires_browser:
        # Import browser after sys.path is set up
        from src.browser.client import PlaywrightBrowser

        # Scrape with stealth browser
        async with PlaywrightBrowser(proxy_url="disabled") as browser:
            page = await browser.new_page()
            await browser.navigate_with_rate_limit(page, config.url)

            signals: list[RawSignal] = await source_module.parse(page, browser)
            await page.close()
    else:
        # HTTP-only source — no browser needed
        signals: list[RawSignal] = await source_module.parse(None, None)

    print(f"Extracted {len(signals)} signals")

    # Filter by --days
    if args.days:
        cutoff = (date.today() - timedelta(days=args.days)).isoformat()
        before_count = len(signals)
        signals = [s for s in signals if s.signal_date >= cutoff]
        filtered = before_count - len(signals)
        if filtered:
            print(f"Filtered out {filtered} signals older than {args.days} days")

    # Dry run — just print
    if args.dry_run:
        print("\n--- DRY RUN (not saving) ---\n")
        print_signals_table(signals)
        print(f"Total: {len(signals)} signals")
        return

    # Connect to prod DB
    configure_prod_db()
    proxy_proc = start_cloud_sql_proxy()

    try:
        # Save to pending_signals
        from melting.core.dao.pending_signals_dao import PendingSignalsDAO
        from melting.infra.pool_manager import ThreadAwarePoolManager

        dao = PendingSignalsDAO()
        inserted = 0
        skipped = 0
        errors = 0

        for s in signals:
            try:
                result = await dao.insert({
                    "company_name": s.company_name,
                    "company_domain": s.company_domain,
                    "category": config.category,
                    "signal_type": config.signal_type,
                    "source": config.name,
                    "source_url": make_dedup_key(config.name, s.company_name, s.signal_date),
                    "title": s.title,
                    "signal_date": s.signal_date,
                    "data": s.data,
                })
                if result:
                    inserted += 1
                else:
                    skipped += 1
            except Exception as e:
                errors += 1
                print(f"  ERROR inserting {s.company_name}: {e}")

        await ThreadAwarePoolManager.close_all_pools()

        # Summary
        print(f"\nSource: {config.name}")
        print(f"DB: {PROD_DB_NAME}")
        print(f"Signals found: {len(signals)}")
        print(f"Inserted: {inserted}")
        print(f"Duplicates skipped: {skipped}")
        if errors:
            print(f"Errors: {errors}")
    finally:
        if proxy_proc:
            proxy_proc.terminate()
            proxy_proc.wait(timeout=5)
            print("Cloud SQL proxy stopped")


def main():
    args = parse_args()
    asyncio.run(scrape_and_save(args))


if __name__ == "__main__":
    main()
