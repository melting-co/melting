"""
Signal Pipeline - Orchestrate scraping, uploading, and processing.

Main CLI entry point for running the signals pipeline:
    scrape → upload → process

Usage:
    # Full pipeline: scrape → upload → process
    python -m local.signals.pipeline --process

    # Just scrape and save locally
    python -m local.signals.pipeline --scrape-only

    # Upload previously scraped signals
    python -m local.signals.pipeline --upload-only

    # Trigger processing of already-uploaded signals
    python -m local.signals.pipeline --process-only

    # Options
    python -m local.signals.pipeline --source techcrunch --days 3
    python -m local.signals.pipeline --dry-run

Environment variables:
    PRODUCTION_URL - Base URL for production (required for upload)
    SCRAPER_WEBHOOK_SECRET - Webhook authentication secret (required for upload)
"""

import argparse
import asyncio
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from .source_scrapers import (
    A16ZSignalScraper,
    AuthenticJobsSignalScraper,
    CryptocurrencyJobsSignalScraper,
    BuiltInSignalScraper,
    GoRailsSignalScraper,
    HiringCafeSignalScraper,
    ITJobProSignalScraper,
    JobrightSignalScraper,
    JoinRiseSignalScraper,
    NoDeskSignalScraper,
    StartupsGallerySignalScraper,
    TechCareersSignalScraper,
    TechCrunchSignalScraper,
    TheMuseSignalScraper,
    VentureFizzSignalScraper,
    WelcomeToTheJungleSignalScraper,
    WellfoundSignalScraper,
    YCombinatorSignalScraper,
)
from .upload import ProcessResult, SignalUploader, UploadError, UploadResult

logger = logging.getLogger(__name__)

# Output directory for scraped signals
OUTPUT_DIR = Path(__file__).parent / "output"


@dataclass
class ScraperConfig:
    """Configuration for a signal scraper."""

    scraper_class: type
    enabled: bool
    default_kwargs: dict
    uses_browser: bool = True  # Whether scraper uses Playwright (accepts headless param)


# Scraper registry
SCRAPERS: dict[str, ScraperConfig] = {
    "a16z": ScraperConfig(
        scraper_class=A16ZSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=True,
    ),
    "startups_gallery": ScraperConfig(
        scraper_class=StartupsGallerySignalScraper,
        enabled=True,
        default_kwargs={},  # signal_type passed to scrape(), not __init__
        uses_browser=True,
    ),
    "techcrunch": ScraperConfig(
        scraper_class=TechCrunchSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx, not Playwright
    ),
    "builtin_nyc": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "nyc"},
        uses_browser=True,
    ),
    "builtin_sf": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "sf"},
        uses_browser=True,
    ),
    "builtin_chicago": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "chicago"},
        uses_browser=True,
    ),
    "builtin_boston": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "boston"},
        uses_browser=True,
    ),
    "builtin_la": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "la"},
        uses_browser=True,
    ),
    "builtin_austin": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "austin"},
        uses_browser=True,
    ),
    "builtin_seattle": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "seattle"},
        uses_browser=True,
    ),
    "builtin_colorado": ScraperConfig(
        scraper_class=BuiltInSignalScraper,
        enabled=True,
        default_kwargs={"region": "colorado"},
        uses_browser=True,
    ),
    "venturefizz": ScraperConfig(
        scraper_class=VentureFizzSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=True,
    ),
    "yc": ScraperConfig(
        scraper_class=YCombinatorSignalScraper,
        enabled=False,  # Disabled - slow and often blocked
        uses_browser=True,
        default_kwargs={},
    ),
    "nodesk": ScraperConfig(
        scraper_class=NoDeskSignalScraper,
        enabled=True,
        uses_browser=False,  # Uses Algolia REST API, not Playwright
        default_kwargs={},
    ),
    "cryptocurrencyjobs": ScraperConfig(
        scraper_class=CryptocurrencyJobsSignalScraper,
        enabled=True,
        uses_browser=False,  # Uses RSS feed, not Playwright
        default_kwargs={},
    ),
    "welcometothejungle": ScraperConfig(
        scraper_class=WelcomeToTheJungleSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses Algolia REST API, not Playwright
    ),
    "wellfound": ScraperConfig(
        scraper_class=WellfoundSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=True,
    ),
    "hiring_cafe": ScraperConfig(
        scraper_class=HiringCafeSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx, not Playwright
    ),
    "jobright": ScraperConfig(
        scraper_class=JobrightSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx SSR scraping, not Playwright
    ),
    "joinrise": ScraperConfig(
        scraper_class=JoinRiseSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx REST API, not Playwright
    ),
    "techcareers": ScraperConfig(
        scraper_class=TechCareersSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx SSR scraping, not Playwright
    ),
    "gorails": ScraperConfig(
        scraper_class=GoRailsSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx RSS feed, not Playwright
    ),
    "authenticjobs": ScraperConfig(
        scraper_class=AuthenticJobsSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx WP Job Manager RSS feed, not Playwright
    ),
    "itjobpro": ScraperConfig(
        scraper_class=ITJobProSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses httpx WP Job Manager RSS feed, not Playwright
    ),
    "themuse": ScraperConfig(
        scraper_class=TheMuseSignalScraper,
        enabled=True,
        default_kwargs={},
        uses_browser=False,  # Uses public REST API, not Playwright
    ),
}


