"""
Shared Agent Base Module

Provides common functionality for all agents in melting.io.
Based on datalynx patterns for consistency.
"""

import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional

import aiofiles
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from melting.agents.conversation_manager import (
    ConversationMessage,
    MessageRole,
)
from melting.core.common.logging import app_logger
from melting.core.exceptions import SystemOperationException


async def load_system_prompt(
    prompt_filename: str,
    calling_module_file: str
) -> str:
    """
    Load system prompt from markdown file.

    Args:
        prompt_filename: Name of prompt file (e.g., "company_expert_system_prompt.md")
        calling_module_file: __file__ from calling module for path resolution

    Returns:
        System prompt content

    Raises:
        SystemOperationException: If prompt loading fails
    """
    try:
        # Resolve path relative to calling module's directory
        # Melting keeps prompts in a 'prompts' subdirectory
        prompt_path = Path(calling_module_file).parent / "prompts" / prompt_filename

        async with aiofiles.open(prompt_path, "r") as f:
            system_prompt = await f.read()
            app_logger.info(f"Loaded system prompt from {prompt_filename} ({len(system_prompt)} chars)")

        return system_prompt

    except Exception as e:
        raise SystemOperationException(f"Error loading system prompt: {prompt_filename}", e)


def build_prompt_with_context(
    base_prompt: str,
    context: Optional[Dict[str, Any]] = None
) -> str:
    """
    Build system prompt with optional context injection.

    Args:
        base_prompt: The base system prompt content
        context: Optional context dict to inject (e.g., company info)
            Expected keys for company context:
            - name: Company name
            - id: Company ID
            - industry: Company industry
            - company_size: Company size
            - location: Company location

    Returns:
        System prompt with context section appended (if context provided)
    """
    if not context:
        return base_prompt

    # Build context section for company info
    context_section = f"""

## Current Company Context
You are currently helping the user research **{context.get('name', 'this company')}**.

**Company Details:**
- Industry: {context.get('industry', 'Unknown')}
- Size: {context.get('company_size', 'Unknown')}
- Location: {context.get('location', 'Unknown')}
- Company ID: {context.get('id')}

When using tools, use company_id="{context.get('id')}" for this company.
"""
    return base_prompt + context_section


async def execute_agent_node(
    state: Dict,
    tools: List,
    system_prompt_filename: str,
    context_label: str,
    calling_module_file: str,
    context: Optional[Dict[str, Any]] = None
) -> Dict:
    """
    Common agent node execution logic shared by all agents.

    This function eliminates code duplication between agents by providing
    a single implementation of the core agent loop logic.

    Args:
        state: LangGraph state dict containing "messages"
        tools: List of LangChain tools to bind to LLM
        system_prompt_filename: Name of system prompt file (e.g., "company_expert_system_prompt.md")
        context_label: Context label for logging (e.g., "COMPANY_EXPERT")
        calling_module_file: __file__ from the calling module for path resolution
        context: Optional context dict to inject into prompt (e.g., company info)

    Returns:
        Updated state dict with new assistant message appended

    Raises:
        SystemOperationException: If system prompt loading fails
        asyncio.CancelledError: If the task is cancelled (re-raised for LangGraph)
    """
    # Load system prompt from markdown file
    system_prompt = await load_system_prompt(system_prompt_filename, calling_module_file)

    # Build prompt with context if provided
    full_prompt = build_prompt_with_context(system_prompt, context)

    # Update or add system message at the beginning
    # Only replace if first message is already a SystemMessage (to allow dynamic updates)
    # Otherwise insert at beginning to avoid overwriting user messages
    messages_copy = list(state["messages"])
    if messages_copy and isinstance(messages_copy[0], SystemMessage):
        messages_copy[0] = SystemMessage(content=full_prompt)
    else:
        messages_copy.insert(0, SystemMessage(content=full_prompt))

    # Debug: log messages being sent
    app_logger.info(f"[{context_label}] Agent node - sending {len(messages_copy)} messages to LLM")

    # Create LLM with tools
    llm = ChatOpenAI(
        model="gpt-4o",
        temperature=0.3,
        api_key=os.getenv("OPENAI_API_KEY")
    )
    llm_with_tools = llm.bind_tools(tools)

    # Get response with updated messages
    try:
        response = await llm_with_tools.ainvoke(messages_copy)
        state["messages"].append(response)
    except BaseException as e:
        # Catch EVERYTHING including CancelledError
        if isinstance(e, asyncio.CancelledError):
            app_logger.warning(f"[{context_label}] Agent task cancelled: {e}")
        # Re-raise to let LangGraph handle it
        raise

    return state


async def generate_welcome_message_sse(
    conversation_id: str,
    agent_type: str,
    conversation_manager: Any,
    system_prompt: str,
    context_label: str
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Generate SSE events for an agent welcome message.

    Args:
        conversation_id: The conversation ID
        agent_type: Agent type for logging purposes (e.g., "company_expert")
        conversation_manager: The conversation manager instance
        system_prompt: The system prompt to use for generating the welcome message
        context_label: The context label for logging (e.g., "COMPANY_EXPERT_WELCOME")

    Yields:
        SSE events: token, final_message, complete, error
    """
    try:
        # Create LLM for welcome message generation
        llm = ChatOpenAI(
            model="gpt-4o",
            temperature=0.7,
            api_key=os.getenv("OPENAI_API_KEY")
        )

        # Create messages for chat completion
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content="Generate the welcome message")
        ]

        response = await llm.ainvoke(messages)

        if response and response.content:
            welcome_content = response.content.strip()

            # Store the welcome message
            timestamp = datetime.now(timezone.utc)

            welcome_msg = ConversationMessage(
                role=MessageRole.ASSISTANT,
                content=welcome_content,
                timestamp=timestamp,
            )
            await conversation_manager.append_message(conversation_id, welcome_msg)

            # Stream the welcome message via SSE word-by-word for typing effect
            words = welcome_content.split(' ')
            for i, word in enumerate(words):
                if i > 0:
                    yield {"event": "token", "data": {"content": " " + word}}
                else:
                    yield {"event": "token", "data": {"content": word}}
                await asyncio.sleep(0.02)  # Small delay for typing effect

            # Send final message with conversation ID
            yield {"event": "final_message", "data": {"conversation_id": conversation_id, "content": welcome_content}}

            # Send complete event
            yield {"event": "complete", "data": {}}

    except Exception as e:
        app_logger.error(f"Error generating {agent_type} welcome message: {e}")
        yield {"event": "error", "data": {"error": str(e)}}


async def create_sse_response_generator(
    events_generator: AsyncGenerator[Dict[str, Any], None]
) -> AsyncGenerator[str, None]:
    """
    Convert agent events to SSE format.

    Args:
        events_generator: Async generator yielding event dicts

    Yields:
        SSE-formatted strings: "event: {type}\ndata: {json}\n\n"
    """
    async for event in events_generator:
        event_type = event["event"]
        event_data = json.dumps(event["data"])
        # SSE format requires double newline at end
        yield f"event: {event_type}\ndata: {event_data}\n\n"
