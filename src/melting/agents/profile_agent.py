"""Profile Agent - LangGraph Implementation

A LangGraph agent that helps users build and refine their professional profile
through conversation. The agent can read and modify the user's profile.

Architecture:
    START → agent_node (ChatOpenAI) → tools_condition → tools_node → agent_node → END

Unlike the company expert agent, profile tools do not require human-in-the-loop
approval since they only modify the user's own profile data.
"""
from typing import (
    Annotated,
    Any,
    AsyncGenerator,
    Dict,
    List,
    Optional,
    Sequence,
    TypedDict,
)

from langchain_core.messages import BaseMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from melting.agents.agent_base import (
    execute_agent_node,
)
from melting.agents.agent_base import (
    generate_welcome_message_sse as shared_welcome_sse,
)
from melting.agents.agent_prompt import execute_agent_prompt
from melting.agents.conversation_manager import ConversationManager
from melting.agents.profile_agent_tools import get_profile_agent_tools

# =============================================================================
# State Definition
# =============================================================================


class ProfileAgentState(TypedDict):
    """State for the profile agent"""
    messages: Annotated[Sequence[BaseMessage], add_messages]
    conversation_id: Optional[str]


# =============================================================================
# Conversation Manager Singleton
# =============================================================================

# Singleton instance for profile agent conversations
profile_agent_conversation_manager = ConversationManager(
    agent_type="profile_agent",
    max_tokens=8000
)


# =============================================================================
# Agent Node
# =============================================================================


def create_agent_node(tools: List):
    """
    Create the agent node that uses shared execute_agent_node.

    Args:
        tools: List of tools to bind to LLM

    Returns:
        Async agent node function for LangGraph
    """
    async def agent_node(state: ProfileAgentState) -> ProfileAgentState:
        return await execute_agent_node(
            state=state,
            tools=tools,
            system_prompt_filename="profile_agent_system_prompt.md",
            context_label="PROFILE_AGENT",
            calling_module_file=__file__,
            context=None  # Profile agent doesn't need external context injection
        )

    return agent_node


# =============================================================================
# Graph Construction
# =============================================================================


def create_profile_agent_graph(tools: List[BaseTool]) -> StateGraph:
    """
    Create the LangGraph graph for the profile agent.

    Uses a simple graph without human-in-the-loop approval since profile
    operations only affect the user's own data.

    Args:
        tools: List of tools to use

    Returns:
        Uncompiled StateGraph (execute_agent_prompt will compile with checkpointer)
    """
    # Create graph
    graph = StateGraph(ProfileAgentState)

    # Create tool node
    tool_node = ToolNode(tools)

    # Add nodes
    agent_node = create_agent_node(tools)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)

    # Add edges
    graph.set_entry_point("agent")
    graph.add_conditional_edges(
        "agent",
        tools_condition,
        {
            "tools": "tools",
            END: END
        }
    )
    graph.add_edge("tools", "agent")

    return graph


# =============================================================================
# Execution with Streaming
# =============================================================================


async def execute_profile_agent_prompt(
    prompt: str,
    user_id: str,
    conversation_id: Optional[str] = None,
    manager: Optional[ConversationManager] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Execute a prompt with the profile agent with SSE streaming.

    Uses the shared execute_agent_prompt for checkpointing and session management.

    Args:
        prompt: User's prompt
        user_id: User ID
        conversation_id: Optional existing conversation ID
        manager: Optional conversation manager (defaults to singleton)

    Yields:
        SSE events:
        - {"event": "token", "data": {"content": "..."}}
        - {"event": "tool_calls", "data": {"tool_calls": [...]}}
        - {"event": "tool_result", "data": {"tool": "...", "content": "...", "status": "..."}}
        - {"event": "complete", "data": {"conversation_id": "...", "content": "..."}}
        - {"event": "error", "data": {"error": "..."}}
    """
    if manager is None:
        manager = profile_agent_conversation_manager

    # Get or create conversation
    conv_id, _ = await manager.get_or_create_conversation(
        user_id=user_id,
        conversation_id=conversation_id,
        company_id=None  # Profile agent doesn't use company context
    )

    # Get tools
    tools = get_profile_agent_tools()

    # Create graph factory
    def create_graph(tools_param: List[BaseTool]) -> StateGraph:
        return create_profile_agent_graph(tools_param)

    # Use shared execute_agent_prompt with checkpointing
    async for event in execute_agent_prompt(
        prompt=prompt,
        tools=tools,
        conversation_manager=manager,
        create_graph_func=create_graph,
        agent_type="profile_agent",
        conversation_id=conv_id,
        user_id=user_id,
        context=None,
    ):
        yield event


# =============================================================================
# Welcome Message Generation
# =============================================================================


def _get_welcome_prompt() -> str:
    """
    Get the welcome message prompt for profile agent.

    Returns:
        System prompt string for generating welcome message
    """
    return """Generate a brief, friendly welcome message for the Profile Assistant on Melting.

The message should:
- Be warm and welcoming
- Briefly mention you can help build and refine their professional profile
- Mention skills, passions, goals, and values as things you can help with
- Be 2-3 sentences maximum
- End with an invitation to share something about themselves

Guidelines:
- NO markdown formatting, headers, or bullet points
- NO detailed capability lists
- NO emojis

Example output: "Welcome! I'm your Profile Assistant, here to help you build a compelling professional profile. I can help you articulate your skills, passions, goals, and what matters to you in your next role. Tell me about yourself or what you'd like to work on." """


async def generate_welcome_message_sse(
    conversation_id: str,
    user_id: str,
    manager: Optional[ConversationManager] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Generate welcome message via direct LLM call (NOT the agent).

    This bypasses the LangGraph agent because:
    1. Welcome messages don't need tools
    2. Agent would route to END immediately with no user prompt

    Args:
        conversation_id: The conversation to save the welcome to
        user_id: User ID for context
        manager: Optional conversation manager (defaults to singleton)

    Yields:
        SSE events: token, final_message, complete, error
    """
    if manager is None:
        manager = profile_agent_conversation_manager

    # Get the welcome prompt
    system_prompt = _get_welcome_prompt()

    # Use shared welcome message generator
    async for event in shared_welcome_sse(
        conversation_id,
        "profile_agent",
        manager,
        system_prompt,
        "PROFILE_AGENT_WELCOME"
    ):
        yield event
