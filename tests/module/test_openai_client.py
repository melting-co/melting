"""Module tests for OpenAI Client"""
import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from melting.connectors.openai_client import openai_client
from melting.core.exceptions import SystemOperationException


@pytest.mark.asyncio
async def test_infer_domain_success():
    """Test successful domain inference"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "stripe.com"
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        result = await openai_client.infer_domain("Stripe")

        assert result == "stripe.com"


@pytest.mark.asyncio
async def test_infer_domain_normalizes_case():
    """Test that domain is normalized to lowercase"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "   STRIPE.COM   "  # Uppercase with whitespace
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        result = await openai_client.infer_domain("Stripe")

        assert result == "stripe.com"  # Should be lowercase and trimmed


@pytest.mark.asyncio
async def test_infer_domain_invalid_response_no_dot():
    """Test handling invalid domain (no dot)"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "stripe"  # Invalid - no TLD
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        result = await openai_client.infer_domain("Stripe")

        assert result is None  # Should return None for invalid domain


@pytest.mark.asyncio
async def test_infer_domain_invalid_response_with_spaces():
    """Test handling invalid domain (contains spaces)"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "stripe .com"  # Invalid - has space
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        result = await openai_client.infer_domain("Stripe")

        assert result is None  # Should return None for invalid domain


@pytest.mark.asyncio
async def test_infer_domain_too_long():
    """Test handling invalid domain (too long)"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "a" * 101  # > 100 characters
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        result = await openai_client.infer_domain("Stripe")

        assert result is None  # Should return None for invalid domain


@pytest.mark.asyncio
async def test_infer_domain_api_error():
    """Test handling OpenAI API errors"""
    with patch.object(
        openai_client.client.chat.completions,
        "create",
        new=AsyncMock(side_effect=Exception("API Error"))
    ):
        with pytest.raises(SystemOperationException) as exc_info:
            await openai_client.infer_domain("Stripe")

        assert "failed" in str(exc_info.value).lower()


@pytest.mark.asyncio
async def test_infer_domain_complex_company_name():
    """Test inference for company with complex name"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "anthropic.com"
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        result = await openai_client.infer_domain("Anthropic PBC")

        assert result == "anthropic.com"


@pytest.mark.asyncio
async def test_infer_domain_uses_correct_model():
    """Test that the correct model is used"""
    mock_create = AsyncMock()
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "test.com"
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]
    mock_create.return_value = mock_response

    with patch.object(openai_client.client.chat.completions, "create", new=mock_create):
        await openai_client.infer_domain("Test Company")

        # Verify the model parameter
        call_kwargs = mock_create.call_args.kwargs
        assert call_kwargs["model"] == "gpt-4o-search-preview"
        assert "web_search_options" in call_kwargs
        assert call_kwargs["web_search_options"] == {}  # Empty dict (not {enabled: true})
        assert call_kwargs["max_tokens"] == 20


# =============================================================================
# LLM Usage Tracking Tests
# =============================================================================

@pytest.mark.asyncio
async def test_infer_domain_tracks_usage():
    """Test that infer_domain tracks LLM token usage"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "stripe.com"
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]
    mock_response.usage = MagicMock()
    mock_response.usage.total_tokens = 150
    mock_response.usage.prompt_tokens = 100
    mock_response.usage.completion_tokens = 50

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        with patch('melting.connectors.openai_client.get_current_user_id', return_value="test-user-123"):
            with patch('melting.connectors.openai_client.llm_usage_tracker') as mock_tracker:
                mock_tracker.track_usage = AsyncMock()

                result = await openai_client.infer_domain("Stripe")

                assert result == "stripe.com"

                # Allow fire-and-forget task to complete
                await asyncio.sleep(0.01)

                # Verify tracking was called
                mock_tracker.track_usage.assert_called_once()
                call_kwargs = mock_tracker.track_usage.call_args.kwargs
                assert call_kwargs["operation_type"] == "infer_domain"
                assert call_kwargs["units_used"] == 150
                assert call_kwargs["user_id"] == "test-user-123"
                assert call_kwargs["resource_type"] == "company"
                assert call_kwargs["metadata"]["model"] == "gpt-4o-search-preview"
                assert call_kwargs["metadata"]["prompt_tokens"] == 100
                assert call_kwargs["metadata"]["completion_tokens"] == 50


@pytest.mark.asyncio
async def test_infer_domain_skips_tracking_without_user():
    """Test that tracking is skipped when no user context"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "stripe.com"
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]
    mock_response.usage = MagicMock()
    mock_response.usage.total_tokens = 150

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        with patch('melting.connectors.openai_client.get_current_user_id', return_value=None):
            with patch('melting.connectors.openai_client.llm_usage_tracker') as mock_tracker:
                mock_tracker.track_usage = AsyncMock()

                result = await openai_client.infer_domain("Stripe")

                assert result == "stripe.com"

                # Allow any potential tasks to complete
                await asyncio.sleep(0.01)

                # Tracking should NOT be called when no user
                mock_tracker.track_usage.assert_not_called()


