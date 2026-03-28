"""
startups.gallery/news — funding signals source.

Extracts funding announcements, groups by (company, date) into one signal each.
"""

import re
from collections import defaultdict
from datetime import datetime

from signal_sources import RawSignal, SourceConfig

SOURCE_CONFIG = SourceConfig(
    name="startups_gallery_news",
    url="https://startups.gallery/news",
    category="company_funding",
    signal_type="funding",
)


async def _click_load_more(page) -> int:
    """Click Load More twice (we run daily, so only need recent entries)."""
    clicks = 0
    max_clicks = 2
    while clicks < max_clicks:
        # News page uses a <div> with tabindex, not a <button>
        button = page.locator('div[data-highlight="true"]:has-text("Load More")').first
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


def _parse_amount_raw(amount_str: str) -> int | None:
    """Parse '$125M' or '$1.5B' into raw integer value."""
    match = re.match(r"\$?([\d.]+)\s*([BMK])?", amount_str.strip(), re.IGNORECASE)
    if not match:
        return None

    number = float(match.group(1))
    suffix = (match.group(2) or "").upper()

    multipliers = {"B": 1_000_000_000, "M": 1_000_000, "K": 1_000, "": 1}
    multiplier = multipliers[suffix]

    return int(number * multiplier)


async def parse(page, browser) -> list[RawSignal]:
    """Parse startups.gallery/news into funding signals."""
    print("  Waiting for news content to render...")
    await page.wait_for_selector('div[data-framer-name="Post"]', timeout=15000)
    print("  Content loaded, clicking Load More...")

    # Load all content
    await _click_load_more(page)

    # Extract all news rows via JS
    rows_data = await page.evaluate('''() => {
        const rows = document.querySelectorAll('div[data-framer-name="Post"]');
        return Array.from(rows).map(row => {
            // Company name from link to company profile
            const companyLink = row.querySelector('a[href*="companies"]');
            const companyText = companyLink
                ? companyLink.querySelector('.framer-text')
                : null;

            // Amount + Round (e.g., "$125M · Series C")
            const amountEl = row.querySelector('[data-framer-name="Amount"] .framer-text');

            // Date from <time> element
            const timeEl = row.querySelector('time');

            // Lead investor
            const investorLink = row.querySelector('a[href*="investors"]');
            const investorText = investorLink
                ? investorLink.querySelector('.framer-text')
                : null;

            // Press source URL
            const sourceLink = row.querySelector('a[data-framer-name="Source"]');

            return {
                company_name: companyText ? companyText.textContent.trim() : '',
                amount_round: amountEl ? amountEl.textContent.trim() : '',
                datetime: timeEl ? timeEl.getAttribute('datetime') || '' : '',
                date_text: timeEl ? timeEl.textContent.trim() : '',
                lead_investor: investorText ? investorText.textContent.trim() : '',
                source_url: sourceLink ? sourceLink.href : '',
            };
        });
    }''')

    print(f"  Found {len(rows_data)} news rows")

    # Parse rows into signals, grouped by (company, date)
    signal_key_map: dict[tuple[str, str], dict] = {}

    for row in rows_data:
        company_name = row["company_name"]
        if not company_name:
            continue

        # Parse date
        if row["datetime"]:
            dt = datetime.fromisoformat(row["datetime"].replace("Z", "+00:00"))
            signal_date = dt.strftime("%Y-%m-%d")
        else:
            dt = datetime.strptime(row["date_text"], "%b %d, %Y")
            signal_date = dt.strftime("%Y-%m-%d")

        # Parse amount and round from "$ 125M · Series C"
        amount_round = row["amount_round"]
        amount = ""
        funding_round = ""
        if "·" in amount_round:
            parts = [p.strip() for p in amount_round.split("·")]
            amount = parts[0]
            funding_round = parts[1]
        else:
            amount = amount_round.strip()

        amount_raw = _parse_amount_raw(amount)

        key = (company_name, signal_date)
        if key not in signal_key_map:
            title_parts = [company_name, "raises", amount]
            if funding_round:
                title_parts.append(funding_round)

            signal_key_map[key] = {
                "company_name": company_name,
                "signal_date": signal_date,
                "title": " ".join(title_parts),
                "data": {
                    "amount": amount,
                    "amount_raw": amount_raw,
                    "round": funding_round,
                    "lead_investor": row["lead_investor"],
                    "investors": [row["lead_investor"]] if row["lead_investor"] else [],
                    "source_url": row["source_url"],
                },
            }
        else:
            # Same company same day — merge investors
            existing = signal_key_map[key]
            if row["lead_investor"] and row["lead_investor"] not in existing["data"]["investors"]:
                existing["data"]["investors"].append(row["lead_investor"])

    # Build RawSignal objects
    signals = []
    for (company_name, signal_date), data in signal_key_map.items():
        signals.append(RawSignal(
            company_name=data["company_name"],
            title=data["title"],
            signal_date=data["signal_date"],
            data=data["data"],
        ))

    return signals
