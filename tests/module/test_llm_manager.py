"""Module tests for LLM Manager and related components."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.llm.llm_manager import (
    LLMManager,
    LLMMessage,
    LLMResponse,
    calculate_cost_cents,
    convert_langchain_to_llm_messages,
    convert_llm_to_langchain_response,
    convert_tools_to_openai_format,
)
from melting.core.exceptions import ValidationException, SystemOperationException


# =============================================================================
# Pricing Tests
# =============================================================================


def test_calculate_cost_cents_gpt4o():
    """Test cost calculation for gpt-4o model."""
    # gpt-4o: $2.50/1M input, $10.00/1M output
    cost = calculate_cost_cents("gpt-4o", input_tokens=1000, output_tokens=500)

    # Expected: (1000/1M * 2.50 * 100) + (500/1M * 10.00 * 100) = 0.25 + 0.50 = 0.75 cents
    assert cost == pytest.approx(0.75, rel=0.01)


def test_calculate_cost_cents_gpt4o_mini():
    """Test cost calculation for gpt-4o-mini model."""
    # gpt-4o-mini: $0.15/1M input, $0.60/1M output
    cost = calculate_cost_cents("gpt-4o-mini", input_tokens=10000, output_tokens=5000)

    # Expected: (10000/1M * 0.15 * 100) + (5000/1M * 0.60 * 100) = 0.15 + 0.30 = 0.45 cents
    assert cost == pytest.approx(0.45, rel=0.01)


def test_calculate_cost_cents_model_version_suffix():
    """Test cost calculation handles model version suffixes (e.g., gpt-4o-2024-08-06)."""
    cost = calculate_cost_cents("gpt-4o-2024-08-06", input_tokens=1000, output_tokens=500)

    # Should match gpt-4o pricing (0.75 cents)
    assert cost == pytest.approx(0.75, rel=0.01)


def test_calculate_cost_cents_unknown_model():
    """Test cost calculation returns 0 for unknown models."""
    with patch("melting.core.llm.llm_manager.app_logger") as mock_logger:
        cost = calculate_cost_cents("unknown-model", input_tokens=1000, output_tokens=500)

        assert cost == 0.0
        mock_logger.warning.assert_called_once()


def test_calculate_cost_cents_zero_tokens():
    """Test cost calculation with zero tokens."""
    cost = calculate_cost_cents("gpt-4o", input_tokens=0, output_tokens=0)
    assert cost == 0.0


# =============================================================================
# LLMMessage Tests
# =============================================================================


def test_llm_message_basic():
    """Test basic LLMMessage creation."""
    msg = LLMMessage(role="user", content="Hello")

    assert msg.role == "user"
    assert msg.content == "Hello"
    assert msg.name is None
    assert msg.tool_calls is None
    assert msg.tool_call_id is None


def test_llm_message_with_tool_calls():
    """Test LLMMessage with tool calls."""
    tool_calls = [
        {
            "id": "call_123",
            "type": "function",
            "function": {"name": "search", "arguments": '{"query": "test"}'},
        }
    ]
    msg = LLMMessage(role="assistant", content="", tool_calls=tool_calls)

    assert msg.tool_calls == tool_calls


def test_llm_message_tool_response():
    """Test LLMMessage for tool responses."""
    msg = LLMMessage(
        role="tool", content='{"result": "found"}', tool_call_id="call_123", name="search"
    )

    assert msg.role == "tool"
    assert msg.tool_call_id == "call_123"
    assert msg.name == "search"


# =============================================================================
# LLMResponse Tests
# =============================================================================


def test_llm_response():
    """Test LLMResponse creation."""
    response = LLMResponse(
        message=LLMMessage(role="assistant", content="Hello!"),
        usage={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        model="gpt-4o",
        finish_reason="stop",
        cost_cents=0.001,
    )

    assert response.message.content == "Hello!"
    assert response.usage["total_tokens"] == 15
    assert response.model == "gpt-4o"
    assert response.finish_reason == "stop"


# =============================================================================
# LLMManager Tests
# =============================================================================


@pytest.mark.asyncio
async def test_llm_manager_chat_calls_provider():
    """Test that chat() calls the provider correctly."""
    mock_provider = MagicMock()
    mock_provider.chat_completion = AsyncMock(
        return_value=LLMResponse(
            message=LLMMessage(role="assistant", content="Hello!"),
            usage={"input_tokens": 50, "output_tokens": 100, "total_tokens": 150},
            model="gpt-4o",
            finish_reason="stop",
            cost_cents=0.01,
        )
    )

    with patch("melting.core.llm.llm_manager.llm_usage_tracker") as mock_tracker:
        mock_tracker.check_quota_available = AsyncMock(return_value=True)
        mock_tracker.track_usage = AsyncMock()

        manager = LLMManager(provider=mock_provider)
        response = await manager.chat(
            user_id="test-user",
            messages=[LLMMessage(role="user", content="Hi")],
            model="gpt-4o",
            context_label="TEST",
        )

        assert response.message.content == "Hello!"
        mock_provider.chat_completion.assert_called_once()


@pytest.mark.asyncio
async def test_llm_manager_chat_enforces_quota():
    """Test that chat() checks quota before making API call."""
    mock_provider = MagicMock()

    with patch("melting.core.llm.llm_manager.llm_usage_tracker") as mock_tracker:
        mock_tracker.check_quota_available = AsyncMock(
            side_effect=ValidationException("Quota exceeded")
        )

        manager = LLMManager(provider=mock_provider)

        with pytest.raises(ValidationException, match="Quota exceeded"):
            await manager.chat(
                user_id="test-user",
                messages=[LLMMessage(role="user", content="Hi")],
            )

        # Provider should NOT be called if quota check fails
        mock_provider.chat_completion.assert_not_called()


@pytest.mark.asyncio
async def test_llm_manager_chat_tracks_actual_usage():
    """Test that chat() tracks actual tokens, not estimated."""
    mock_provider = MagicMock()
    mock_provider.chat_completion = AsyncMock(
        return_value=LLMResponse(
            message=LLMMessage(role="assistant", content="Response"),
            usage={"input_tokens": 50, "output_tokens": 100, "total_tokens": 150},
            model="gpt-4o",
            finish_reason="stop",
            cost_cents=0.075,
        )
    )

    with patch("melting.core.llm.llm_manager.llm_usage_tracker") as mock_tracker:
        mock_tracker.check_quota_available = AsyncMock(return_value=True)
        mock_tracker.track_usage = AsyncMock()

        manager = LLMManager(provider=mock_provider)
        await manager.chat(
            user_id="test-user",
            messages=[LLMMessage(role="user", content="Hi")],
            estimated_tokens=1000,  # Estimate is 1000
            context_label="TEST",
        )

        # Should track actual usage (150), not estimated (1000)
        mock_tracker.track_usage.assert_called_once()
        call_kwargs = mock_tracker.track_usage.call_args.kwargs
        assert call_kwargs["units_used"] == 150


@pytest.mark.asyncio
async def test_llm_manager_structured_returns_parsed_result():
    """Test that structured() returns the parsed Pydantic model."""
    from pydantic import BaseModel

    class TestResult(BaseModel):
        name: str
        count: int

    mock_provider = MagicMock()
    mock_provider.structured_output = AsyncMock(
        return_value=(
            TestResult(name="test", count=42),
            {"input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
        )
    )

    with patch("melting.core.llm.llm_manager.llm_usage_tracker") as mock_tracker:
        mock_tracker.check_quota_available = AsyncMock(return_value=True)
        mock_tracker.track_usage = AsyncMock()

        manager = LLMManager(provider=mock_provider)
        result = await manager.structured(
            user_id="test-user",
            messages=[LLMMessage(role="user", content="Extract data")],
            response_format=TestResult,
            context_label="EXTRACTION",
        )

        assert isinstance(result, TestResult)
        assert result.name == "test"
        assert result.count == 42


@pytest.mark.asyncio
async def test_llm_manager_rate_limiting():
    """Test that chat() applies per-user rate limiting."""
    mock_provider = MagicMock()
    mock_provider.chat_completion = AsyncMock(
        return_value=LLMResponse(
            message=LLMMessage(role="assistant", content="OK"),
            usage={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
            model="gpt-4o",
            finish_reason="stop",
            cost_cents=0.001,
        )
    )

    mock_rate_limiter = MagicMock()
    mock_rate_limiter.acquire_for_user = AsyncMock()

    with patch("melting.core.llm.llm_manager.llm_usage_tracker") as mock_tracker:
        mock_tracker.check_quota_available = AsyncMock(return_value=True)
        mock_tracker.track_usage = AsyncMock()

        manager = LLMManager(provider=mock_provider, rate_limiter=mock_rate_limiter)
        await manager.chat(
            user_id="test-user",
            messages=[LLMMessage(role="user", content="Hi")],
        )

        # Rate limiter should be called with user_id
        mock_rate_limiter.acquire_for_user.assert_called_once_with("test-user")


# =============================================================================
# LangChain Conversion Tests
# =============================================================================


def test_convert_langchain_to_llm_messages_basic():
    """Test converting basic LangChain messages."""
    from langchain_core.messages import HumanMessage, SystemMessage

    langchain_messages = [
        SystemMessage(content="You are helpful"),
        HumanMessage(content="Hello"),
    ]

    llm_messages = convert_langchain_to_llm_messages(langchain_messages)

    assert len(llm_messages) == 2
    assert llm_messages[0].role == "system"
    assert llm_messages[0].content == "You are helpful"
    assert llm_messages[1].role == "user"
    assert llm_messages[1].content == "Hello"


def test_convert_langchain_ai_message_with_tool_calls():
    """Test converting AIMessage with tool_calls."""
    from langchain_core.messages import AIMessage

    ai_msg = AIMessage(
        content="",
        tool_calls=[{"id": "call_123", "name": "search", "args": {"query": "test"}}],
    )

    llm_messages = convert_langchain_to_llm_messages([ai_msg])

    assert llm_messages[0].role == "assistant"
    assert llm_messages[0].tool_calls is not None
    assert llm_messages[0].tool_calls[0]["id"] == "call_123"
    assert llm_messages[0].tool_calls[0]["function"]["name"] == "search"


def test_convert_langchain_tool_message():
    """Test converting ToolMessage."""
    from langchain_core.messages import ToolMessage

    tool_msg = ToolMessage(
        content='{"result": "found"}', tool_call_id="call_123", name="search"
    )

    llm_messages = convert_langchain_to_llm_messages([tool_msg])

    assert llm_messages[0].role == "tool"
    assert llm_messages[0].tool_call_id == "call_123"
    assert llm_messages[0].name == "search"


def test_convert_langchain_unknown_message_type_raises():
    """Test that unknown message types raise an exception."""

    class UnknownMessage:
        content = "test"

    with pytest.raises(SystemOperationException, match="Unknown message type"):
        convert_langchain_to_llm_messages([UnknownMessage()])


def test_convert_llm_to_langchain_response_basic():
    """Test converting LLMResponse to LangChain AIMessage."""
    response = LLMResponse(
        message=LLMMessage(role="assistant", content="Hello!"),
        usage={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        model="gpt-4o",
        finish_reason="stop",
        cost_cents=0.001,
    )

    ai_message = convert_llm_to_langchain_response(response)

    assert ai_message.content == "Hello!"
    assert ai_message.response_metadata["model"] == "gpt-4o"
    assert ai_message.response_metadata["finish_reason"] == "stop"


def test_convert_llm_to_langchain_response_with_tool_calls():
    """Test converting LLMResponse with tool_calls to LangChain AIMessage."""
    response = LLMResponse(
        message=LLMMessage(
            role="assistant",
            content="",
            tool_calls=[
                {
                    "id": "call_123",
                    "type": "function",
                    "function": {"name": "search", "arguments": '{"query": "test"}'},
                }
            ],
        ),
        usage={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        model="gpt-4o",
        finish_reason="tool_calls",
        cost_cents=0.001,
    )

    ai_message = convert_llm_to_langchain_response(response)

    assert len(ai_message.tool_calls) == 1
    assert ai_message.tool_calls[0]["id"] == "call_123"
    assert ai_message.tool_calls[0]["name"] == "search"
    assert ai_message.tool_calls[0]["args"] == {"query": "test"}


# =============================================================================
# Tool Conversion Tests
# =============================================================================


def test_convert_tools_to_openai_format_from_dict():
    """Test that dict tools pass through unchanged."""
    tool_dict = {
        "type": "function",
        "function": {
            "name": "search",
            "description": "Search for items",
            "parameters": {"type": "object", "properties": {}},
        },
    }

    result = convert_tools_to_openai_format([tool_dict])

    assert result == [tool_dict]


def test_convert_tools_to_openai_format_unknown_type_raises():
    """Test that unknown tool types raise an exception."""

    class UnknownTool:
        pass

    with pytest.raises(SystemOperationException, match="Unknown tool type"):
        convert_tools_to_openai_format([UnknownTool()])
