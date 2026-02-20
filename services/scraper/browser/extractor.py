"""
Page content extraction utilities.
"""

from typing import Any, Dict, List, Optional

from playwright.async_api import Page

from core.infrastructure.logging import logger


async def extract_page_content(
    page: Page,
    include_html: bool = False,
    include_links: bool = True,
    max_text_length: Optional[int] = None
) -> Dict[str, Any]:
    """
    Extract structured content from page.

    Uses Playwright's built-in methods for reliable extraction.

    Args:
        page: Playwright page
        include_html: Include full HTML content
        include_links: Extract all links on page
        max_text_length: Truncate text to max length (for LLM token limits)

    Returns:
        {
            "url": "https://...",
            "title": "Page title",
            "text": "Clean text content",
            "html": "Full HTML" (if include_html=True),
            "links": [{"text": "...", "href": "..."}] (if include_links=True),
            "metadata": {
                "content_length": 12345,
                "has_forms": true,
                "has_tables": true
            }
        }
    """
    logger.debug(f"Extracting content from: {page.url}")

    # Basic content extraction using Playwright APIs
    url = page.url
    title = await page.title()
    text = await page.inner_text('body')

    # Truncate if needed (for LLM token limits)
    if max_text_length and len(text) > max_text_length:
        text = text[:max_text_length] + "... [truncated]"

    result = {
        "url": url,
        "title": title,
        "text": text
    }

    # Optional: Include full HTML
    if include_html:
        result["html"] = await page.content()

    # Optional: Extract links
    if include_links:
        links = await page.evaluate('''() => {
            return Array.from(document.links).map(link => ({
                text: link.innerText.trim(),
                href: link.href
            })).filter(link => link.text && link.href);
        }''')
        result["links"] = links

    # Metadata for context
    metadata = await page.evaluate('''() => {
        return {
            content_length: document.body.innerText.length,
            has_forms: document.forms.length > 0,
            has_tables: document.querySelectorAll('table').length > 0,
            link_count: document.links.length,
            image_count: document.images.length
        };
    }''')
    result["metadata"] = metadata

    # Log extraction results (links is conditional based on include_links)
    link_count = len(result['links']) if 'links' in result else 0
    logger.info(f"Extracted {len(text)} chars, {link_count} links")
    return result


async def extract_table_data(page: Page, table_selector: str = "table") -> List[Dict[str, str]]:
    """
    Extract structured data from HTML table.

    Args:
        page: Playwright page
        table_selector: CSS selector for table

    Returns:
        List of row dictionaries with column headers as keys
    """
    return await page.evaluate('''(selector) => {
        const table = document.querySelector(selector);
        if (!table) return [];

        const headers = Array.from(table.querySelectorAll('th')).map(th => th.innerText.trim());
        const rows = Array.from(table.querySelectorAll('tbody tr'));

        return rows.map(row => {
            const cells = Array.from(row.querySelectorAll('td'));
            const rowData = {};
            cells.forEach((cell, i) => {
                rowData[headers[i] || `col_${i}`] = cell.innerText.trim();
            });
            return rowData;
        });
    }''', table_selector)
