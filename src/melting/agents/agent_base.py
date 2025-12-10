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
from melting.core.auth.user_context import get_current_user_id
from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger
from melting.core.usage_tracking.llm_usage_tracker import llm_usage_tracker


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
        context: Optional context dict with structure:
            {
                "company": {name, industry, company_size, location} or None,
                "user": {resume_text, preferences} or None
            }

    Returns:
        System prompt with context sections appended
    """
    if not context:
        return base_prompt

    sections = []

    # Build company context section
    company = context.get("company")
    if company:
        company_section = f"""
## Current Company Context
You are currently helping the user research **{company['name']}**.

**Company Details:**
- Industry: {company.get('industry', 'Unknown')}  # noqa: ignore principle linter - nullable field
- Size: {company.get('company_size', 'Unknown')}  # noqa: ignore principle linter - nullable field
- Location: {company.get('location', 'Unknown')}  # noqa: ignore principle linter - nullable field

When calling tools for this company, use company_id: {company.get('id')}"""
        sections.append(company_section)

    # Build user context section
    user = context.get("user")
    if user:
        user_section = _build_user_context_section(user)
        if user_section:
            sections.append(user_section)

    if sections:
        return base_prompt + "\n" + "\n".join(sections)
    return base_prompt


def _build_user_context_section(user_context: Dict[str, Any]) -> Optional[str]:
    """
    Build the user profile and details section for the system prompt.

    Args:
        user_context: Dict with resume_text, details, and gmail_email

    Returns:
        Formatted user context section or None if no meaningful data
    """
    details = user_context.get("details") or {}
    profile = details.get("profile") or {}
    job_prefs = details.get("job_preferences") or {}
    email_prefs = details.get("email_preferences") or {}
    skills = details.get("skills") or []

    # Extract profile fields
    full_name = profile.get("full_name")
    linkedin_url = profile.get("linkedin_url")
    github_username = profile.get("github_username")
    user_email = user_context.get("gmail_email")

    # Extract email preferences
    email_tone = email_prefs.get("tone")
    email_signature = email_prefs.get("signature")

    # Check if there's any meaningful user data
    has_profile = bool(full_name or linkedin_url or github_username or user_email)
    has_titles = bool(job_prefs.get("titles"))
    has_locations = bool(job_prefs.get("locations"))
    has_salary = job_prefs.get("salaryMin") is not None
    has_skills = bool(skills)
    has_email_prefs = bool(email_tone or email_signature)

    if not any([has_profile, has_titles, has_locations, has_salary, has_skills, has_email_prefs]):
        return None

    lines = ["", "## User Profile & Details"]
    lines.append("Use this information to personalize your responses and emails.")
    lines.append("")

    # Profile section - for email drafting
    if has_profile:
        lines.append("### Your Information (for emails)")
        if full_name:
            lines.append(f"**Your Name:** {full_name}")
        if user_email:
            lines.append(f"**Your Email:** {user_email}")
        if linkedin_url:
            lines.append(f"**Your LinkedIn:** {linkedin_url}")
        if github_username:
            lines.append(f"**Your GitHub:** {github_username}")
        lines.append("")

    # Job preferences section
    if has_titles or has_locations or has_salary:
        lines.append("### Job Preferences")
        if has_titles:
            titles_str = ", ".join(job_prefs["titles"])
            lines.append(f"**Target Job Titles:** {titles_str}")
        if has_salary:
            lines.append(f"**Minimum Salary:** ${job_prefs['salaryMin']:,}")
        if has_locations:
            locations_str = ", ".join(job_prefs["locations"])
            lines.append(f"**Preferred Locations:** {locations_str}")
        lines.append("")

    if has_skills:
        skills_str = ", ".join(skills)
        lines.append(f"**Skills:** {skills_str}")
        lines.append("")

    # Email preferences section
    if has_email_prefs:
        lines.append("### Email Preferences")
        if email_tone:
            lines.append(f"**Preferred Tone:** {email_tone}")
        if email_signature:
            lines.append(f"**Email Signature:**\n{email_signature}")

    return "\n".join(lines)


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
        api_key=os.getenv("OPENAI_API_KEY"),
        stream_usage=True  # Include token usage in streaming responses
    )
    llm_with_tools = llm.bind_tools(tools)

    # Get response with updated messages
    try:
        response = await llm_with_tools.ainvoke(messages_copy)
        state["messages"].append(response)

        # Track LLM usage (fire-and-forget)
        user_id = get_current_user_id()
        if user_id and hasattr(response, 'usage_metadata') and response.usage_metadata:
            usage = response.usage_metadata
            asyncio.create_task(
                llm_usage_tracker.track_usage(
                    operation_type='agent_chat',
                    units_used=usage['total_tokens'],
                    user_id=user_id,
                    resource_type='conversation',
                    metadata={
                        'model': 'gpt-4o',
                        'prompt_tokens': usage['input_tokens'],
                        'completion_tokens': usage['output_tokens'],
                        'context_label': context_label
                    }
                )
            )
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
            api_key=os.getenv("OPENAI_API_KEY"),
            stream_usage=True  # Include token usage in responses
        )

        # Create messages for chat completion
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content="Generate the welcome message")
        ]

        response = await llm.ainvoke(messages)

        # Track LLM usage (fire-and-forget)
        user_id = get_current_user_id()
        if user_id and hasattr(response, 'usage_metadata') and response.usage_metadata:
            usage = response.usage_metadata
            asyncio.create_task(
                llm_usage_tracker.track_usage(
                    operation_type='agent_welcome',
                    units_used=usage['total_tokens'],
                    user_id=user_id,
                    resource_type='conversation',
                    resource_id=conversation_id,
                    metadata={
                        'model': 'gpt-4o',
                        'prompt_tokens': usage['input_tokens'],
                        'completion_tokens': usage['output_tokens'],
                        'agent_type': agent_type
                    }
                )
            )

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
