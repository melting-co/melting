"""Tests for research report validation."""

import pytest

from melting.mcp_server.validation.validators import validate_research_report
from melting.mcp_server.validation.limits import MAX_REPORT_SIZE_BYTES


class TestValidateResearchReport:
    """Tests for validate_research_report function."""

    def test_valid_report_minimal(self):
        """Valid report with only required field."""
        report = {"executive_summary": "This is a test company."}
        is_valid, errors = validate_research_report(report)
        assert is_valid
        assert errors == []

    def test_valid_report_full(self):
        """Valid report with all fields."""
        report = {
            "executive_summary": "This is a comprehensive test company report.",
            "key_facts": {
                "founded": "2020",
                "headquarters": "San Francisco, CA",
                "employees": "100-500",
            },
            "leadership": "CEO: Jane Doe, CTO: John Smith",
            "products_technology": "SaaS platform for analytics",
            "funding_investors": "Series A: $10M from Acme Ventures",
            "customers_use_cases": "Enterprise clients in fintech",
            "market_competition": "Competes with BigCorp and SmallStartup",
            "culture": "Remote-first, engineering-focused",
            "strategic_outlook": "Expanding into APAC markets",
            "sources": ["https://example.com/1", "https://example.com/2"],
        }
        is_valid, errors = validate_research_report(report)
        assert is_valid
        assert errors == []

    def test_missing_required_field(self):
        """Report missing executive_summary fails validation."""
        report = {"key_facts": {"founded": "2020"}}
        is_valid, errors = validate_research_report(report)
        assert not is_valid
        assert "Missing required field: executive_summary" in errors

    def test_empty_required_field(self):
        """Report with empty executive_summary fails validation."""
        report = {"executive_summary": ""}
        is_valid, errors = validate_research_report(report)
        assert not is_valid
        assert "Required field is empty: executive_summary" in errors

    def test_wrong_type_executive_summary(self):
        """executive_summary must be a string."""
        report = {"executive_summary": ["This", "is", "a", "list"]}
        is_valid, errors = validate_research_report(report)
        assert not is_valid
        assert "executive_summary must be a str" in errors

    def test_wrong_type_sources(self):
        """sources must be a list."""
        report = {
            "executive_summary": "Valid summary",
            "sources": "https://example.com",
        }
        is_valid, errors = validate_research_report(report)
        assert not is_valid
        assert "sources must be a list" in errors

    def test_wrong_type_key_facts(self):
        """key_facts must be a dict."""
        report = {
            "executive_summary": "Valid summary",
            "key_facts": "Founded in 2020",
        }
        is_valid, errors = validate_research_report(report)
        assert not is_valid
        assert "key_facts must be a dict" in errors

    def test_none_optional_fields_allowed(self):
        """None values for optional fields are allowed."""
        report = {
            "executive_summary": "Valid summary",
            "sources": None,
            "key_facts": None,
        }
        is_valid, errors = validate_research_report(report)
        assert is_valid
        assert errors == []

    def test_size_limit_exceeded(self):
        """Report exceeding size limit fails validation."""
        # Create a report larger than 100KB
        large_text = "x" * (MAX_REPORT_SIZE_BYTES + 1000)
        report = {"executive_summary": large_text}
        is_valid, errors = validate_research_report(report)
        assert not is_valid
        assert any("exceeds maximum size" in e for e in errors)

    def test_multiple_errors(self):
        """Multiple validation errors are all reported."""
        report = {
            "key_facts": "wrong type",  # Should be dict
            "sources": "wrong type",  # Should be list
        }
        is_valid, errors = validate_research_report(report)
        assert not is_valid
        assert len(errors) >= 3  # Missing executive_summary + 2 type errors
