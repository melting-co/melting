#!/usr/bin/env python3
"""
Local Gallery Scraper - Run locally and send results to production.

Workaround for GCE bot detection on startups.gallery.
Runs the scraper locally using your residential IP, then posts results
to the production webhook endpoint.

Usage:
    cd services/scraper
    python local_gallery_scraper.py [days]

    days: Number of days to look back (default: 7)

Examples:
    python local_gallery_scraper.py        # Last 7 days
    python local_gallery_scraper.py 14     # Last 14 days

Environment variables:
    PRODUCTION_URL: Your Cloud Run URL (e.g., https://melting-xxx.run.app)
    SCRAPER_WEBHOOK_SECRET: Same secret used in production

To schedule with cron (macOS):
    crontab -e
    # Run daily at 6 AM:
    0 6 * * * cd /path/to/melting/services/scraper && /path/to/venv/bin/python local_gallery_scraper.py 7 >> /tmp/gallery_scraper.log 2>&1
"""

import argparse
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone

import httpx
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# Add parent to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scrapers.startups_gallery.scraper import StartupsGalleryScraper


PRODUCTION_URL = os.environ["PRODUCTION_URL"]
WEBHOOK_SECRET = os.environ["SCRAPER_WEBHOOK_SECRET"]


async def main(days: int):
    print(f"[{datetime.now()}] Starting local gallery scraper")
    print("=" * 60)

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    print(f"Cutoff: {days} days ago ({cutoff.date()})")

    # Run scraper locally
    scraper = StartupsGalleryScraper()
    items = await scraper.scrape(cutoff)

    print(f"\nFound {len(items)} companies")

    if not items:
        print("No items found, exiting")
        return

    # Post to production webhook
    webhook_url = f"{PRODUCTION_URL}/api/webhooks/scraper/gallery-results"
    print(f"\nPosting to: {webhook_url}")

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            webhook_url,
            json={"items": items},
            headers={"Authorization": f"Bearer {WEBHOOK_SECRET}"},
        )

        print(f"Response status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"Success! {data}")
        else:
            print(f"Error: {response.text}")
            sys.exit(1)

    print("=" * 60)
    print(f"[{datetime.now()}] Complete")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run gallery scraper locally")
    parser.add_argument("days", nargs="?", type=int, default=7, help="Days to look back (default: 7)")
    args = parser.parse_args()

    asyncio.run(main(args.days))
