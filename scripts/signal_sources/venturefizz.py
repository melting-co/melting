"""
VentureFizz — hiring signals source.

Fetches featured job listings from VentureFizz's WordPress REST API and groups by company.
No browser needed — direct HTTP API.
"""

from collections import defaultdict
from datetime import datetime
from html import unescape

import httpx

from signal_sources import RawSignal, SourceConfig

SOURCE_CONFIG = SourceConfig(
    name="venturefizz",
    url="https://venturefizz.com/wp-json/wp/v2/job_listing",
    category="company_hiring",
    signal_type="hiring",
    requires_browser=False,
)

_MAX_PAGES = 10

_API_PARAMS = {
    "per_page": 100,
    "_fields": "id,title,slug,date,metas",
}


async def parse(page, browser) -> list[RawSignal]:
    """Fetch VentureFizz jobs from WP REST API and group by company."""
    all_jobs = []
    page_num = 1

    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    async with httpx.AsyncClient(timeout=30, headers=headers) as client:
        while True:
            response = await client.get(
                SOURCE_CONFIG.url,
                params={**_API_PARAMS, "page": page_num},
            )
            if response.status_code == 400:
                # WP returns 400 when page exceeds total pages
                break
            response.raise_for_status()

            jobs = response.json()
            if not jobs:
                break

            all_jobs.extend(jobs)
            print(f"  Page {page_num}: {len(jobs)} jobs")

            # Stop if we got fewer than per_page (last page) or hit max pages
            if len(jobs) < _API_PARAMS["per_page"] or page_num >= _MAX_PAGES:
                break
            page_num += 1

    print(f"  Fetched {len(all_jobs)} total jobs")

    # Group by (company, date)
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)

    for job in all_jobs:
        metas = job["metas"]
        company_name = metas["_job_employer_name"]
        if not company_name:
            continue

        dt = datetime.fromisoformat(job["date"])
        signal_date = dt.strftime("%Y-%m-%d")

        job_info = {
            "title": unescape(job["title"]["rendered"]),
        }

        address = metas["_job_address"]
        if address:
            job_info["location"] = address

        grouped[(company_name, signal_date)].append(job_info)

    # Build one RawSignal per (company, date)
    signals = []
    for (company_name, signal_date), jobs in grouped.items():
        job_count = len(jobs)
        signals.append(RawSignal(
            company_name=company_name,
            title=f"{company_name} is hiring ({job_count} {'role' if job_count == 1 else 'roles'})",
            signal_date=signal_date,
            data={
                "estimated_job_count": job_count,
                "jobs": jobs,
            },
        ))

    return signals
