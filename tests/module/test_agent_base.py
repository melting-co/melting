"""Module tests for agent_base shared functions"""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path

from melting.agents.agent_base import (
    load_system_prompt,
    build_prompt_with_context,
    execute_agent_node,
    generate_welcome_message_sse,
    create_sse_response_generator,
)
from melting.core.exceptions import SystemOperationException


# =============================================================================
# load_system_prompt tests
# =============================================================================

@pytest.mark.asyncio
async def test_load_system_prompt_success(tmp_path):
    """Test loading system prompt from file"""
    # Create a temporary prompts directory and file
    prompts_dir = tmp_path / "prompts"
    prompts_dir.mkdir()
    prompt_file = prompts_dir / "test_prompt.md"
    prompt_file.write_text("You are a helpful assistant.")

    # Create a fake module file path
    fake_module_file = str(tmp_path / "fake_agent.py")

    result = await load_system_prompt("test_prompt.md", fake_module_file)

    assert result == "You are a helpful assistant."


@pytest.mark.asyncio
async def test_load_system_prompt_file_not_found():
    """Test SystemOperationException on missing file"""
    with pytest.raises(SystemOperationException) as exc_info:
        await load_system_prompt("nonexistent_prompt.md", "/fake/path/agent.py")

    assert "Error loading system prompt" in str(exc_info.value)


# =============================================================================
# build_prompt_with_context tests
# =============================================================================

def test_build_prompt_with_context():
    """Test context injection into prompt"""
    base_prompt = "You are a helpful assistant."
    context = {
        "company": {
            "name": "Acme Corp",
            "id": "company-123",
            "industry": "Technology",
            "company_size": "500-1000",
            "location": "San Francisco, CA"
        }
    }

    result = build_prompt_with_context(base_prompt, context)

    assert "You are a helpful assistant." in result
    assert "Acme Corp" in result
    assert "company-123" in result
    assert "Technology" in result
    assert "500-1000" in result
    assert "San Francisco, CA" in result


def test_build_prompt_without_context():
    """Test prompt returned unchanged when no context"""
    base_prompt = "You are a helpful assistant."

    result = build_prompt_with_context(base_prompt, None)

    assert result == base_prompt


def test_build_prompt_with_empty_context():
    """Test prompt returned unchanged with empty context dict"""
    base_prompt = "You are a helpful assistant."

    result = build_prompt_with_context(base_prompt, {})

    # Empty dict is falsy, so should return base prompt unchanged
    assert result == base_prompt


def test_build_prompt_with_partial_context():
    """Test context injection with missing optional fields"""
    base_prompt = "You are a helpful assistant."
    context = {
        "company": {
            "name": "Acme Corp",
            "id": "company-123"
            # Missing: industry, company_size, location
        }
    }

    result = build_prompt_with_context(base_prompt, context)

    assert "Acme Corp" in result
    assert "company-123" in result
    assert "Unknown" in result  # Default for missing fields


# =============================================================================
# execute_agent_node tests
# =============================================================================

@pytest.mark.asyncio
async def test_execute_agent_node_cancelled_error():
    """Test CancelledError is re-raised properly"""
    # Create a mock MeltingChatModel that raises CancelledError
    mock_chat_model = MagicMock()
    mock_chat_model.bind_tools.return_value = mock_chat_model
    mock_chat_model.ainvoke = AsyncMock(side_effect=asyncio.CancelledError("Task cancelled"))

    state = {"messages": []}
    tools = []

    with patch('melting.agents.agent_base.MeltingChatModel', return_value=mock_chat_model):
        with patch('melting.agents.agent_base.load_system_prompt', new_callable=AsyncMock) as mock_load:
            mock_load.return_value = "Test prompt"
            with patch('melting.agents.agent_base.get_current_user_id', return_value="test-user-123"):
                with pytest.raises(asyncio.CancelledError):
                    await execute_agent_node(
                        state=state,
                        tools=tools,
                        system_prompt_filename="test.md",
                        context_label="TEST",
                        calling_module_file=__file__
                    )


@pytest.mark.asyncio
async def test_execute_agent_node_appends_response():
    """Test that response is appended to state messages"""
    mock_response = MagicMock()
    mock_response.content = "Hello, I can help!"

    mock_chat_model = MagicMock()
    mock_chat_model.bind_tools.return_value = mock_chat_model
    mock_chat_model.ainvoke = AsyncMock(return_value=mock_response)

    state = {"messages": []}
    tools = []

    with patch('melting.agents.agent_base.MeltingChatModel', return_value=mock_chat_model):
        with patch('melting.agents.agent_base.load_system_prompt', new_callable=AsyncMock) as mock_load:
            mock_load.return_value = "Test prompt"
            with patch('melting.agents.agent_base.get_current_user_id', return_value="test-user-123"):
                result = await execute_agent_node(
                    state=state,
                    tools=tools,
                    system_prompt_filename="test.md",
                    context_label="TEST",
                    calling_module_file=__file__
                )

                assert len(result["messages"]) == 1
                assert result["messages"][0] == mock_response


