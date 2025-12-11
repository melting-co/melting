"""
Shared Agent Prompt Execution and Session Management

Provides:
- ConversationSessionCache: MemorySaver + cancellation state per conversation
- get_session_cache(): Global singleton accessor
- execute_agent_prompt(): Shared SSE streaming with checkpointing

Based on datalynx patterns for consistency.

Supports human-in-the-loop approval via LangGraph's interrupt() mechanism.
"""

import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncGenerator, Callable, Dict, List, Optional, Union

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph
from langgraph.types import Command

from melting.agents.conversation_manager import ConversationMessage, MessageRole
from melting.core.infrastructure.logging import app_logger


class ConversationSessionCache:
    """
    Shared cache for agent conversation sessions.

    Stores MemorySaver instances and cancellation state per conversation.
    Maintains separation between agents through namespaced keys.

    Usage:
        cache = get_session_cache()
        memory = await cache.get_or_create_memory_saver("company_expert", "conv_123")
        await cache.cancel("company_expert", "conv_123")
        is_cancelled = await cache.is_cancelled("company_expert", "conv_123")
    """

    def __init__(self, ttl_minutes: int = 30):
        """
        Initialize session cache with configurable TTL.

        Args:
            ttl_minutes: Time to keep session state in minutes (default: 30)
        """
        # Store session data: {key: {memory_saver: MemorySaver, cancelled_at: Optional[datetime], created_at: datetime}}
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()
        self._ttl = timedelta(minutes=ttl_minutes)

    def _make_key(self, agent_type: str, conversation_id: str) -> str:
        """
        Create a namespaced cache key to maintain agent separation.

        Args:
            agent_type: Type of agent (e.g., "company_expert")
            conversation_id: Conversation ID

        Returns:
            Namespaced key string
        """
        return f"{agent_type}:{conversation_id}"

    async def get_or_create_memory_saver(
        self,
        agent_type: str,
        conversation_id: str
    ) -> MemorySaver:
        """
        Get or create a MemorySaver for a conversation.

        The MemorySaver is used by LangGraph for checkpointing, enabling:
        - State persistence across requests
        - Interrupt/resume functionality
        - Error recovery

        Args:
            agent_type: Type of agent (e.g., "company_expert")
            conversation_id: Conversation ID

        Returns:
            MemorySaver instance for the conversation
        """
        key = self._make_key(agent_type, conversation_id)

        async with self._lock:
            # Clean up old entries first
            await self._cleanup_expired()

            if key not in self._sessions:
                # Create new session with MemorySaver
                self._sessions[key] = {
                    "memory_saver": MemorySaver(),
                    "cancelled_at": None,
                    "created_at": datetime.now(timezone.utc)
                }
                app_logger.info(
                    f"Created new MemorySaver for {agent_type} conversation {conversation_id}"
                )

            return self._sessions[key]["memory_saver"]

    async def cancel(self, agent_type: str, conversation_id: str) -> None:
        """
        Mark a conversation as cancelled.

        This sets a cancellation timestamp that will be checked during
        agent execution to stop processing.

        Args:
            agent_type: Type of agent (e.g., "company_expert")
            conversation_id: Conversation ID
        """
        key = self._make_key(agent_type, conversation_id)

        async with self._lock:
            if key in self._sessions:
                self._sessions[key]["cancelled_at"] = datetime.now(timezone.utc)
            else:
                # Create session just to mark it cancelled
                self._sessions[key] = {
                    "memory_saver": None,
                    "cancelled_at": datetime.now(timezone.utc),
                    "created_at": datetime.now(timezone.utc)
                }

            app_logger.info(
                f"Marked {agent_type} conversation {conversation_id} as cancelled"
            )

            await self._cleanup_expired()

    async def is_cancelled(self, agent_type: str, conversation_id: str) -> bool:
        """
        Check if a conversation is cancelled.

        Returns True if the conversation was cancelled within the TTL period.
        Expired cancellations are automatically cleared.

        Args:
            agent_type: Type of agent (e.g., "company_expert")
            conversation_id: Conversation ID

        Returns:
            True if cancelled, False otherwise
        """
        key = self._make_key(agent_type, conversation_id)

        async with self._lock:
            if key in self._sessions:
                session = self._sessions[key]
                cancelled_at = session.get("cancelled_at")

                if cancelled_at and datetime.now(timezone.utc) - cancelled_at < self._ttl:
                    return True
                elif cancelled_at:
                    # Expired cancellation, clear it
                    session["cancelled_at"] = None

        return False

    async def clear(self, agent_type: str, conversation_id: str) -> None:
        """
        Clear cancellation state for a conversation (keeps MemorySaver).

        Call this when starting a new request to ensure the conversation
        is not incorrectly marked as cancelled from a previous request.

        Args:
            agent_type: Type of agent (e.g., "company_expert")
            conversation_id: Conversation ID
        """
        key = self._make_key(agent_type, conversation_id)

        async with self._lock:
            if key in self._sessions:
                self._sessions[key]["cancelled_at"] = None

    async def remove_session(self, agent_type: str, conversation_id: str) -> None:
        """
        Completely remove a session (including MemorySaver).

        Use this when:
        - Conversation is deleted
        - Checkpoint needs to be reset due to corruption
        - Orphaned messages detected

        Args:
            agent_type: Type of agent (e.g., "company_expert")
            conversation_id: Conversation ID
        """
        key = self._make_key(agent_type, conversation_id)

        async with self._lock:
            if key in self._sessions:
                del self._sessions[key]
                app_logger.info(
                    f"Removed session for {agent_type} conversation {conversation_id}"
                )

    async def clear_memory_saver(self, agent_type: str, conversation_id: str) -> None:
        """
        Clear the MemorySaver's internal storage without removing the session.

        Use this when checkpoint data is corrupted but you want to keep
        the session entry (e.g., after detecting orphaned messages).

        Args:
            agent_type: Type of agent (e.g., "company_expert")
            conversation_id: Conversation ID
        """
        key = self._make_key(agent_type, conversation_id)

        async with self._lock:
            if key in self._sessions:
                memory_saver = self._sessions[key].get("memory_saver")
                if memory_saver:
                    # Clear internal checkpoint storage
                    memory_saver.storage.clear()
                    if hasattr(memory_saver, "writes"):
                        memory_saver.writes.clear()
                    if hasattr(memory_saver, "blobs"):
                        memory_saver.blobs.clear()

                    app_logger.warning(
                        f"Cleared MemorySaver storage for {agent_type} conversation {conversation_id}"
                    )

    async def _cleanup_expired(self) -> None:
        """
        Clean up expired sessions.

        Must be called with lock held.
        """
        now = datetime.now(timezone.utc)
        expired = [
            k for k, session in self._sessions.items()
            if now - session["created_at"] > self._ttl
        ]

        for k in expired:
            del self._sessions[k]

        if expired:
            app_logger.info(f"Cleaned up {len(expired)} expired sessions")

    async def get_session_count(self) -> int:
        """
        Get the number of active sessions.

        Useful for monitoring and debugging.

        Returns:
            Number of active sessions
        """
        async with self._lock:
            await self._cleanup_expired()
            return len(self._sessions)