@dataclass
class PipelineResult:
    """Result of running the pipeline."""

    run_id: Optional[str] = None
    scraped: int = 0
    uploaded: int = 0
    duplicates_skipped: int = 0
    processed: int = 0
    linked: int = 0
    errors: list[str] = field(default_factory=list)


def get_output_path(date: Optional[str] = None, suffix: str = "signals") -> Path:
    """Get the output file path for today's signals."""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    return OUTPUT_DIR / f"{date}_{suffix}.json"


async def run_scraper(
    name: str,
    config: ScraperConfig,
    days: int,
    headless: bool = True,
) -> list[dict]:
    """
    Run a single scraper and return signals.

    Args:
        name: Scraper identifier
        config: Scraper configuration
        days: Number of days to look back
        headless: Run browser in headless mode

    Returns:
        List of signal dictionaries
    """
    logger.info(f"Running scraper: {name}")

    # Only pass headless to scrapers that use a browser
    if config.uses_browser:
        scraper = config.scraper_class(headless=headless, **config.default_kwargs)
    else:
        scraper = config.scraper_class(**config.default_kwargs)

    # Different scrapers have different scrape method signatures
    if name == "a16z":
        signals = await scraper.scrape()
    elif name == "techcrunch":
        # TechCrunch only supports days parameter
        signals = await scraper.scrape(days=days)
    elif name == "startups_gallery":
        # StartupsGallery supports days and signal_type
        signals = await scraper.scrape(days=days)
    elif name.startswith("builtin_"):
        # BuiltIn scraper has separate methods for funding and hiring
        funding_signals = await scraper.scrape(days=days)
        hiring_signals = await scraper.scrape_hiring()
        signals = funding_signals + hiring_signals
    elif name == "venturefizz":
        # VentureFizz doesn't support date filtering
        signals = await scraper.scrape()
    elif name == "yc":
        # YC scraper tracks state internally
        signals = await scraper.scrape()
    elif name == "nodesk":
        signals = await scraper.scrape(days=days)
    elif name == "cryptocurrencyjobs":
        signals = await scraper.scrape(days=days)
    elif name == "welcometothejungle":
        signals = await scraper.scrape(days=days)
    elif name == "wellfound":
        signals = await scraper.scrape()
    elif name == "hiring_cafe":
        signals = await scraper.scrape()
    elif name == "jobright":
        signals = await scraper.scrape()
    elif name == "joinrise":
        signals = await scraper.scrape()
    elif name == "techcareers":
        signals = await scraper.scrape()
    elif name == "gorails":
        signals = await scraper.scrape()
    elif name == "authenticjobs":
        signals = await scraper.scrape()
    elif name == "itjobpro":
        signals = await scraper.scrape()
    elif name == "themuse":
        signals = await scraper.scrape(days=days)
    else:
        # Generic fallback
        signals = await scraper.scrape(days=days)

    logger.info(f"  {name}: Found {len(signals)} signals")
    return signals


async def scrape_all(
    sources: Optional[list[str]] = None,
    days: int = 7,
    headless: bool = True,
) -> dict[str, list[dict]]:
    """
    Run all enabled scrapers and collect signals.

    Args:
        sources: List of specific sources to scrape (None = all enabled)
        days: Number of days to look back
        headless: Run browsers in headless mode

    Returns:
        Dict mapping source name to list of signals
    """
    results: dict[str, list[dict]] = {}

    for name, config in SCRAPERS.items():
        # Skip if not in requested sources
        if sources and name not in sources:
            continue

        # Skip if not enabled
        if not config.enabled and (not sources or name not in sources):
            logger.info(f"Skipping disabled scraper: {name}")
            continue

        try:
            signals = await run_scraper(name, config, days, headless)
            results[name] = signals
        except Exception as e:
            logger.error(f"Scraper {name} failed: {e}")
            results[name] = []

    return results


