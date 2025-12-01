"""Module tests for Company Expert Agent

Tests the LangGraph agent construction and basic flow.
These are unit tests that don't require a running server.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from melting.agents.company_expert_agent import (
    CompanyExpertState,
    create_agent_node,
    create_company_expert_graph,
    _get_welcome_prompt,
)
from melting.agents.company_expert_tools import get_company_expert_tools


# =============================================================================
# State Tests
# =============================================================================

def test_company_expert_state_structure():
    """Test that state has correct fields"""
    # CompanyExpertState is a TypedDict, verify its annotations
    state = CompanyExpertState(
        messages=[],
        company_context=None,
        conversation_id=None
    )

    assert "messages" in state
    assert "company_context" in state
    assert "conversation_id" in state


def test_company_expert_state_with_context():
    """Test state can hold company context"""
    company_context = {
        "id": "company-123",
        "name": "Acme Corp",
        "website": "https://acme.com"
    }

    state = CompanyExpertState(
        messages=[],
        company_context=company_context,
        conversation_id="conv-123"
    )

    assert state["company_context"]["name"] == "Acme Corp"
    assert state["conversation_id"] == "conv-123"


# =============================================================================
# Graph Construction Tests
# =============================================================================

def test_get_company_expert_tools():
    """Test that tool list is returned correctly"""
    # Act
    tools = get_company_expert_tools()

    # Assert - verify expected tools are present
    assert len(tools) >= 5  # At least 5 tools defined

    tool_names = [t.name for t in tools]
    assert "find_jobs" in tool_names
    assert "find_contacts" in tool_names
    assert "get_company_profile" in tool_names
    assert "search_contacts" in tool_names
    assert "draft_email" in tool_names


def test_create_company_expert_graph_structure():
    """Test graph has correct nodes and edges"""
    # Arrange
    tools = get_company_expert_tools()

    # Act
    graph = create_company_expert_graph(tools)

    # Assert - verify graph structure
    assert graph is not None

    # Check nodes exist
    node_names = list(graph.nodes.keys())
    assert "agent" in node_names
    assert "tools" in node_names


def test_create_company_expert_graph_with_context():
    """Test graph creation with company context"""
    # Arrange
    tools = get_company_expert_tools()
    company_context = {
        "id": "company-123",
        "name": "Test Company",
        "description": "A test company"
    }

    # Act
    graph = create_company_expert_graph(tools, company_context)

    # Assert - graph should be created successfully
    assert graph is not None
    assert "agent" in graph.nodes


# =============================================================================
# Welcome Message Tests
# =============================================================================

def test_get_welcome_prompt_without_context():
    """Test welcome prompt generation without company context"""
    # Act
    prompt = _get_welcome_prompt()

    # Assert
    assert "welcome" in prompt.lower()
    assert "Company Expert" in prompt
    assert "jobs" in prompt.lower()
    assert "contacts" in prompt.lower()


def test_get_welcome_prompt_with_context():
    """Test welcome prompt generation with company context"""
    # Arrange
    company_context = {"name": "Stripe"}

    # Act
    prompt = _get_welcome_prompt(company_context)

    # Assert
    assert "Stripe" in prompt
    assert "welcome" in prompt.lower()


def test_get_welcome_prompt_with_missing_name():
    """Test welcome prompt handles missing company name"""
    # Arrange
    company_context = {"id": "123"}  # No name

    # Act
    prompt = _get_welcome_prompt(company_context)

    # Assert - should use default text
    assert "a company" in prompt


# =============================================================================
# Agent Node Tests
# =============================================================================

def test_create_agent_node_returns_callable():
    """Test that create_agent_node returns a callable"""
    # Arrange
    tools = get_company_expert_tools()

    # Act
    agent_node = create_agent_node(tools)

    # Assert
    assert callable(agent_node)


def test_create_agent_node_with_context():
    """Test agent node creation with company context"""
    # Arrange
    tools = get_company_expert_tools()
    company_context = {
        "id": "company-123",
        "name": "Acme Corp"
    }

    # Act
    agent_node = create_agent_node(tools, company_context)

    # Assert
    assert callable(agent_node)
