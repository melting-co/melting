"""
TechCrunch Fundraising RSS — funding signals source.

Fetches the TechCrunch fundraising RSS feed and extracts funding announcements.
No browser needed — uses httpx + XML parsing.
"""

import re
import xml.etree.ElementTree as ET
from datetime import datetime

import httpx

from signal_sources import RawSignal, SourceConfig

SOURCE_CONFIG = SourceConfig(
    name="techcrunch",
    url="https://techcrunch.com/category/fundraising/feed/",
    category="company_funding",
    signal_type="funding",
    requires_browser=False,
)

# Matches: "Company raises $50M Series B ..."
# Groups: (company_name, amount_with_dollar, round_type)
_RAISE_PATTERN = re.compile(
    r"^(.+?)\s+(?:raises?|secures?|closes?|lands?|gets?|nabs?|bags?|grabs?)\s+"
    r"(\$[\d,.]+\s*[BMK])\s*"
    r"(?:in\s+)?(?:a\s+)?"
    r"((?:Series\s+\w+|Seed|Pre-Seed|Bridge|growth|extension)(?:\s+(?:round|funding))?)?",
    re.IGNORECASE,
)

_AMOUNT_PATTERN = re.compile(r"\$?([\d,.]+)\s*([BMK])?", re.IGNORECASE)


def _parse_amount_raw(amount_str: str) -> int | None:
    """Parse '$125M' or '$1.5B' into raw integer value."""
    match = _AMOUNT_PATTERN.match(amount_str.strip())
    if not match:
        return None

    number = float(match.group(1).replace(",", ""))
    suffix = (match.group(2) or "").upper()

    multipliers = {"B": 1_000_000_000, "M": 1_000_000, "K": 1_000, "": 1}
    return int(number * multipliers[suffix])


def _parse_rss_date(date_str: str) -> str:
    """Parse RSS pubDate like 'Mon, 25 Mar 2026 14:30:00 +0000' to YYYY-MM-DD."""
    dt = datetime.strptime(date_str.strip(), "%a, %d %b %Y %H:%M:%S %z")
    return dt.strftime("%Y-%m-%d")


async def parse(page, browser) -> list[RawSignal]:
    """Fetch TechCrunch RSS feed and extract funding signals."""
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(SOURCE_CONFIG.url)
        response.raise_for_status()

    root = ET.fromstring(response.text)

    # RSS feeds have items under channel
    channel = root.find("channel")
    if channel is None:
        raise ValueError("RSS feed missing <channel> element")

    items = channel.findall("item")
    print(f"  Found {len(items)} RSS items")

    signals = []
    skipped = 0

    for item in items:
        title_el = item.find("title")
        link_el = item.find("link")
        pub_date_el = item.find("pubDate")

        if title_el is None or title_el.text is None:
            continue

        title = title_el.text.strip()
        source_url = link_el.text.strip() if link_el is not None and link_el.text else ""
        signal_date = _parse_rss_date(pub_date_el.text) if pub_date_el is not None and pub_date_el.text else ""

        if not signal_date:
            continue

        match = _RAISE_PATTERN.match(title)
        if not match:
            skipped += 1
            continue

        company_name = match.group(1).strip()
        amount = match.group(2).strip()
        funding_round = (match.group(3) or "").strip()
        amount_raw = _parse_amount_raw(amount)

        signals.append(RawSignal(
            company_name=company_name,
            title=title,
            signal_date=signal_date,
            data={
                "amount": amount,
                "amount_raw": amount_raw,
                "round": funding_round,
                "lead_investor": "",
                "investors": [],
                "source_url": source_url,
            },
        ))

    if skipped:
        print(f"  Skipped {skipped} non-fundraising items")

    return signals
