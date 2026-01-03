"""Contact Discovery Agent - One-shot contact recommendation for hunt feature

A LangGraph agent that finds valuable contacts at a company based on user profile.
This is a one-shot agent (no conversation management) used by the hunt feature.

Architecture:
    START → agent_node → tools_condition → tools_node → agent_node → END
"""
import json
from typing import Annotated, Any, AsyncGenerator, Dict, List, Sequence, TypedDict

from langchain_core.messages import BaseMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from melting.agents.agent_base import execute_agent_node
from melting.agents.contact_discovery_tools import get_contact_discovery_tools
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# State Definition
# =============================================================================


class ContactDiscoveryState(TypedDict):
    """State for the contact discovery agent"""
    messages: Annotated[Sequence[BaseMessage], add_messages]
    company_id: str


# =============================================================================
# Agent Node
# =============================================================================


def create_agent_node(tools: List[BaseTool]):
    """
    Create the agent node that uses shared execute_agent_node.

    Args:
        tools: List of tools to bind to LLM

    Returns:
        Async agent node function for LangGraph
    """
    async def agent_node(state: ContactDiscoveryState) -> ContactDiscoveryState:
        return await execute_agent_node(
            state=state,
            tools=tools,
            system_prompt_filename="contact_discovery_system_prompt.md",
            context_label="CONTACT_DISCOVERY",
            calling_module_file=__file__,
            context=None  # No context injection - agent calls get_user_profile tool
        )

    return agent_node


# =============================================================================
# Graph Construction
# =============================================================================


def create_contact_discovery_graph(tools: List[BaseTool]) -> StateGraph:
    """
    Create the LangGraph graph for contact discovery.

    Simple agent loop without human-in-the-loop approval.

    Args:
        tools: List of tools to use

    Returns:
        Compiled StateGraph
    """
    graph = StateGraph(ContactDiscoveryState)

    # Create nodes
    agent_node = create_agent_node(tools)
    tool_node = ToolNode(tools)

    # Add nodes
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

    return graph.compile()


# =============================================================================
# Execution
# =============================================================================


async def run_contact_discovery(
    company_id: str,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Run contact discovery for a company.

    Finds valuable contacts at the company based on the current user's profile.
    Streams SSE events as the agent works.

    Args:
        company_id: Company UUID to find contacts at

    Yields:
        SSE events:
        - {"event": "started", "data": {"company_id": "..."}}
        - {"event": "contact_match", "data": {"contact_id": "...", "reason": "..."}}
        - {"event": "complete", "data": {"company_id": "..."}}
        - {"event": "error", "data": {"error": "..."}}
    """
    from langchain_core.messages import HumanMessage

    try:
        # Signal start
        yield {"event": "started", "data": {"company_id": company_id}}

        # Get tools and create graph
        tools = get_contact_discovery_tools()
        graph = create_contact_discovery_graph(tools)

        # Initial state with prompt
        initial_state = {
            "messages": [
                HumanMessage(content=f"Find valuable contacts at company {company_id}")
            ],
            "company_id": company_id,
        }

        # Run the agent with streaming
        app_logger.info(f"[CONTACT_DISCOVERY] Starting contact discovery for company {company_id}")

        async for event in graph.astream_events(initial_state, version="v2"):
            event_type = event["event"]  # LangGraph event structure - always present

            # Handle tool results - check for return_recommended_contacts
            if event_type == "on_tool_end":
                tool_name = event["name"]  # LangGraph on_tool_end always has name
                if tool_name == "return_recommended_contacts":
                    event_data = event["data"]
                    output = event_data["output"]

                    # Parse output - it's a ToolMessage object in LangGraph v2
                    if isinstance(output, ToolMessage):
                        try:
                            output = json.loads(output.content)
                        except (json.JSONDecodeError, TypeError):
                            output = {"status": "failed"}
                    elif isinstance(output, str):
                        try:
                            output = json.loads(output)
                        except json.JSONDecodeError:
                            output = {"status": "failed"}

                    if output.get("status") == "success":
                        contacts = output.get("data", {}).get("contacts", [])
                        # Stream each contact individually
                        for contact in contacts:
                            yield {
                                "event": "contact_match",
                                "data": {
                                    "contact_id": contact["contact_id"],
                                    "reason": contact["reason"],
                                }
                            }

        # Signal completion
        app_logger.info(f"[CONTACT_DISCOVERY] Completed contact discovery for company {company_id}")
        yield {"event": "complete", "data": {"company_id": company_id}}

    except Exception as e:
        app_logger.error(f"[CONTACT_DISCOVERY] Error during contact discovery: {e}")
        yield {"event": "error", "data": {"error": str(e)}}
