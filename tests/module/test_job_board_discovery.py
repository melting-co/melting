"""
Module tests for job board discovery utility.

Tests pattern matching logic without making real HTTP calls.
"""
import pytest
from melting.core.discovery.job_board_discovery import _generate_company_slugs


class TestSlugGeneration:
    """Test company name to slug conversion"""

    def test_simple_company_name(self):
        """Test simple single-word company name"""
        slugs = _generate_company_slugs("Anthropic")
        assert "anthropic" in slugs

    def test_camelcase_company_name(self):
        """Test CamelCase company name"""
        slugs = _generate_company_slugs("CircleSo")
        assert "circleso" in slugs
        assert "circle-so" in slugs

    def test_multi_word_company_name(self):
        """Test multi-word company name with space"""
        slugs = _generate_company_slugs("Lila Sciences")
        assert "lilasciences" in slugs
        assert "lila-sciences" in slugs
        assert "lila" in slugs

    def test_company_with_special_chars(self):
        """Test company name with special characters"""
        slugs = _generate_company_slugs("Company & Co.")
        # Should remove special chars
        assert all(slug.replace("-", "").isalnum() for slug in slugs)

    def test_openai_pattern(self):
        """Test specific pattern for OpenAI"""
        slugs = _generate_company_slugs("OpenAI")
        assert "openai" in slugs
        assert "open-ai" in slugs

    def test_slug_uniqueness(self):
        """Test that slugs are unique"""
        slugs = _generate_company_slugs("Test Company")
        assert len(slugs) == len(set(slugs))  # No duplicates
