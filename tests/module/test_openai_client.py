"""Module tests for OpenAI Client"""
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
