"""Tests for culture scraping pipeline."""

from unittest.mock import AsyncMock, patch

import pytest

from src.culture.models import CultureScrapeResult, ScrapedPage


class TestScrapedPage:
    def test_valid_page(self):
        page = ScrapedPage(
            source="careers_page",
            url="https://test.com/careers",
            content="We are hiring engineers.",
        )
        assert page.source == "careers_page"
        assert page.url == "https://test.com/careers"
        assert page.content == "We are hiring engineers."


class TestCultureScrapeResult:
    def test_valid_result(self):
        result = CultureScrapeResult(
            pages=[
                ScrapedPage(
                    source="careers_page",
                    url="https://test.com/careers",
                    content="Careers content here.",
                ),
                ScrapedPage(
                    source="about_page",
                    url="https://test.com/about",
                    content="About content here.",
                ),
            ],
            pages_scraped=2,
        )
        assert len(result.pages) == 2
        assert result.pages_scraped == 2

    def test_empty_pages(self):
        result = CultureScrapeResult(pages=[], pages_scraped=0)
        assert result.pages == []
        assert result.pages_scraped == 0


class TestAnalyzer:
    @pytest.mark.asyncio
    async def test_analyze_raises_when_no_pages(self):
        from src.culture.analyzer import analyze_company_culture

        with patch(
            "src.culture.analyzer._scrape_company_pages", new_callable=AsyncMock
        ) as mock_scrape:
            mock_scrape.return_value = ([], [], [])

            with pytest.raises(ValueError, match="No public pages found"):
                await analyze_company_culture("Test", "https://test.com")

    @pytest.mark.asyncio
    async def test_analyze_returns_raw_content_structure(self):
        from src.culture.analyzer import analyze_company_culture

        with patch(
            "src.culture.analyzer._scrape_company_pages", new_callable=AsyncMock
        ) as mock_scrape:
            mock_scrape.return_value = (
                [
                    "=== CAREERS PAGE ===\nCareers content here.",
                    "=== ABOUT PAGE ===\nAbout content here.",
                ],
                ["careers_page", "about_page"],
                ["https://test.com/careers", "https://test.com/about"],
            )

            result = await analyze_company_culture("Test Corp", "https://test.com")

            assert "pages" in result
            assert "pages_scraped" in result
            assert result["pages_scraped"] == 2
            assert len(result["pages"]) == 2

            assert result["pages"][0]["source"] == "careers_page"
            assert result["pages"][0]["url"] == "https://test.com/careers"
            assert result["pages"][0]["content"] == "Careers content here."

            assert result["pages"][1]["source"] == "about_page"
            assert result["pages"][1]["url"] == "https://test.com/about"
            assert result["pages"][1]["content"] == "About content here."

    @pytest.mark.asyncio
    async def test_analyze_strips_page_prefix(self):
        from src.culture.analyzer import analyze_company_culture

        with patch(
            "src.culture.analyzer._scrape_company_pages", new_callable=AsyncMock
        ) as mock_scrape:
            mock_scrape.return_value = (
                ["=== CULTURE PAGE ===\nOur values are important."],
                ["culture_page"],
                ["https://test.com/culture"],
            )

            result = await analyze_company_culture("Test", "https://test.com")

            # The "=== CULTURE PAGE ===" prefix should be stripped
            assert result["pages"][0]["content"] == "Our values are important."

    @pytest.mark.asyncio
    async def test_analyze_single_page(self):
        from src.culture.analyzer import analyze_company_culture

        with patch(
            "src.culture.analyzer._scrape_company_pages", new_callable=AsyncMock
        ) as mock_scrape:
            mock_scrape.return_value = (
                ["=== ABOUT PAGE ===\nWe build things."],
                ["about_page"],
                ["https://test.com/about"],
            )

            result = await analyze_company_culture("Test", "https://test.com")

            assert result["pages_scraped"] == 1
            assert len(result["pages"]) == 1
            assert result["pages"][0]["source"] == "about_page"
