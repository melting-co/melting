"""Page content extraction utilities."""

from typing import Any, Dict, List, Optional

from patchright.async_api import Page

from src.logging_config import service_logger


async def extract_page_content(
    page: Page,
    include_html: bool = False,
    include_links: bool = True,
    max_text_length: Optional[int] = None
) -> Dict[str, Any]:
    """Extract structured content from page."""
    service_logger.debug(f"Extracting content from: {page.url}")

    url = page.url
    title = await page.title()
    text = await page.inner_text('body')

    if max_text_length and len(text) > max_text_length:
        text = text[:max_text_length] + "... [truncated]"

    result = {
        "url": url,
        "title": title,
        "text": text
    }

    if include_html:
        result["html"] = await page.content()

    if include_links:
        links = await page.evaluate('''() => {
            return Array.from(document.links).map(link => ({
                text: link.innerText.trim(),
                href: link.href
            })).filter(link => link.text && link.href);
        }''')
        result["links"] = links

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

    link_count = len(result['links']) if 'links' in result else 0
    service_logger.info(f"Extracted {len(text)} chars, {link_count} links")
    return result


async def extract_table_data(page: Page, table_selector: str = "table") -> List[Dict[str, str]]:
    """Extract structured data from HTML table."""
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
