"""
BuiltIn regional sites — hiring signals source factory.

Generates source modules for BuiltIn regional job boards (NYC, SF, Boston, etc.).
All share the same DOM structure, differing only by domain.
"""

from collections import defaultdict
from datetime import date
from types import SimpleNamespace

from signal_sources import RawSignal, SourceConfig

BUILTIN_CITIES = {
    "nyc": {"domain": "builtinnyc.com", "label": "NYC"},
    "sf": {"domain": "builtinsf.com", "label": "San Francisco"},
    "boston": {"domain": "builtinboston.com", "label": "Boston"},
    "chicago": {"domain": "builtinchicago.com", "label": "Chicago"},
    "la": {"domain": "builtinla.com", "label": "Los Angeles"},
    "austin": {"domain": "builtinaustin.com", "label": "Austin"},
    "seattle": {"domain": "builtinseattle.com", "label": "Seattle"},
    "colorado": {"domain": "builtincolorado.com", "label": "Colorado"},
}


_MAX_PAGES = 10

_EXTRACT_JOBS_JS = '''() => {
    const results = [];
    const h2s = document.querySelectorAll('h2');

    for (const h2 of h2s) {
        const jobLink = h2.querySelector('a[href*="/job/"]');
        if (!jobLink) continue;

        // Walk up to find the card container with the company link
        let el = h2;
        let companyLink = null;
        while (el && el !== document.body) {
            el = el.parentElement;
            const links = el.querySelectorAll('a[href*="/company/"]');
            for (const link of links) {
                if (!link.querySelector('img')) {
                    companyLink = link;
                    break;
                }
            }
            if (companyLink) break;
        }

        if (!companyLink) continue;

        // Extract location from the card's text content
        const cardText = el.innerText;
        const lines = cardText.split('\\n').map(l => l.trim()).filter(Boolean);
        const locationLine = lines.find(
            l => l.includes(', ') && !l.includes('Annually') && l !== companyLink.textContent.trim()
        );

        results.push({
            company_name: companyLink.textContent.trim(),
            job_title: jobLink.textContent.trim(),
            location: locationLine || '',
            company_url: companyLink.href,
        });
    }

    return results;
}'''


async def _parse_builtin_page(page, browser, source_name: str, base_url: str) -> list[RawSignal]:
    """Parse a BuiltIn regional jobs page across multiple pages into hiring signals."""
    all_jobs = []

    for page_num in range(1, _MAX_PAGES + 1):
        if page_num > 1:
            url = f"{base_url}?page={page_num}"
            print(f"  Navigating to page {page_num}...")
            await browser.navigate_with_rate_limit(page, url)

        try:
            await page.wait_for_selector('.left-side-tile', timeout=15000)
        except Exception:
            print(f"  No job cards on page {page_num}, stopping pagination")
            break

        jobs_data = await page.evaluate(_EXTRACT_JOBS_JS)
        print(f"  Page {page_num}: {len(jobs_data)} jobs")

        if not jobs_data:
            break

        all_jobs.extend(jobs_data)

    print(f"  Total: {len(all_jobs)} jobs across {min(page_num, _MAX_PAGES)} pages")

    # Group by company
    company_jobs = defaultdict(list)
    company_urls = {}
    today = date.today().isoformat()

    for job in all_jobs:
        company_name = job["company_name"]
        if not company_name:
            continue

        company_jobs[company_name].append({
            "title": job["job_title"],
            "location": job["location"],
        })
        if job["company_url"]:
            company_urls[company_name] = job["company_url"]

    # Build one RawSignal per company
    signals = []
    for company_name, jobs in company_jobs.items():
        job_count = len(jobs)
        signals.append(RawSignal(
            company_name=company_name,
            title=f"{company_name} is hiring ({job_count} {'role' if job_count == 1 else 'roles'}) on {source_name}",
            signal_date=today,
            data={
                "estimated_job_count": job_count,
                "jobs": jobs,
                "company_url": company_urls[company_name] if company_name in company_urls else "",
            },
        ))

    return signals


def get_variant(city_key: str) -> SimpleNamespace:
    """Create a source module for a BuiltIn regional site."""
    city = BUILTIN_CITIES[city_key]
    source_name = f"builtin_{city_key}"

    config = SourceConfig(
        name=source_name,
        url=f"https://www.{city['domain']}/jobs",
        category="company_hiring",
        signal_type="hiring",
    )

    async def parse(page, browser) -> list[RawSignal]:
        return await _parse_builtin_page(page, browser, source_name, config.url)

    return SimpleNamespace(SOURCE_CONFIG=config, parse=parse)
