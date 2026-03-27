"""
Welcome to the Jungle — hiring signals source.

Fetches job listings from the WTTJ Algolia API and groups by company.
No browser needed — direct HTTP API call.
"""

from collections import defaultdict
from datetime import datetime

import httpx

from signal_sources import RawSignal, SourceConfig

SOURCE_CONFIG = SourceConfig(
    name="welcometothejungle",
    url="https://csekhvms53-dsn.algolia.net/1/indexes/wttj_jobs_production_en/query",
    category="company_hiring",
    signal_type="hiring",
    requires_browser=False,
)

_ALGOLIA_HEADERS = {
    "x-algolia-application-id": "CSEKHVMS53",
    "x-algolia-api-key": "4bd8f6215d0cc52b26430765769e65a0",
    "Referer": "https://www.welcometothejungle.com/",
    "Content-Type": "application/json",
}


async def parse(page, browser) -> list[RawSignal]:
    """Fetch WTTJ jobs from Algolia API and group by company into hiring signals."""
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            SOURCE_CONFIG.url,
            headers=_ALGOLIA_HEADERS,
            json={"params": "hitsPerPage=1000&query="},
        )
        response.raise_for_status()

    data = response.json()
    hits = data["hits"]
    print(f"  Fetched {len(hits)} job listings from Algolia")

    # Group by (company, date) using published_at for freshness
    # Key: (company_name, signal_date) → list of jobs
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)

    for hit in hits:
        org = hit["organization"]
        company_name = org["name"]

        # Use published_at for actual posting date
        dt = datetime.fromisoformat(hit["published_at"].replace("Z", "+00:00"))
        signal_date = dt.strftime("%Y-%m-%d")

        job_info = {
            "title": hit["name"],
        }

        # Extract location from offices array
        if "offices" in hit and hit["offices"]:
            office = hit["offices"][0]
            parts = []
            if "city" in office:
                parts.append(office["city"])
            if "country" in office:
                parts.append(office["country"])
            if parts:
                job_info["location"] = ", ".join(parts)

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