@pytest.mark.asyncio
async def test_discover_job_boards_tracks_usage():
    """Test that discover_job_boards tracks LLM token usage"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "greenhouse: https://job-boards.greenhouse.io/stripe\nlever: none\nashby: none\ncareers: none"
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]
    mock_response.usage = MagicMock()
    mock_response.usage.total_tokens = 300
    mock_response.usage.prompt_tokens = 200
    mock_response.usage.completion_tokens = 100

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        with patch('melting.connectors.openai_client.get_current_user_id', return_value="test-user-456"):
            with patch('melting.connectors.openai_client.llm_usage_tracker') as mock_tracker:
                mock_tracker.track_usage = AsyncMock()

                result = await openai_client.discover_job_boards("Stripe")

                assert result["greenhouse_url"] == "https://job-boards.greenhouse.io/stripe"

                # Allow fire-and-forget task to complete
                await asyncio.sleep(0.01)

                # Verify tracking was called
                mock_tracker.track_usage.assert_called_once()
                call_kwargs = mock_tracker.track_usage.call_args.kwargs
                assert call_kwargs["operation_type"] == "discover_job_boards"
                assert call_kwargs["units_used"] == 300
                assert call_kwargs["user_id"] == "test-user-456"
                assert call_kwargs["metadata"]["company_name"] == "Stripe"


@pytest.mark.asyncio
async def test_extract_jobs_tracks_usage():
    """Test that extract_jobs_from_career_page tracks LLM token usage"""
    mock_response = MagicMock()
    mock_choice = MagicMock()
    mock_message = MagicMock()
    mock_message.content = '{"jobs": [{"title": "Engineer", "location": "Remote"}]}'
    mock_choice.message = mock_message
    mock_response.choices = [mock_choice]
    mock_response.usage = MagicMock()
    mock_response.usage.total_tokens = 500
    mock_response.usage.prompt_tokens = 400
    mock_response.usage.completion_tokens = 100

    with patch.object(openai_client.client.chat.completions, "create", new=AsyncMock(return_value=mock_response)):
        with patch('melting.connectors.openai_client.get_current_user_id', return_value="test-user-789"):
            with patch('melting.connectors.openai_client.llm_usage_tracker') as mock_tracker:
                mock_tracker.track_usage = AsyncMock()

                result = await openai_client.extract_jobs_from_career_page(
                    career_url="https://stripe.com/careers",
                    company_name="Stripe"
                )

                assert len(result) == 1
                assert result[0]["title"] == "Engineer"

                # Allow fire-and-forget task to complete
                await asyncio.sleep(0.01)

                # Verify tracking was called
                mock_tracker.track_usage.assert_called_once()
                call_kwargs = mock_tracker.track_usage.call_args.kwargs
                assert call_kwargs["operation_type"] == "extract_jobs_from_career_page"
                assert call_kwargs["units_used"] == 500
                assert call_kwargs["user_id"] == "test-user-789"
                assert call_kwargs["metadata"]["career_url"] == "https://stripe.com/careers"
                assert call_kwargs["metadata"]["company_name"] == "Stripe"
