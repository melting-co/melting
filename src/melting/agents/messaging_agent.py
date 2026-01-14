"""Messaging Agent - Crafts and refines personalized outreach emails

A LangGraph agent for the Personalization Studio that generates and
refines outreach emails based on context fetched via tools.

Architecture:
    START -> agent_node -> tools_condition -> tools_node -> agent_node -> END

The agent fetches context (user profile, contact info, company info, news,
research) via tools, then generates an email using the update_draft tool.
"""
import ast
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
from melting.agents.messaging_agent_tools import get_messaging_tools
from melting.core.infrastructure.logging import app_logger

# =============================================================================
# State Definition
# =============================================================================


class MessagingAgentState(TypedDict):
    """State for the messaging agent."""
    messages: Annotated[Sequence[BaseMessage], add_messages]
    user_id: str
    contact_id: str
    company_id: str
    job_id: Optional[str]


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
    async def agent_node(state: MessagingAgentState) -> MessagingAgentState:
        return await execute_agent_node(
            state=state,
            tools=tools,
            system_prompt_filename="messaging_agent_system_prompt.md",
            context_label="MESSAGING_AGENT",
            calling_module_file=__file__,
            context=None,  # Agent fetches context via tools
        )

    return agent_node


# =============================================================================
# Graph Construction
# =============================================================================


def create_messaging_agent_graph(tools: List[BaseTool]) -> StateGraph:
    """
    Create the LangGraph graph for messaging agent.

    Simple agent loop without human-in-the-loop approval.

    Args:
        tools: List of tools to use

    Returns:
        Compiled StateGraph
    """
    graph = StateGraph(MessagingAgentState)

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
            END: END,
        },
    )
    graph.add_edge("tools", "agent")

    return graph.compile()


# =============================================================================
# Execution
# =============================================================================


