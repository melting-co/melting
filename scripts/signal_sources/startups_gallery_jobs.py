"""
startups.gallery/jobs — hiring signals source.

Extracts job listings, groups by company into one signal per company per day.
"""

from collections import defaultdict
from datetime import date, datetime

from signal_sources import RawSignal, SourceConfig

SOURCE_CONFIG = SourceConfig(
    name="startups_gallery_jobs",
    url="https://startups.gallery/jobs",
    category="company_hiring",
    signal_type="hiring",
)


async def _click_load_more(page) -> int:
    """Click Load More to load all job listings."""
    clicks = 0
    max_clicks = 20
    while clicks < max_clicks:
        button = page.locator('button:has-text("Load More")').first
        try:
            if not await button.is_visible(timeout=3000):
                break
        except Exception:
            break

        await button.scroll_into_view_if_needed()
        await button.click()
        await page.wait_for_timeout(3000)
        clicks += 1
        print(f"  Clicked Load More ({clicks})")

    return clicks


def _parse_date(iso_datetime: str, fallback_text: str) -> str:
    """
    Parse date from ISO datetime attribute or text like 'Mar 25, 2026'.

    Raises ValueError if neither can be parsed.
    """
    if iso_datetime:
        dt = datetime.fromisoformat(iso_datetime.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")

    cleaned = fallback_text.replace("Posted on", "").strip()
    dt = datetime.strptime(cleaned, "%b %d, %Y")
    return dt.strftime("%Y-%m-%d")


async def parse(page, browser) -> list[RawSignal]:
    """Parse startups.gallery/jobs into hiring signals grouped by company."""
    # Load all content
    await _click_load_more(page)

    # Extract all job items via JS for performance
    jobs_data = await page.evaluate('''() => {
        const items = document.querySelectorAll('#feed-1 > a');
        return Array.from(items).map(item => {
            const title = item.querySelector('h2');
            const time = item.querySelector('time');
            const href = item.href;

            return {
                job_title: title ? title.textContent.trim() : '',
                metadata: time ? time.textContent.trim() : '',
                datetime: time ? time.getAttribute('datetime') || '' : '',
                url: href || '',
            };
        });
    }''')

    print(f"  Found {len(jobs_data)} job listings")

    # Parse metadata and group by company
    company_jobs = defaultdict(list)
    company_dates = {}

    for job in jobs_data:
        metadata = job["metadata"]
        # Format: "Company · Location · Posted on Mar 25, 2026"
        parts = [p.strip() for p in metadata.split("·")]
        if not parts or not parts[0]:
            continue

        company_name = parts[0]
        location = parts[1] if len(parts) > 1 else ""
        date_text = parts[-1] if len(parts) > 2 else ""

        signal_date = _parse_date(job["datetime"], date_text)

        company_jobs[company_name].append({
            "title": job["job_title"],
            "url": job["url"],
            "location": location,
        })
        company_dates[company_name] = signal_date

    # Build one RawSignal per company
    signals = []
    for company_name, jobs in company_jobs.items():
        signal_date = company_dates[company_name]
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
