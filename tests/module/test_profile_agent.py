"""Module tests for Profile Agent

Tests the LangGraph agent construction and basic flow.
These are unit tests that don't require a running server.
"""
import pytest
from unittest.mock import AsyncMock, patch

from melting.agents.profile_agent import (
    ProfileAgentState,
    create_agent_node,
    create_profile_agent_graph,
    _get_welcome_prompt,
    profile_agent_conversation_manager,
)
from melting.agents.profile_agent_tools import get_profile_agent_tools


# =============================================================================
# State Tests
# =============================================================================

def test_profile_agent_state_structure():
    """Test that state has correct fields"""
    state = ProfileAgentState(
        messages=[],
        conversation_id=None
    )

    assert "messages" in state
    assert "conversation_id" in state


def test_profile_agent_state_with_conversation_id():
    """Test state can hold conversation id"""
    state = ProfileAgentState(
        messages=[],
        conversation_id="conv-123"
    )

    assert state["conversation_id"] == "conv-123"


# =============================================================================
# Graph Construction Tests
# =============================================================================

def test_get_profile_agent_tools():
    """Test that tool list is returned correctly"""
    tools = get_profile_agent_tools()

    assert len(tools) == 12

    tool_names = [t.name for t in tools]
    assert "get_profile" in tool_names
    assert "update_profile" in tool_names
    assert "add_skill" in tool_names
    assert "remove_skill" in tool_names
    assert "add_passion" in tool_names
    assert "add_goal" in tool_names
    assert "add_value" in tool_names
    assert "update_summary" in tool_names


def test_create_profile_agent_graph_structure():
    """Test graph has correct nodes and edges"""
    tools = get_profile_agent_tools()

    graph = create_profile_agent_graph(tools)

    assert graph is not None

    node_names = list(graph.nodes.keys())
    assert "agent" in node_names
    assert "tools" in node_names


def test_create_profile_agent_graph_compiles():
    """Test graph can be compiled successfully"""
    tools = get_profile_agent_tools()

    graph = create_profile_agent_graph(tools)

    # Graph should compile without errors
    compiled = graph.compile()
    assert compiled is not None


# =============================================================================
# Welcome Message Tests
# =============================================================================

def test_get_welcome_prompt():
    """Test welcome prompt generation"""
    prompt = _get_welcome_prompt()

    assert "welcome" in prompt.lower()
    assert "profile" in prompt.lower()
    assert "skills" in prompt.lower()


def test_get_welcome_prompt_no_markdown():
    """Test welcome prompt doesn't request markdown"""
    prompt = _get_welcome_prompt()

    assert "NO markdown" in prompt or "no markdown" in prompt.lower()


# =============================================================================
# Agent Node Tests
# =============================================================================

def test_create_agent_node_returns_callable():
    """Test that create_agent_node returns a callable"""
    tools = get_profile_agent_tools()

    agent_node = create_agent_node(tools)

    assert callable(agent_node)


# =============================================================================
# Conversation Manager Tests
# =============================================================================

def test_conversation_manager_singleton_exists():
    """Test that conversation manager singleton exists"""
    assert profile_agent_conversation_manager is not None
    assert profile_agent_conversation_manager.agent_type == "profile_agent"


def test_conversation_manager_has_correct_agent_type():
    """Test conversation manager is configured for profile_agent"""
    assert profile_agent_conversation_manager.agent_type == "profile_agent"


# =============================================================================
# Integration-style Tests (still mocked)
# =============================================================================

@pytest.mark.asyncio
async def test_execute_profile_agent_prompt_creates_conversation():
    """Test that execute_profile_agent_prompt creates conversation"""
    from melting.agents.profile_agent import execute_profile_agent_prompt

    # Mock the conversation manager and graph execution
    with patch.object(profile_agent_conversation_manager, 'get_or_create_conversation', new_callable=AsyncMock) as mock_conv:
        with patch('melting.agents.profile_agent.execute_agent_prompt') as mock_exec:
            mock_conv.return_value = ("conv-123", True)

            # Make execute_agent_prompt an async generator
            async def mock_generator(*args, **kwargs):
                yield {"event": "complete", "data": {"content": "Hello!"}}

            mock_exec.return_value = mock_generator()

            # Collect events from generator
            events = []
            async for event in execute_profile_agent_prompt(
                prompt="Hello",
                user_id="user-123"
            ):
                events.append(event)

            # Verify conversation was created
            mock_conv.assert_called_once()
            call_args = mock_conv.call_args
            assert call_args[1]["user_id"] == "user-123"


@pytest.mark.asyncio
async def test_execute_profile_agent_prompt_uses_existing_conversation():
    """Test that execute_profile_agent_prompt uses existing conversation_id"""
    from melting.agents.profile_agent import execute_profile_agent_prompt

    with patch.object(profile_agent_conversation_manager, 'get_or_create_conversation', new_callable=AsyncMock) as mock_conv:
        with patch('melting.agents.profile_agent.execute_agent_prompt') as mock_exec:
            mock_conv.return_value = ("existing-conv-456", False)

            async def mock_generator(*args, **kwargs):
                yield {"event": "complete", "data": {"content": "Done"}}

            mock_exec.return_value = mock_generator()

            events = []
            async for event in execute_profile_agent_prompt(
                prompt="Add a skill",
                user_id="user-123",
                conversation_id="existing-conv-456"
            ):
                events.append(event)

            # Verify existing conversation was used
            call_args = mock_conv.call_args
            assert call_args[1]["conversation_id"] == "existing-conv-456"


@pytest.mark.asyncio
async def test_generate_welcome_message_sse():
    """Test welcome message SSE generation"""
    from melting.agents.profile_agent import generate_welcome_message_sse

    # Mock the LLM manager and conversation manager
    with patch('melting.agents.agent_base.get_current_user_id') as mock_uid:
        with patch('melting.agents.agent_base.get_llm_manager') as mock_llm:
            with patch.object(profile_agent_conversation_manager, 'append_message', new_callable=AsyncMock) as mock_append:
                mock_uid.return_value = "user-123"

                # Mock LLM response
                mock_response = AsyncMock()
                mock_response.message.content = "Welcome to your profile!"
                mock_llm.return_value.chat = AsyncMock(return_value=mock_response)

                # Collect events
                events = []
                async for event in generate_welcome_message_sse(
                    conversation_id="conv-123",
                    user_id="user-123"
                ):
                    events.append(event)

                # Verify events were generated
                event_types = [e["event"] for e in events]
                assert "token" in event_types or "final_message" in event_types
                assert "complete" in event_types


# =============================================================================
# State TypedDict Validation
# =============================================================================

def test_profile_agent_state_is_typeddict():
    """Test ProfileAgentState is a proper TypedDict"""
    from typing import get_type_hints

    hints = get_type_hints(ProfileAgentState)
    assert "messages" in hints
    assert "conversation_id" in hints