# Global shared session cache instance
_shared_session_cache = ConversationSessionCache()


def get_session_cache() -> ConversationSessionCache:
    """
    Get the global shared session cache instance.

    Returns:
        The singleton ConversationSessionCache instance
    """
    return _shared_session_cache


# =============================================================================
# Shared Agent Prompt Execution
# =============================================================================

async def execute_agent_prompt(
    prompt: Union[str, Command],
    tools: List[BaseTool],
    conversation_manager: Any,
    create_graph_func: Callable[[List[BaseTool]], StateGraph],
    agent_type: str,
    conversation_id: str,
    user_id: str,
    context: Optional[Dict[str, Any]] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Execute an agent prompt with SSE streaming and checkpointing.

    This is a shared implementation used by all agents, providing:
    - MemorySaver checkpointing for state persistence
    - Conversation history loading with cache optimization
    - SSE event streaming (token, tool_calls, tool_result, complete, error, interrupt)
    - Message persistence to database
    - Human-in-the-loop tool approval via interrupt/resume

    Args:
        prompt: The user prompt to execute (str) OR a Command object for resuming from interrupt
        tools: List of tools available to the agent
        conversation_manager: The conversation manager instance
        create_graph_func: Function to create the agent graph (takes tools, returns StateGraph)
        agent_type: Type of agent for logging and session namespacing (e.g., "company_expert")
        conversation_id: Conversation ID
        user_id: User ID
        context: Optional context dict (e.g., company context)

    Yields:
        SSE events:
        - {"event": "token", "data": {"content": "..."}}
        - {"event": "tool_calls", "data": {"tool_calls": [...]}}
        - {"event": "tool_result", "data": {"tool": "...", "content": "...", "status": "..."}}
        - {"event": "interrupt", "data": {"interrupt_id": "...", "tool_name": "...", "message": "..."}}
        - {"event": "complete", "data": {"conversation_id": "...", "content": "..."}}
        - {"event": "error", "data": {"error": "..."}}
    """
    # Check if this is a resume command
    is_resume = isinstance(prompt, Command)

    if is_resume:
        app_logger.info(
            f"[execute_{agent_type}_prompt] Resuming from interrupt with Command, "
            f"conversation_id: {conversation_id}"
        )
    else:
        app_logger.info(
            f"[execute_{agent_type}_prompt] Starting with prompt: '{prompt[:50]}...', "
            f"conversation_id: {conversation_id}"
        )

    # Track state for SSE
    full_response = ""
    tool_calls_made = set()  # Track saved tool calls to avoid duplicates

    try:
        # Get the shared session cache
        session_cache = get_session_cache()

        # Get or create MemorySaver for this conversation
        memory = await session_cache.get_or_create_memory_saver(agent_type, conversation_id)

        # Clear any existing cancellation state for new request
        await session_cache.clear(agent_type, conversation_id)

        # Create and compile graph with checkpointer
        graph = create_graph_func(tools)
        compiled_graph = graph.compile(checkpointer=memory)

        # For resume, skip loading messages - LangGraph will load from checkpoint
        if is_resume:
            app_logger.info(
                f"[{agent_type}] Skipping message load for resume - LangGraph will load from checkpoint"
            )
            graph_input = prompt  # Pass Command directly to graph
        else:
            # Load conversation history from database with trim info
            history_messages, _ = await conversation_manager.load_conversation(
                conversation_id, user_id, return_trim_info=True
            )

            # Check if this is a cache hit (MemorySaver already has state)
            # If cache hit, we only need to send the new message
            # If cache miss (DB load), we need to send all messages to populate checkpoint
            checkpoint_config = {"configurable": {"thread_id": conversation_id}}
            checkpoint_state = await memory.aget(checkpoint_config)
            checkpoint_has_state = checkpoint_state is not None and "channel_values" in (checkpoint_state or {})

            # Get checkpoint messages if we need to sync trimmed messages
            checkpoint_messages = []
            if checkpoint_has_state and checkpoint_state.get("channel_values"):
                checkpoint_messages = checkpoint_state["channel_values"].get("messages", [])  # noqa: ignore principle linter - LangGraph checkpoint data

            # Convert DB messages to LangChain format
            initial_messages = []
            if history_messages and not checkpoint_has_state:
                app_logger.info(
                    f"[{agent_type}] DB load - converting {len(history_messages)} messages to LangChain format"
                )
                initial_messages = _convert_to_langchain_messages(history_messages)
            elif checkpoint_has_state:
                app_logger.info(
                    f"[{agent_type}] Cache hit - checkpoint has history, sending only new message"
                )

            # Add the new user message
            initial_messages.append(HumanMessage(content=prompt))

            # Save user message to database
            user_message = ConversationMessage(
                role=MessageRole.USER,
                content=prompt,
                timestamp=datetime.now(timezone.utc)
            )
            trimmed_messages = await conversation_manager.append_message(conversation_id, user_message)

            # Handle trimmed messages - sync with checkpoint and emit SSE event
            if trimmed_messages:
                trimmed_ids = [msg.sequence_number for msg in trimmed_messages if msg.sequence_number]

                # Emit SSE event for frontend to update UI
                yield {
                    "event": "conversation_trimmed",
                    "data": {
                        "trimmed_message_ids": trimmed_ids,
                        "trimmed_count": len(trimmed_messages),
                    },
                }

                # Create RemoveMessage objects to sync with checkpoint
                if checkpoint_messages:
                    remove_messages = conversation_manager.convert_to_remove_messages(
                        trimmed_messages, checkpoint_messages
                    )
                    if remove_messages:
                        # Prepend RemoveMessage objects to initial messages
                        initial_messages = remove_messages + initial_messages
                        app_logger.info(
                            f"[{agent_type}] Added {len(remove_messages)} RemoveMessage objects to sync checkpoint"
                        )

            # Prepare graph input
            graph_input = {
                "messages": initial_messages,
                "conversation_id": conversation_id,  # For tool approval tracking
            }

            # Add context if provided (for agents that use it in state)
            if context:
                graph_input["company_context"] = context

        # Configuration for LangGraph with thread_id for checkpointing
        config = {
            "configurable": {"thread_id": conversation_id},
            "recursion_limit": 50,
        }
        app_logger.info(f"[{agent_type}] Starting to stream events from graph")

        async for event in compiled_graph.astream_events(graph_input, config, version="v2"):
            # Check for cancellation at the start of each event
            if await session_cache.is_cancelled(agent_type, conversation_id):
                app_logger.info(
                    f"[{agent_type}] Execution cancelled for conversation {conversation_id}"
                )
                yield {
                    "event": "cancelled",
                    "data": {
                        "conversation_id": conversation_id,
                        "message": f"{agent_type.replace('_', ' ').title()} execution was cancelled by user",
                    },
                }
                # Raise to trigger cleanup of incomplete tool calls
                raise asyncio.CancelledError(f"{agent_type} execution was cancelled by user")

            event_name = event.get("event")
            event_data = event.get("data", {})  # noqa: ignore principle linter - LangGraph event stream

            # Check for interrupts in the event data (human-in-the-loop approval)
            if isinstance(event_data, dict):
                chunk = event_data.get("chunk", {})  # noqa: ignore principle linter - LangGraph event data
                if isinstance(chunk, dict) and "__interrupt__" in chunk:
                    # Extract the interrupt data
                    interrupt_data = chunk["__interrupt__"]

                    # The interrupt_data is an Interrupt object with a value attribute
                    if hasattr(interrupt_data, "value"):  # noqa: ignore principle linter - LangGraph interrupt format varies by version
                        approval_request = interrupt_data.value
                    elif isinstance(interrupt_data, tuple) and len(interrupt_data) > 0:
                        # In case it's a tuple (Interrupt(value=...))
                        approval_request = interrupt_data[0].value if hasattr(interrupt_data[0], "value") else interrupt_data[0]
                    else:
                        approval_request = interrupt_data

                    app_logger.info(f"[{agent_type}] Graph interrupted for approval: {conversation_id}")
                    app_logger.info(f"[{agent_type}] Sending interrupt event to UI: {approval_request.get('interrupt_id')}")

                    # Send the interrupt as an SSE event
                    yield {
                        "event": "interrupt",
                        "data": approval_request
                    }

                    # Log that we're ending the stream and waiting for user response
                    app_logger.info(
                        f"[{agent_type}] Interrupt sent, ending SSE stream. Conversation {conversation_id} "
                        f"is awaiting approval for tool '{approval_request.get('tool_name')}'"
                    )

                    # End the stream cleanly - the UI will call the approval-response endpoint to resume
                    return

            # Token streaming from LLM
            if event_name == "on_chat_model_stream":
                chunk = event_data.get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    full_response += chunk.content
                    yield {
                        "event": "token",
                        "data": {"content": chunk.content}
                    }

            # Tool execution starting - save AIMessage with tool_calls
            elif event_name == "on_tool_start":
                # Get current state to find AIMessage with tool_calls
                current_state = await compiled_graph.aget_state(config)

                if current_state and current_state.values and "messages" in current_state.values:
                    messages = current_state.values["messages"]

                    # Find the most recent AIMessage with tool_calls
                    ai_msg_with_tools = None
                    for msg in reversed(messages):
                        if isinstance(msg, AIMessage) and hasattr(msg, "tool_calls") and msg.tool_calls:
                            ai_msg_with_tools = msg
                            break

                    # Save if not already saved
                    if ai_msg_with_tools:
                        tool_ids = tuple(tc.get("id", "") for tc in ai_msg_with_tools.tool_calls)  # noqa: ignore principle linter - LangChain tool call
                        msg_key = f"{ai_msg_with_tools.content}:{tool_ids}"

                        if msg_key not in tool_calls_made:
                            # Save to database
                            saved_tool_calls = [
                                {
                                    "id": tc.get("id"),
                                    "name": tc.get("name"),
                                    "args": tc.get("args", {}),  # noqa: ignore principle linter - LangChain tool call
                                }
                                for tc in ai_msg_with_tools.tool_calls
                            ]

                            ai_msg = ConversationMessage(
                                role=MessageRole.ASSISTANT,
                                content=ai_msg_with_tools.content or "",
                                timestamp=datetime.now(timezone.utc),
                                tool_calls=saved_tool_calls,
                            )
                            ai_trimmed = await conversation_manager.append_message(conversation_id, ai_msg)

                            tool_calls_made.add(msg_key)
                            full_response = ""  # Reset for next response

                            app_logger.info(
                                f"[{agent_type}] Saved assistant message with {len(saved_tool_calls)} tool_calls"
                            )

                            # Emit trimmed event if messages were trimmed
                            if ai_trimmed:
                                yield {
                                    "event": "conversation_trimmed",
                                    "data": {
                                        "trimmed_message_ids": [m.sequence_number for m in ai_trimmed if m.sequence_number],
                                        "trimmed_count": len(ai_trimmed),
                                    },
                                }

                            # Emit SSE event (include id for frontend matching)
                            yield {
                                "event": "tool_calls",
                                "data": {
                                    "tool_calls": saved_tool_calls
                                },
                            }

            # Tool execution completed
            elif event_name == "on_tool_end":
                tool_name = event.get("name", "unknown")  # noqa: ignore principle linter - LangGraph event
                tool_output = event_data.get("output")

                app_logger.info(f"[{agent_type}] Tool {tool_name} completed")

                if isinstance(tool_output, ToolMessage):  # noqa: ignore principle linter - type guard for LangChain ToolMessage
                    tool_call_id = tool_output.tool_call_id
                    tool_content = tool_output.content

                    # Parse status from tool response
                    tool_status = "success"
                    try:
                        parsed = json.loads(tool_content)
                        if parsed.get("status") == "failed":
                            tool_status = "failed"
                    except (json.JSONDecodeError, TypeError):
                        # Could not parse tool response - log warning but assume success
                        # since most tools return valid JSON on success
                        app_logger.warning(
                            f"[{agent_type}] Could not parse tool response for {tool_name}, "
                            f"assuming success. Content: {tool_content[:200] if tool_content else 'empty'}"
                        )

                    # Save tool result to database
                    tool_msg = ConversationMessage(
                        role=MessageRole.TOOL,
                        content=tool_content,
                        timestamp=datetime.now(timezone.utc),
                        tool_call_id=tool_call_id,
                    )
                    tool_trimmed = await conversation_manager.append_message(conversation_id, tool_msg)

                    # Emit trimmed event if messages were trimmed
                    if tool_trimmed:
                        yield {
                            "event": "conversation_trimmed",
                            "data": {
                                "trimmed_message_ids": [m.sequence_number for m in tool_trimmed if m.sequence_number],
                                "trimmed_count": len(tool_trimmed),
                            },
                        }

                    # Emit SSE event
                    yield {
                        "event": "tool_result",
                        "data": {
                            "tool": tool_name,
                            "content": tool_content,
                            "status": tool_status,
                            "tool_call_id": tool_call_id,
                        },
                    }
                else:
                    # Fallback for non-ToolMessage output
                    tool_content = json.dumps(tool_output) if isinstance(tool_output, dict) else str(tool_output)

                    yield {
                        "event": "tool_result",
                        "data": {
                            "tool": tool_name,
                            "content": tool_content,
                            "status": "success",
                        },
                    }

        # Save final assistant response if there's content
        if full_response:
            final_msg = ConversationMessage(
                role=MessageRole.ASSISTANT,
                content=full_response,
                timestamp=datetime.now(timezone.utc),
            )
            final_trimmed = await conversation_manager.append_message(conversation_id, final_msg)
            app_logger.info(f"[{agent_type}] Saved final assistant response")

            # Emit trimmed event if messages were trimmed
            if final_trimmed:
                yield {
                    "event": "conversation_trimmed",
                    "data": {
                        "trimmed_message_ids": [m.sequence_number for m in final_trimmed if m.sequence_number],
                        "trimmed_count": len(final_trimmed),
                    },
                }

        # Send completion event
        yield {
            "event": "complete",
            "data": {
                "conversation_id": conversation_id,
                "content": full_response,
            },
        }

    except asyncio.CancelledError:
        app_logger.warning(f"[{agent_type}] Agent task cancelled: {conversation_id}")

        # Add synthetic cancellation responses for incomplete tool calls
        try:
            messages = await conversation_manager.load_conversation(conversation_id, user_id)

            # Build index of tool calls and responses
            tool_calls_pending = {}
            tool_responses_saved = set()

            for msg in messages:
                if msg.role == MessageRole.ASSISTANT and msg.tool_calls:
                    for tc in msg.tool_calls:
                        if tc.get("id"):
                            tool_calls_pending[tc["id"]] = tc.get("name", "unknown")  # noqa: ignore principle linter - LangChain tool call
                elif msg.role == MessageRole.TOOL and msg.tool_call_id:
                    tool_responses_saved.add(msg.tool_call_id)

            # Find incomplete tool calls
            incomplete = [
                (tid, name) for tid, name in tool_calls_pending.items()
                if tid not in tool_responses_saved
            ]

            for tool_call_id, tool_name in incomplete:
                cancellation_response = ConversationMessage(
                    role=MessageRole.TOOL,
                    content=json.dumps({
                        "status": "cancelled",
                        "message": "Tool execution was cancelled by user"
                    }),
                    timestamp=datetime.now(timezone.utc),
                    tool_call_id=tool_call_id,
                )
                await conversation_manager.append_message(conversation_id, cancellation_response)
                app_logger.info(f"[{agent_type}] Added synthetic response for {tool_name}")
        except Exception as e:
            app_logger.error(f"[{agent_type}] Cancellation cleanup error: {e}")

        raise
    except Exception as e:
        app_logger.error(f"[{agent_type}] Agent execution failed: {e}", exc_info=True)
        yield {
            "event": "error",
            "data": {"error": str(e)},
        }


def _convert_to_langchain_messages(messages: List[ConversationMessage]) -> List:
    """
    Convert conversation messages to LangChain format.

    Handles tool call/response pairing to ensure valid message sequences.
    Includes sequence_number in metadata for checkpoint-based message removal.

    Args:
        messages: List of ConversationMessage objects

    Returns:
        List of LangChain message objects
    """
    # Build index of tool calls and responses
    tool_calls_by_id = {}  # tool_call_id -> assistant message index
    tool_responses_by_id = {}  # tool_call_id -> tool message

    for i, msg in enumerate(messages):
        if msg.role == MessageRole.ASSISTANT and msg.tool_calls:
            for tc in msg.tool_calls:
                if tc.get("id"):
                    tool_calls_by_id[tc["id"]] = i
        elif msg.role == MessageRole.TOOL and msg.tool_call_id:
            tool_responses_by_id[msg.tool_call_id] = msg

    # Build messages, only including complete tool interactions
    langchain_messages = []
    processed_tool_responses = set()

    for msg in messages:
        # Create metadata with sequence number for checkpoint tracking
        msg_metadata = {"seq": msg.sequence_number} if msg.sequence_number is not None else {}

        if msg.role == MessageRole.USER:
            langchain_messages.append(HumanMessage(content=msg.content, metadata=msg_metadata))

        elif msg.role == MessageRole.ASSISTANT:
            if msg.tool_calls:
                # Only include tool calls that have responses
                complete_tool_calls = []
                for tc in msg.tool_calls:
                    if tc.get("id") and tc["id"] in tool_responses_by_id:
                        complete_tool_calls.append(tc)

                if complete_tool_calls:
                    # Add assistant message with only complete tool calls
                    langchain_messages.append(
                        AIMessage(content=msg.content or "", tool_calls=complete_tool_calls, metadata=msg_metadata)
                    )
                    # Add corresponding tool responses
                    for tc in complete_tool_calls:
                        tool_msg = tool_responses_by_id[tc["id"]]
                        tool_metadata = {"seq": tool_msg.sequence_number} if tool_msg.sequence_number is not None else {}
                        langchain_messages.append(
                            ToolMessage(
                                content=tool_msg.content,
                                tool_call_id=tool_msg.tool_call_id,
                                name=tc.get("name"),
                                metadata=tool_metadata,
                            )
                        )
                        processed_tool_responses.add(tc["id"])
                elif msg.content:
                    # No complete tool calls but has content
                    langchain_messages.append(AIMessage(content=msg.content, metadata=msg_metadata))
            else:
                # Regular assistant message
                langchain_messages.append(AIMessage(content=msg.content, metadata=msg_metadata))

        # Skip standalone tool messages - they're handled above with their tool calls

    return langchain_messages
