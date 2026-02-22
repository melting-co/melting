"""Tests for llm/job_parser.py — verifies config-based API key usage."""

import inspect
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from jobs.models import ExtractedJob


class TestExtractJobsUsesConfigApiKey:
    """Verify that extract_jobs_from_page_content uses config.OPENAI_API_KEY, not os.getenv."""

    @pytest.mark.asyncio
    async def test_passes_config_api_key_to_openai_client(self):
        """AsyncOpenAI must be instantiated with config.OPENAI_API_KEY."""
        fake_key = "sk-test-config-key-12345"

        # Mock the parsed response from OpenAI
        mock_parsed = MagicMock()
        mock_parsed.jobs = []

        mock_message = MagicMock()
        mock_message.parsed = mock_parsed
        mock_message.refusal = None

        mock_choice = MagicMock()
        mock_choice.message = mock_message

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]

        mock_parse = AsyncMock(return_value=mock_response)

        mock_client_instance = MagicMock()
        mock_client_instance.beta.chat.completions.parse = mock_parse

        with (
            patch("llm.job_parser.config") as mock_config,
            patch("llm.job_parser.AsyncOpenAI", return_value=mock_client_instance) as mock_openai_cls,
        ):
            mock_config.OPENAI_API_KEY = fake_key

            from llm.job_parser import extract_jobs_from_page_content

            page_content = {
                "url": "https://example.com/careers",
                "text": "Software Engineer - Apply now",
                "links": [],
            }

            await extract_jobs_from_page_content(
                page_content=page_content,
                base_url="https://example.com",
                company_name="TestCo",
            )

            # Verify AsyncOpenAI was created with the config key
            mock_openai_cls.assert_called_once_with(api_key=fake_key)

    def test_source_does_not_use_os_getenv_for_api_key(self):
        """Ensure the module source doesn't use os.getenv('OPENAI_API_KEY')."""
        from llm import job_parser

        source = inspect.getsource(job_parser)
        assert 'os.getenv("OPENAI_API_KEY")' not in source, \
            "job_parser.py should use config.OPENAI_API_KEY, not os.getenv"
        assert "os.getenv('OPENAI_API_KEY')" not in source, \
            "job_parser.py should use config.OPENAI_API_KEY, not os.getenv"


class TestExtractJobsReturnsModels:
    """Verify that extraction returns proper ExtractedJob models."""

    @pytest.mark.asyncio
    async def test_returns_extracted_job_list(self):
        """Extracted jobs should be returned as ExtractedJob instances."""
        mock_job = MagicMock()
        mock_job.title = "Software Engineer"
        mock_job.application_url = "https://example.com/apply/123"
        mock_job.location = "San Francisco"
        mock_job.department = "Engineering"
        mock_job.employment_type = "Full-time"
        mock_job.remote_status = "Remote"

        mock_parsed = MagicMock()
        mock_parsed.jobs = [mock_job]

        mock_message = MagicMock()
        mock_message.parsed = mock_parsed
        mock_message.refusal = None

        mock_choice = MagicMock()
        mock_choice.message = mock_message

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]

        mock_parse = AsyncMock(return_value=mock_response)

        mock_client_instance = MagicMock()
        mock_client_instance.beta.chat.completions.parse = mock_parse

        with (
            patch("llm.job_parser.config") as mock_config,
            patch("llm.job_parser.AsyncOpenAI", return_value=mock_client_instance),
        ):
            mock_config.OPENAI_API_KEY = "sk-test"

            from llm.job_parser import extract_jobs_from_page_content

            page_content = {
                "url": "https://example.com/careers",
                "text": "Software Engineer - San Francisco",
                "links": [{"text": "Apply", "href": "https://example.com/apply/123"}],
            }

            result = await extract_jobs_from_page_content(
                page_content=page_content,
                base_url="https://example.com",
                company_name="TestCo",
            )

            assert len(result) == 1
            assert isinstance(result[0], ExtractedJob)
            assert result[0].title == "Software Engineer"
            assert result[0].application_url == "https://example.com/apply/123"
