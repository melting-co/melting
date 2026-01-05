"""Hunt Agent - Unified job and contact matching for hunt feature

A LangGraph agent that finds matching jobs and contacts at a company
based on user profile. Supports both initial automated hunt and
conversational follow-up.

Architecture:
    START -> agent_node -> tools_condition -> tools_node -> agent_node -> END

The agent persists matches to the hunt_results table as they're found
via the return_matched_jobs and return_matched_contacts tools.
"""
import json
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

from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from melting.agents.agent_base import execute_agent_node
from melting.agents.hunt_agent_tools import get_hunt_agent_tools
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# State Definition
# =============================================================================


class HuntAgentState(TypedDict):
    """State for the hunt agent."""
    messages: Annotated[Sequence[BaseMessage], add_messages]
    company_id: str
    user_id: str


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
    async def agent_node(state: HuntAgentState) -> HuntAgentState:
        return await execute_agent_node(
            state=state,
            tools=tools,
            system_prompt_filename="hunt_agent_system_prompt.md",
            context_label="HUNT_AGENT",
            calling_module_file=__file__,
            context=None  # Agent uses get_user_profile and get_previous_matches tools
        )

    return agent_node


# =============================================================================
# Graph Construction
# =============================================================================


def create_hunt_agent_graph(tools: List[BaseTool]) -> StateGraph:
    """
    Create the LangGraph graph for hunt agent.

    Simple agent loop without human-in-the-loop approval.

    Args:
        tools: List of tools to use

    Returns:
        Compiled StateGraph
    """
    graph = StateGraph(HuntAgentState)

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


async def run_hunt_agent(
    user_id: str,
    company_id: str,
    prompt: Optional[str] = None,
    is_follow_up: bool = False,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Run hunt agent for a company.

    For initial hunt:
        - Route should create hunt_results row before calling this
        - Saves matches as they're found via tools
        - No conversation management

    For follow-up:
        - Loads previous matches from hunt_results table via tools
        - Appends new matches to hunt_results
        - Streams agent responses

    Args:
        user_id: User UUID
        company_id: Company UUID
        prompt: User prompt (default for initial hunt)
        is_follow_up: Whether this is a follow-up conversation

    Yields:
        SSE events:
        - {"event": "started", "data": {"company_id": "..."}}
        - {"event": "job_match", "data": {"job_id": "...", "title": "...", "reason": "..."}}
        - {"event": "contact_match", "data": {"contact_id": "...", "name": "...", "title": "...", "reason": "..."}}
        - {"event": "message", "data": {"content": "..."}} (for follow-up responses)
        - {"event": "complete", "data": {"company_id": "..."}}
        - {"event": "error", "data": {"error": "..."}}
    """
    try:
        # Signal start
        yield {"event": "started", "data": {"company_id": company_id}}

        # Get tools and create graph
        tools = get_hunt_agent_tools(user_id, company_id)
        graph = create_hunt_agent_graph(tools)

        # Build prompt with company_id so LLM knows the UUID to pass to tools
        if prompt is None:
            prompt = f"Find matching jobs and contacts at company {company_id}"
        elif not is_follow_up:
            # For initial hunt, ensure company_id is in prompt
            prompt = f"{prompt} (company_id: {company_id})"

        # Initial state with prompt
        initial_state = {
            "messages": [HumanMessage(content=prompt)],
            "company_id": company_id,
            "user_id": user_id,
        }

        # Run the agent with streaming
        app_logger.info(
            f"[HUNT_AGENT] Starting hunt for company {company_id} "
            f"(follow_up={is_follow_up})"
        )

        async for event in graph.astream_events(initial_state, version="v2"):
            event_type = event["event"]

            # Handle tool results
            if event_type == "on_tool_end":
                tool_name = event["name"]
                event_data = event["data"]
                output = event_data["output"]

                # Parse output
                # melting:allow-fallback - LangGraph may return different types
                if isinstance(output, ToolMessage):
                    output = json.loads(output.content)
                elif isinstance(output, str):
                    output = json.loads(output)
                elif not isinstance(output, dict):
                    app_logger.warning(f"Unexpected output type: {type(output)}, skipping")
                    continue

                # Handle return_matched_jobs tool
                if tool_name == "return_matched_jobs":
                    if output["status"] == "success":
                        matches = output["data"]["matches"]
                        for match in matches:
                            yield {
                                "event": "job_match",
                                "data": {
                                    "job_id": match["job_id"],
                                    "title": match.get("title", ""),  # noqa: ignore principle linter - optional display field
                                    "reason": match["reason"],
                                }
                            }

                # Handle return_matched_contacts tool
                elif tool_name == "return_matched_contacts":
                    if output["status"] == "success":
                        matches = output["data"]["matches"]
                        for match in matches:
                            yield {
                                "event": "contact_match",
                                "data": {
                                    "contact_id": match["contact_id"],
                                    "name": match.get("name", ""),  # noqa: ignore principle linter - optional display field
                                    "title": match.get("title", ""),  # noqa: ignore principle linter - optional display field
                                    "reason": match["reason"],
                                }
                            }

            # For follow-up, stream agent responses
            if is_follow_up and event_type == "on_chat_model_stream":
                # noqa: ignore principle linter - chunk may not exist in all streaming events
                chunk = event["data"].get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    yield {
                        "event": "message",
                        "data": {"content": chunk.content}
                    }

        # Signal completion
        app_logger.info(f"[HUNT_AGENT] Completed hunt for company {company_id}")
        yield {"event": "complete", "data": {"company_id": company_id}}

    except Exception as e:
        app_logger.error(f"[HUNT_AGENT] Error during hunt: {e}")
        yield {"event": "error", "data": {"error": str(e)}}
