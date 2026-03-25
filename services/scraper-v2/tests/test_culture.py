"""Tests for culture analysis pipeline."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.culture.models import CultureReviewResult
from src.culture.prompts import CULTURE_ANALYSIS_PROMPT


class TestCultureReviewResult:
    def test_valid_result(self):
        result = CultureReviewResult(
            vibe_tags=["remote-friendly", "fast-paced"],
            summary="A dynamic tech company.",
            pros=["Great engineering culture"],
            cons=["Fast pace can be intense"],
            confidence_score=0.8,
            sources_used=["careers_page", "about_page"],
            source_urls=["https://test.com/careers", "https://test.com/about"],
        )
        assert len(result.vibe_tags) == 2
        assert result.confidence_score == 0.8

    def test_source_urls_defaults_to_empty(self):
        result = CultureReviewResult(
            vibe_tags=["startup"],
            summary="Test",
            pros=["Good"],
            cons=["Bad"],
            confidence_score=0.5,
            sources_used=["about_page"],
        )
        assert result.source_urls == []


class TestPromptTemplate:
    def test_prompt_has_placeholders(self):
        assert "{company_name}" in CULTURE_ANALYSIS_PROMPT
        assert "{page_contents}" in CULTURE_ANALYSIS_PROMPT

    def test_prompt_formats_correctly(self):
        formatted = CULTURE_ANALYSIS_PROMPT.format(
            company_name="Test Corp",
            page_contents="Some content here",
        )
        assert "Test Corp" in formatted
        assert "Some content here" in formatted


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
    async def test_analyze_returns_valid_result(self):
        from src.culture.analyzer import analyze_company_culture

        mock_review = {
            "vibe_tags": ["innovative"],
            "summary": "Great company.",
            "pros": ["Good culture"],
            "cons": ["Long hours"],
            "confidence_score": 0.9,
        }

        with patch(
            "src.culture.analyzer._scrape_company_pages", new_callable=AsyncMock
        ) as mock_scrape:
            mock_scrape.return_value = (
                ["Page content here"],
                ["careers_page", "about_page"],
                ["https://test.com/careers", "https://test.com/about"],
            )
            with patch(
                "src.culture.analyzer._generate_culture_review",
                new_callable=AsyncMock,
            ) as mock_llm:
                mock_llm.return_value = mock_review

                result = await analyze_company_culture(
                    "Test Corp", "https://test.com"
                )

                assert result["vibe_tags"] == ["innovative"]
                assert result["sources_used"] == ["careers_page", "about_page"]
                # 2 pages = base 0.5, clamped to [0.5, 0.7]
                assert 0.5 <= result["confidence_score"] <= 0.7

    @pytest.mark.asyncio
    async def test_confidence_clamped_to_page_range(self):
        from src.culture.analyzer import analyze_company_culture

        mock_review = {
            "vibe_tags": ["test"],
            "summary": "Test.",
            "pros": ["Good"],
            "cons": ["Bad"],
            "confidence_score": 1.0,  # LLM says 1.0 but only 1 page
        }

        with patch(
            "src.culture.analyzer._scrape_company_pages", new_callable=AsyncMock
        ) as mock_scrape:
            mock_scrape.return_value = (
                ["Content"],
                ["about_page"],
                ["https://test.com/about"],
            )
            with patch(
                "src.culture.analyzer._generate_culture_review",
                new_callable=AsyncMock,
            ) as mock_llm:
                mock_llm.return_value = mock_review

                result = await analyze_company_culture(
                    "Test", "https://test.com"
                )

                # 1 page max is 0.2 + 0.2 = 0.4
                assert result["confidence_score"] <= 0.4