async def run_pipeline(
    scrape_only: bool = False,
    upload_only: bool = False,
    process_only: bool = False,
    trigger_process: bool = False,
    sources: Optional[list[str]] = None,
    days: int = 7,
    dry_run: bool = False,
    headless: bool = True,
    input_file: Optional[str] = None,
) -> PipelineResult:
    """
    Run the signals pipeline.

    Args:
        scrape_only: Only scrape, don't upload
        upload_only: Only upload previously scraped signals
        process_only: Only trigger processing
        trigger_process: Trigger processing after upload
        sources: Specific sources to scrape
        days: Number of days to look back
        dry_run: Preview without actually uploading
        headless: Run browsers in headless mode
        input_file: Input file for upload-only mode

    Returns:
        PipelineResult with statistics
    """
    # Generate run_id for tracking
    run_id = str(uuid.uuid4())
    result = PipelineResult(run_id=run_id)
    all_signals: list[dict] = []
    today = datetime.now().strftime("%Y-%m-%d")

    logger.info(f"Starting pipeline run: {run_id}")

    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # STEP 1: SCRAPE
    if not upload_only and not process_only:
        logger.info("=" * 60)
        logger.info("STEP 1: SCRAPING")
        logger.info("=" * 60)

        scraped_by_source = await scrape_all(
            sources=sources,
            days=days,
            headless=headless,
        )

        # Combine all signals
        for source_name, signals in scraped_by_source.items():
            all_signals.extend(signals)

        result.scraped = len(all_signals)
        logger.info(f"Total signals scraped: {result.scraped}")

        # Save to file
        output_path = get_output_path(today, "signals")
        with open(output_path, "w") as f:
            json.dump(all_signals, f, indent=2)
        logger.info(f"Saved signals to {output_path}")

        if scrape_only:
            logger.info("Scrape-only mode: stopping here")
            return result

    # STEP 2: UPLOAD
    if not process_only:
        logger.info("=" * 60)
        logger.info("STEP 2: UPLOADING")
        logger.info("=" * 60)

        # Load signals if upload-only mode
        if upload_only:
            if input_file:
                input_path = Path(input_file)
            else:
                input_path = get_output_path(today, "signals")

            if not input_path.exists():
                error_msg = f"Input file not found: {input_path}"
                logger.error(error_msg)
                result.errors.append(error_msg)
                return result

            with open(input_path) as f:
                all_signals = json.load(f)
            logger.info(f"Loaded {len(all_signals)} signals from {input_path}")

        if not all_signals:
            logger.info("No signals to upload")
        else:
            try:
                uploader = SignalUploader()

                # Group signals by source for upload
                signals_by_source: dict[str, list[dict]] = {}
                for signal in all_signals:
                    source = signal["source"]
                    if source not in signals_by_source:
                        signals_by_source[source] = []
                    signals_by_source[source].append(signal)

                # Build client metadata for run tracking
                client_metadata = {
                    "days": days,
                    "sources": list(signals_by_source.keys()),
                    "scraped_at": today,
                }

                # Upload each source's signals
                for source, signals in signals_by_source.items():
                    upload_result = await uploader.upload(
                        source=source,
                        signals=signals,
                        dry_run=dry_run,
                        run_id=run_id,
                        run_type="manual",
                        client_metadata=client_metadata,
                    )
                    result.uploaded += upload_result.inserted
                    result.duplicates_skipped += upload_result.duplicates_skipped

                logger.info(
                    f"Upload complete: {result.uploaded} inserted, "
                    f"{result.duplicates_skipped} duplicates skipped"
                )

            except ValueError as e:
                error_msg = f"Configuration error: {e}"
                logger.error(error_msg)
                result.errors.append(error_msg)
                return result
            except UploadError as e:
                error_msg = f"Upload failed: {e}"
                logger.error(error_msg)
                result.errors.append(error_msg)
                return result

    # STEP 3: PROCESS
    if process_only or trigger_process:
        logger.info("=" * 60)
        logger.info("STEP 3: PROCESSING")
        logger.info("=" * 60)

        try:
            uploader = SignalUploader()
            process_result = await uploader.trigger_processing(
                dry_run=dry_run,
                run_id=run_id,
            )

            result.processed = process_result.processed
            result.linked = process_result.linked

            if process_result.errors:
                result.errors.extend(process_result.errors)

        except ValueError as e:
            error_msg = f"Configuration error: {e}"
            logger.error(error_msg)
            result.errors.append(error_msg)
        except UploadError as e:
            error_msg = f"Processing failed: {e}"
            logger.error(error_msg)
            result.errors.append(error_msg)

    # Save results
    results_path = get_output_path(today, "results")
    with open(results_path, "w") as f:
        json.dump(
            {
                "run_id": run_id,
                "date": today,
                "scraped": result.scraped,
                "uploaded": result.uploaded,
                "duplicates_skipped": result.duplicates_skipped,
                "processed": result.processed,
                "linked": result.linked,
                "errors": result.errors,
            },
            f,
            indent=2,
        )
    logger.info(f"Saved results to {results_path}")
    logger.info(f"Pipeline run {run_id} complete")

    return result


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Signal Pipeline - Scrape, upload, and process signals",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Full pipeline with processing
  python -m local.signals.pipeline --process

  # Just scrape and save locally
  python -m local.signals.pipeline --scrape-only

  # Scrape specific source
  python -m local.signals.pipeline --source techcrunch --scrape-only

  # Upload previously scraped signals
  python -m local.signals.pipeline --upload-only

  # Dry run (preview without uploading)
  python -m local.signals.pipeline --dry-run
        """,
    )

    # Mode flags (mutually exclusive behavior)
    mode_group = parser.add_argument_group("Mode")
    mode_group.add_argument(
        "--scrape-only",
        action="store_true",
        help="Only scrape signals, don't upload",
    )
    mode_group.add_argument(
        "--upload-only",
        action="store_true",
        help="Only upload previously scraped signals",
    )
    mode_group.add_argument(
        "--process-only",
        action="store_true",
        help="Only trigger processing of uploaded signals",
    )
    mode_group.add_argument(
        "--process",
        action="store_true",
        help="Trigger processing after upload (full pipeline)",
    )

    # Scraping options
    scrape_group = parser.add_argument_group("Scraping")
    scrape_group.add_argument(
        "--source",
        type=str,
        choices=list(SCRAPERS.keys()),
        action="append",
        help="Specific source to scrape (can be repeated)",
    )
    scrape_group.add_argument(
        "--days",
        type=int,
        default=7,
        help="Number of days to look back (default: 7)",
    )
    scrape_group.add_argument(
        "--no-headless",
        action="store_true",
        help="Run browsers in visible mode (for debugging)",
    )

    # Upload options
    upload_group = parser.add_argument_group("Upload")
    upload_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what would be uploaded without actually sending",
    )
    upload_group.add_argument(
        "--input",
        type=str,
        help="Input file for upload-only mode (default: today's signals)",
    )

    # General options
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    parser.add_argument(
        "--list-sources",
        action="store_true",
        help="List available sources and exit",
    )

    args = parser.parse_args()

    # List sources and exit
    if args.list_sources:
        print("Available sources:")
        for name, config in SCRAPERS.items():
            status = "enabled" if config.enabled else "disabled"
            print(f"  {name}: {status}")
        return

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    # Run pipeline
    result = asyncio.run(
        run_pipeline(
            scrape_only=args.scrape_only,
            upload_only=args.upload_only,
            process_only=args.process_only,
            trigger_process=args.process,
            sources=args.source,
            days=args.days,
            dry_run=args.dry_run,
            headless=not args.no_headless,
            input_file=args.input,
        )
    )

    # Print summary
    print("\n" + "=" * 60)
    print("PIPELINE COMPLETE")
    print("=" * 60)
    print(f"  Run ID:            {result.run_id}")
    print(f"  Scraped:           {result.scraped}")
    print(f"  Uploaded:          {result.uploaded}")
    print(f"  Duplicates:        {result.duplicates_skipped}")
    print(f"  Processed:         {result.processed}")
    print(f"  Linked:            {result.linked}")

    if result.errors:
        print(f"\n  Errors ({len(result.errors)}):")
        for error in result.errors[:5]:
            print(f"    - {error}")
        if len(result.errors) > 5:
            print(f"    ... and {len(result.errors) - 5} more")


if __name__ == "__main__":
    main()