async def run_messaging_agent(
    user_id: str,
    contact_id: str,
    company_id: str,
    message: str,
    job_id: Optional[str] = None,
    current_draft: Optional[Dict[str, str]] = None,
    conversation_history: Optional[List[BaseMessage]] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Run messaging agent to generate or refine an email draft.

    Args:
        user_id: User UUID
        contact_id: Contact UUID
        company_id: Company UUID
        message: User's instruction (e.g., "Generate an email" or "Make it shorter")
        job_id: Optional Job UUID for job-specific outreach
        current_draft: Optional current draft to refine {"subject": "...", "body": "..."}
        conversation_history: Optional previous messages for multi-turn refinement

    Yields:
        SSE events:
        - {"event": "started", "data": {}}
        - {"event": "draft", "data": {"subject": "...", "body": "...", "hooks_used": [...]}}
        - {"event": "message", "data": {"content": "..."}} (streaming response)
        - {"event": "complete", "data": {}}
        - {"event": "error", "data": {"error": "..."}}
    """
    try:
        yield {"event": "started", "data": {}}

        # Get tools and create graph
        tools = get_messaging_tools(user_id, contact_id, company_id, job_id)
        graph = create_messaging_agent_graph(tools)

        # Build the user message
        if current_draft:
            # Refinement mode - include current draft in message
            # Build attachments info
            attachments_info = ""
            if current_draft.get("include_resume") or current_draft.get("links"):
                attachment_parts = []
                if current_draft.get("include_resume"):
                    attachment_parts.append("Resume attached")
                if current_draft.get("links"):
                    link_labels = [link["label"] for link in current_draft["links"]]
                    attachment_parts.append(f"Links: {', '.join(link_labels)}")
                attachments_info = f"\nAttachments: {'; '.join(attachment_parts)}"

            full_message = f"""Current draft:
Subject: {current_draft['subject']}
Body: {current_draft['body']}{attachments_info}

User request: {message}

IMPORTANT: Preserve existing attachments unless the user explicitly asks to remove them."""
        else:
            # Initial generation mode
            full_message = message

        # Build initial messages
        messages: List[BaseMessage] = []
        if conversation_history:
            messages.extend(conversation_history)
        messages.append(HumanMessage(content=full_message))

        # Initial state
        initial_state = {
            "messages": messages,
            "user_id": user_id,
            "contact_id": contact_id,
            "company_id": company_id,
            "job_id": job_id,
        }

        app_logger.info(
            f"[MESSAGING_AGENT] Starting for user {user_id}, contact {contact_id}"
        )

        # Run the agent with streaming
        async for event in graph.astream_events(initial_state, version="v2"):
            event_type = event["event"]

            # Handle tool results - look for update_draft
            if event_type == "on_tool_end":
                tool_name = event["name"]
                event_data = event["data"]
                output = event_data["output"]

                # Parse output - handle various LangGraph return types
                try:
                    if isinstance(output, ToolMessage):
                        raw_content = output.content
                        if isinstance(raw_content, dict):
                            output = raw_content
                        elif isinstance(raw_content, str):
                            # Try JSON first, fall back to ast.literal_eval for Python dict repr
                            try:
                                output = json.loads(raw_content)
                            except json.JSONDecodeError:
                                try:
                                    output = ast.literal_eval(raw_content)
                                except (ValueError, SyntaxError):
                                    # Last resort: skip non-parseable output
                                    app_logger.warning(f"[MESSAGING_AGENT] Skipping unparseable output for {tool_name}")
                                    continue
                        else:
                            app_logger.warning(f"Unexpected ToolMessage content type: {type(raw_content)}")
                            continue
                    elif isinstance(output, str):
                        try:
                            output = json.loads(output)
                        except json.JSONDecodeError:
                            try:
                                output = ast.literal_eval(output)
                            except (ValueError, SyntaxError):
                                app_logger.warning(f"[MESSAGING_AGENT] Skipping unparseable string output for {tool_name}")
                                continue
                    elif not isinstance(output, dict):
                        app_logger.warning(f"Unexpected output type: {type(output)}, skipping")
                        continue
                except Exception as e:
                    app_logger.error(f"[MESSAGING_AGENT] Parse error for {tool_name}: {e}")
                    continue

                # Handle update_draft tool
                if tool_name == "update_draft":
                    if output["status"] == "success":
                        yield {
                            "event": "draft",
                            "data": {
                                "subject": output["subject"],
                                "body": output["body"],
                                "hooks_used": output["hooks_used"],
                                "word_count": output["word_count"],
                                "include_resume": output["include_resume"],
                                "links": output["links"],
                            },
                        }

            # Stream agent responses
            if event_type == "on_chat_model_stream":
                # melting:allow-fallback - chunk may not exist in all streaming events
                chunk = event["data"].get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    yield {
                        "event": "message",
                        "data": {"content": chunk.content},
                    }

        app_logger.info(f"[MESSAGING_AGENT] Completed for user {user_id}")

        # Debug: Check if update_draft was called (look at final state)
        # If the agent outputs email as text instead of calling update_draft,
        # the draft won't be captured
        app_logger.debug("[MESSAGING_AGENT] Note: If no 'Draft updated' log above, update_draft was not called")

        yield {"event": "complete", "data": {}}

    except Exception as e:
        app_logger.error(f"[MESSAGING_AGENT] Error: {e}")
        yield {"event": "error", "data": {"error": str(e)}}


async def generate_email(
    user_id: str,
    contact_id: str,
    company_id: str,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate an initial email draft (non-streaming convenience method).

    Returns:
        {"subject": "...", "body": "...", "hooks_used": [...], "explanation": "..."}
        or {"error": "..."} on failure
    """
    result: Dict[str, Any] = {
        "subject": None,
        "body": None,
        "hooks_used": [],
        "explanation": "",
    }

    async for event in run_messaging_agent(
        user_id=user_id,
        contact_id=contact_id,
        company_id=company_id,
        message="Generate a personalized outreach email for this contact.",
        job_id=job_id,
    ):
        if event["event"] == "draft":
            result.update(event["data"])
        elif event["event"] == "message":
            result["explanation"] += event["data"]["content"]
        elif event["event"] == "error":
            result["error"] = event["data"]["error"]

    return result


async def refine_email(
    user_id: str,
    contact_id: str,
    company_id: str,
    instruction: str,
    current_draft: Dict[str, str],
    job_id: Optional[str] = None,
    conversation_history: Optional[List[BaseMessage]] = None,
) -> Dict[str, Any]:
    """
    Refine an existing email draft (non-streaming convenience method).

    Args:
        user_id: User UUID
        contact_id: Contact UUID
        company_id: Company UUID
        instruction: User's refinement instruction
        current_draft: Current draft {"subject": "...", "body": "..."}
        job_id: Optional Job UUID
        conversation_history: Optional previous messages

    Returns:
        {"subject": "...", "body": "...", "hooks_used": [...], "explanation": "..."}
        or {"error": "..."} on failure
    """
    result: Dict[str, Any] = {
        "subject": None,
        "body": None,
        "hooks_used": [],
        "explanation": "",
    }

    async for event in run_messaging_agent(
        user_id=user_id,
        contact_id=contact_id,
        company_id=company_id,
        message=instruction,
        job_id=job_id,
        current_draft=current_draft,
        conversation_history=conversation_history,
    ):
        if event["event"] == "draft":
            result.update(event["data"])
        elif event["event"] == "message":
            result["explanation"] += event["data"]["content"]
        elif event["event"] == "error":
            result["error"] = event["data"]["error"]

    return result