# =============================================================================
# generate_welcome_message_sse tests
# =============================================================================

@pytest.mark.asyncio
async def test_generate_welcome_message_sse_success():
    """Test welcome message SSE generation"""
    # Create mock LLMResponse with message.content
    mock_message = MagicMock()
    mock_message.content = "Welcome to Melting!"
    mock_response = MagicMock()
    mock_response.message = mock_message

    mock_llm_manager = MagicMock()
    mock_llm_manager.chat = AsyncMock(return_value=mock_response)

    mock_conversation_manager = MagicMock()
    mock_conversation_manager.append_message = AsyncMock()

    with patch('melting.agents.agent_base.get_llm_manager', return_value=mock_llm_manager):
        with patch('melting.agents.agent_base.get_current_user_id', return_value="test-user-123"):
            events = []
            async for event in generate_welcome_message_sse(
                conversation_id="conv-123",
                agent_type="test_agent",
                conversation_manager=mock_conversation_manager,
                system_prompt="Generate welcome",
                context_label="TEST_WELCOME"
            ):
                events.append(event)

            # Should have token events, final_message, and complete
            token_events = [e for e in events if e["event"] == "token"]
            final_events = [e for e in events if e["event"] == "final_message"]
            complete_events = [e for e in events if e["event"] == "complete"]

            assert len(token_events) > 0
            assert len(final_events) == 1
            assert len(complete_events) == 1

            # Verify final message content
            assert final_events[0]["data"]["content"] == "Welcome to Melting!"
            assert final_events[0]["data"]["conversation_id"] == "conv-123"

            # Verify message was saved
            mock_conversation_manager.append_message.assert_called_once()


@pytest.mark.asyncio
async def test_generate_welcome_message_sse_error():
    """Test error handling in welcome message generation"""
    mock_llm_manager = MagicMock()
    mock_llm_manager.chat = AsyncMock(side_effect=Exception("LLM error"))

    mock_conversation_manager = MagicMock()

    with patch('melting.agents.agent_base.get_llm_manager', return_value=mock_llm_manager):
        with patch('melting.agents.agent_base.get_current_user_id', return_value="test-user-123"):
            events = []
            async for event in generate_welcome_message_sse(
                conversation_id="conv-123",
                agent_type="test_agent",
                conversation_manager=mock_conversation_manager,
                system_prompt="Generate welcome",
                context_label="TEST_WELCOME"
            ):
                events.append(event)

            # Should have error event
            error_events = [e for e in events if e["event"] == "error"]
            assert len(error_events) == 1
            assert "error" in error_events[0]["data"]


# =============================================================================
# create_sse_response_generator tests
# =============================================================================

@pytest.mark.asyncio
async def test_create_sse_response_generator_format():
    """Test SSE format: event: {type}\\ndata: {json}\\n\\n"""
    async def mock_events():
        yield {"event": "token", "data": {"content": "Hello"}}
        yield {"event": "complete", "data": {}}

    results = []
    async for sse_string in create_sse_response_generator(mock_events()):
        results.append(sse_string)

    assert len(results) == 2

    # Check first event format
    assert results[0] == 'event: token\ndata: {"content": "Hello"}\n\n'

    # Check second event format
    assert results[1] == 'event: complete\ndata: {}\n\n'


@pytest.mark.asyncio
async def test_create_sse_response_generator_empty():
    """Test SSE generator with no events"""
    async def mock_events():
        return
        yield  # Make it a generator

    results = []
    async for sse_string in create_sse_response_generator(mock_events()):
        results.append(sse_string)

    assert len(results) == 0


# =============================================================================
# User Context Tests
# =============================================================================

@pytest.mark.asyncio
async def test_execute_agent_node_requires_user_context():
    """Test that execute_agent_node raises exception when no user context"""
    state = {"messages": []}
    tools = []

    with patch('melting.agents.agent_base.load_system_prompt', new_callable=AsyncMock) as mock_load:
        mock_load.return_value = "Test prompt"

        with patch('melting.agents.agent_base.get_current_user_id', return_value=None):
            with pytest.raises(SystemOperationException) as exc_info:
                await execute_agent_node(
                    state=state,
                    tools=tools,
                    system_prompt_filename="test.md",
                    context_label="TEST",
                    calling_module_file=__file__
                )

            assert "No user context available" in str(exc_info.value)


@pytest.mark.asyncio
async def test_generate_welcome_message_requires_user_context():
    """Test that generate_welcome_message_sse emits error when no user context"""
    mock_conversation_manager = MagicMock()

    with patch('melting.agents.agent_base.get_current_user_id', return_value=None):
        events = []
        async for event in generate_welcome_message_sse(
            conversation_id="conv-123",
            agent_type="test_agent",
            conversation_manager=mock_conversation_manager,
            system_prompt="Generate welcome",
            context_label="TEST_WELCOME"
        ):
            events.append(event)

        # Should have error event
        error_events = [e for e in events if e["event"] == "error"]
        assert len(error_events) == 1
        assert "No user context available" in error_events[0]["data"]["error"]
