"""Company Expert Agent - LangGraph Implementation

A LangGraph agent that helps users research companies, find jobs,
contacts, and create outreach strategies.

Architecture:
    START → agent_node (ChatOpenAI) → tools_condition → tools_node → agent_node → END
"""
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, AsyncGenerator, Dict, List, Optional, Sequence, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from melting.agents.company_expert_tools import get_company_expert_tools
from melting.agents.conversation_manager import (
    ConversationManager,
    ConversationMessage,
    MessageRole,
    company_expert_conversation_manager,
)
from melting.core.common.logging import app_logger


# =============================================================================
# State Definition
# =============================================================================

class CompanyExpertState(TypedDict):
    """State for the company expert agent"""
    messages: Annotated[Sequence[BaseMessage], add_messages]  # Messages accumulate with add_messages reducer
    company_context: Optional[Dict[str, Any]]


# =============================================================================
# System Prompt
# =============================================================================

def _load_system_prompt() -> str:
    """Load system prompt from markdown file"""
    prompt_path = Path(__file__).parent / "prompts" / "company_expert_system_prompt.md"
    return prompt_path.read_text()


def _build_system_prompt(
    base_prompt: str,
    company_context: Optional[Dict[str, Any]] = None
) -> str:
    """Build system prompt with optional company context injection"""
    if not company_context:
        return base_prompt

    context_section = f"""

## Current Company Context
You are currently helping the user research **{company_context.get('name', 'this company')}**.

**Company Details:**
- Industry: {company_context.get('industry', 'Unknown')}
- Size: {company_context.get('company_size', 'Unknown')}
- Location: {company_context.get('location', 'Unknown')}
- Company ID: {company_context.get('id')}

When using tools, use company_id="{company_context.get('id')}" for this company.
"""
    return base_prompt + context_section


# =============================================================================
# Agent Node
# =============================================================================

