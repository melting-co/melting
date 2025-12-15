import pytest
from unittest.mock import AsyncMock
from melting.scrapers.infrastructure.page_extractor import extract_page_content, extract_table_data


class TestPageExtractor:
    """Unit tests for page content extraction"""

    @pytest.mark.asyncio
    async def test_extract_page_content_basic(self):
        """Test basic page content extraction"""
        # Mock page
        page = AsyncMock()
        page.url = "https://example.com"
        page.title = AsyncMock(return_value="Test Page")
        page.inner_text = AsyncMock(return_value="Test content here")
        page.evaluate = AsyncMock(side_effect=[
            # First call for links
            [{"text": "Link 1", "href": "https://example.com/1"}],
            # Second call for metadata
            {
                "content_length": 17,
                "has_forms": False,
                "has_tables": False,
                "link_count": 1,
                "image_count": 0
            }
        ])

        content = await extract_page_content(page)

        assert content["url"] == "https://example.com"
        assert content["title"] == "Test Page"
        assert content["text"] == "Test content here"
        assert len(content["links"]) == 1
        assert content["links"][0]["text"] == "Link 1"
        assert content["metadata"]["content_length"] == 17
        assert content["metadata"]["has_forms"] is False

    @pytest.mark.asyncio
    async def test_extract_page_content_with_html(self):
        """Test page content extraction with HTML included"""
        page = AsyncMock()
        page.url = "https://example.com"
        page.title = AsyncMock(return_value="Test Page")
        page.inner_text = AsyncMock(return_value="Test content")
        page.content = AsyncMock(return_value="<html><body>Test content</body></html>")
        page.evaluate = AsyncMock(side_effect=[
            [],  # links
            {"content_length": 12, "has_forms": False, "has_tables": False, "link_count": 0, "image_count": 0}
        ])

        content = await extract_page_content(page, include_html=True)

        assert "html" in content
        assert content["html"] == "<html><body>Test content</body></html>"

    @pytest.mark.asyncio
    async def test_extract_page_content_without_links(self):
        """Test page content extraction without links"""
        page = AsyncMock()
        page.url = "https://example.com"
        page.title = AsyncMock(return_value="Test Page")
        page.inner_text = AsyncMock(return_value="Test content")
        page.evaluate = AsyncMock(return_value={
            "content_length": 12,
            "has_forms": False,
            "has_tables": False,
            "link_count": 0,
            "image_count": 0
        })

        content = await extract_page_content(page, include_links=False)

        assert "links" not in content
        assert "metadata" in content

    @pytest.mark.asyncio
    async def test_extract_page_content_truncation(self):
        """Test text truncation for LLM token limits"""
        long_text = "A" * 1000
        page = AsyncMock()
        page.url = "https://example.com"
        page.title = AsyncMock(return_value="Test Page")
        page.inner_text = AsyncMock(return_value=long_text)
        page.evaluate = AsyncMock(side_effect=[
            [],  # links
            {"content_length": 1000, "has_forms": False, "has_tables": False, "link_count": 0, "image_count": 0}
        ])

        content = await extract_page_content(page, max_text_length=100)

        assert len(content["text"]) == 115  # 100 chars + "... [truncated]" (15 chars)
        assert content["text"].endswith("... [truncated]")

    @pytest.mark.asyncio
    async def test_extract_table_data(self):
        """Test table data extraction"""
        page = AsyncMock()
        page.evaluate = AsyncMock(return_value=[
            {"Name": "John Doe", "Age": "30", "City": "NYC"},
            {"Name": "Jane Smith", "Age": "25", "City": "LA"}
        ])

        result = await extract_table_data(page, "table.data")

        assert len(result) == 2
        assert result[0]["Name"] == "John Doe"
        assert result[1]["City"] == "LA"
        page.evaluate.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_table_data_no_table(self):
        """Test table extraction when table doesn't exist"""
        page = AsyncMock()
        page.evaluate = AsyncMock(return_value=[])

        result = await extract_table_data(page, "table.missing")

        assert result == []