def create_agent_node(
    tools: List,
    system_prompt: str,
    company_context: Optional[Dict[str, Any]] = None
):
    """Create the agent node with ChatOpenAI"""

    llm = ChatOpenAI(
        model="gpt-4o",
        temperature=0.3,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    llm_with_tools = llm.bind_tools(tools)

    full_prompt = _build_system_prompt(system_prompt, company_context)

    async def agent_node(state: CompanyExpertState) -> CompanyExpertState:
        # Update or add system message at the beginning
        # Only replace if first message is already a SystemMessage (to allow dynamic updates)
        # Otherwise insert at beginning to avoid overwriting user messages
        messages_copy = list(state["messages"])
        if messages_copy and isinstance(messages_copy[0], SystemMessage):
            messages_copy[0] = SystemMessage(content=full_prompt)
        else:
            messages_copy.insert(0, SystemMessage(content=full_prompt))

        # Debug: log messages being sent
        app_logger.info(f"Agent node - sending {len(messages_copy)} messages to LLM:")
        for i, msg in enumerate(messages_copy):
            msg_type = type(msg).__name__
            has_tool_calls = hasattr(msg, 'tool_calls') and msg.tool_calls
            app_logger.info(f"  [{i}] {msg_type}: content={msg.content[:50] if msg.content else '(empty)'}... tool_calls={has_tool_calls}")

        # Get response and append to state (following datalinx pattern)
        response = await llm_with_tools.ainvoke(messages_copy)
        state["messages"].append(response)
        return state

    return agent_node


# =============================================================================
# Graph Construction
# =============================================================================

def create_company_expert_graph(
    company_context: Optional[Dict[str, Any]] = None
) -> StateGraph:
    """
    Create the LangGraph graph for the company expert agent.

    Args:
        company_context: Optional company context to inject into system prompt

    Returns:
        Compiled StateGraph
    """
    tools = get_company_expert_tools()
    system_prompt = _load_system_prompt()

    # Create graph
    graph = StateGraph(CompanyExpertState)

    # Add nodes
    agent_node = create_agent_node(tools, system_prompt, company_context)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", ToolNode(tools))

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
# Execution with Streaming
# =============================================================================

async def execute_company_expert_prompt(
    prompt: str,
    user_id: str,
    conversation_id: Optional[str] = None,
    company_context: Optional[Dict[str, Any]] = None,
    manager: Optional[ConversationManager] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Execute a prompt with the company expert agent with SSE streaming.

    Args:
        prompt: User's prompt
        user_id: User ID
        conversation_id: Optional existing conversation ID
        company_context: Optional company context for the agent
        manager: Optional conversation manager (defaults to singleton)

    Yields:
        SSE events:
        - {"event": "token", "data": {"content": "..."}}
        - {"event": "tool_calls", "data": {"tool_calls": [...]}}
        - {"event": "tool_result", "data": {"tool": "...", "content": "..."}}
        - {"event": "complete", "data": {"conversation_id": "...", "content": "..."}}
        - {"event": "error", "data": {"error": "..."}}
    """
    if manager is None:
        manager = company_expert_conversation_manager

    try:
        # Get or create conversation
        conv_id = await manager.get_or_create_conversation(
            user_id=user_id,
            conversation_id=conversation_id,
            company_id=company_context.get("id") if company_context else None
        )

        # Load conversation history
        history_messages = await manager.load_conversation(conv_id, user_id)
        langchain_messages = manager.load_as_langchain_messages(history_messages)

        # Save user message
        user_message = ConversationMessage(
            role=MessageRole.USER,
            content=prompt,
            timestamp=datetime.now(timezone.utc)
        )
        await manager.append_message(conv_id, user_message)

        # Add user message to LangChain messages
        langchain_messages.append(HumanMessage(content=prompt))

        # Create and compile graph
        compiled = create_company_expert_graph(company_context)

        # Initial state
        initial_state = {
            "messages": langchain_messages,
            "company_context": company_context
        }

        # Track assistant response for saving
        full_response = ""
        saved_tool_calls = []

        # Stream events
        async for event in compiled.astream_events(initial_state, version="v2"):
            event_name = event.get("event")
            event_data = event.get("data", {})

            # Token streaming from LLM
            if event_name == "on_chat_model_stream":
                chunk = event_data.get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    full_response += chunk.content
                    yield {
                        "event": "token",
                        "data": {"content": chunk.content}
                    }

            # LLM call complete - check for tool_calls
            elif event_name == "on_chat_model_end":
                output = event_data.get("output")
                if output and hasattr(output, "tool_calls") and output.tool_calls:
                    # Extract tool_calls with OpenAI's IDs
                    saved_tool_calls = []
                    for tc in output.tool_calls:
                        saved_tool_calls.append({
                            "id": tc.get("id"),
                            "name": tc.get("name"),
                            "args": tc.get("args", {}),
                        })

                    # Save assistant message with tool_calls
                    ai_msg = ConversationMessage(
                        role=MessageRole.ASSISTANT,
                        content=full_response,
                        timestamp=datetime.now(timezone.utc),
                        tool_calls=saved_tool_calls
                    )
                    await manager.append_message(conv_id, ai_msg)
                    full_response = ""  # Reset for next response

                    yield {
                        "event": "tool_calls",
                        "data": {
                            "tool_calls": [{
                                "name": tc["name"],
                                "args": tc["args"]
                            } for tc in saved_tool_calls]
                        }
                    }

            # Tool call end - output is a ToolMessage with OpenAI's tool_call_id
            elif event_name == "on_tool_end":
                tool_name = event.get("name")
                tool_output = event_data.get("output")

                # LangGraph's ToolNode preserves OpenAI's tool_call_id in ToolMessage
                if isinstance(tool_output, ToolMessage):
                    tool_call_id = tool_output.tool_call_id
                    tool_content = tool_output.content
                else:
                    # Fallback for non-ToolMessage output
                    tool_call_id = ""
                    tool_content = json.dumps(tool_output) if isinstance(tool_output, dict) else str(tool_output)

                # Save tool result with correct tool_call_id
                tool_msg = ConversationMessage(
                    role=MessageRole.TOOL,
                    content=tool_content,
                    timestamp=datetime.now(timezone.utc),
                    tool_call_id=tool_call_id,
                    metadata={"name": tool_name}
                )
                await manager.append_message(conv_id, tool_msg)

                yield {
                    "event": "tool_result",
                    "data": {
                        "tool": tool_name,
                        "content": tool_content
                    }
                }

        # Save final assistant response if there's content
        if full_response:
            final_msg = ConversationMessage(
                role=MessageRole.ASSISTANT,
                content=full_response,
                timestamp=datetime.now(timezone.utc)
            )
            await manager.append_message(conv_id, final_msg)

        # Yield completion
        yield {
            "event": "complete",
            "data": {
                "conversation_id": conv_id,
                "content": full_response
            }
        }

    except Exception as e:
        app_logger.error(f"Agent execution failed: {e}", exc_info=True)
        yield {
            "event": "error",
            "data": {"error": str(e)}
        }


# =============================================================================
# Welcome Message Generation
# =============================================================================

async def generate_welcome_message_sse(
    conversation_id: str,
    user_id: str,
    company_context: Optional[Dict[str, Any]] = None,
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
        company_context: Optional company being researched
        manager: Optional conversation manager (defaults to singleton)

    Yields:
        SSE events: token, final_message, complete, error
    """
    if manager is None:
        manager = company_expert_conversation_manager

    try:
        # Build system prompt for welcome message
        system_prompt = """You are the Company Expert Agent for melting.io. Generate a brief, friendly welcome message.

The message should:
- Be warm and welcoming
- Briefly mention you can help find jobs, contacts, and research companies
- Be 2-3 sentences maximum
- End with an invitation to ask about a company
- No markdown formatting or emojis"""

        if company_context:
            system_prompt += f"""

The user is researching {company_context.get('name', 'a company')}.
Acknowledge this and offer to help with that specific company."""

        # Direct LLM call (not through agent)
        llm = ChatOpenAI(
            model="gpt-4o",
            temperature=0.7,
            api_key=os.getenv("OPENAI_API_KEY")
        )

        response = await llm.ainvoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content="Generate the welcome message")
        ])

        welcome_content = response.content.strip()

        # Save welcome message to conversation
        welcome_msg = ConversationMessage(
            role=MessageRole.ASSISTANT,
            content=welcome_content,
            timestamp=datetime.now(timezone.utc)
        )
        await manager.append_message(conversation_id, welcome_msg)

        # Stream word-by-word for typing effect
        words = welcome_content.split(' ')
        for i, word in enumerate(words):
            if i > 0:
                yield {"event": "token", "data": {"content": " " + word}}
            else:
                yield {"event": "token", "data": {"content": word}}
            await asyncio.sleep(0.02)

        # Final events
        yield {"event": "final_message", "data": {"conversation_id": conversation_id, "content": welcome_content}}
        yield {"event": "complete", "data": {}}

    except Exception as e:
        app_logger.error(f"Error generating welcome message: {e}", exc_info=True)
        yield {"event": "error", "data": {"error": "Failed to generate welcome message"}}
