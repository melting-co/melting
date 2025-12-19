"""
LangChain Chat Model Wrapper for LLMManager.

Provides a LangChain-compatible interface that emits proper streaming events
for LangGraph's astream_events(). This allows the agent to stream tokens
while using our centralized LLMManager for quota, rate limiting, and tracking.

Why This Exists:
    LangGraph's astream_events() emits "on_chat_model_stream" events only when
    it detects a LangChain chat model. Our LLMManager.chat() returns a complete
    response without these events. This wrapper bridges that gap by:
    1. Implementing BaseChatModel so LangGraph recognizes it
    2. Streaming tokens via _astream() to emit proper events
    3. Delegating to LLMManager for the actual API call
"""

from typing import Any, AsyncIterator, Dict, Iterator, List, Optional, Union

from langchain_core.callbacks import CallbackManagerForLLMRun, AsyncCallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from melting.core.auth.user_context import get_current_user_id
from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger


class MeltingChatModel(BaseChatModel):
    """
    LangChain-compatible chat model that wraps LLMManager.

    This class implements the BaseChatModel interface so that LangGraph
    can properly stream tokens via astream_events(). It uses the OpenAI
    API directly for streaming while leveraging LLMManager for:
    - Pre-call quota checking
    - Per-user rate limiting
    - Post-call usage tracking

    Usage:
        # In execute_agent_node:
        chat_model = MeltingChatModel(
            context_label="COMPANY_EXPERT",
            tools=openai_tools,
        )
        # Bind tools and use with LangGraph
        model_with_tools = chat_model.bind_tools(langchain_tools)
    """

    # Pydantic model config
    model_config = {"arbitrary_types_allowed": True}

    # Model parameters
    model: str = "gpt-4o"
    temperature: float = 0.3
    context_label: str = "CHAT"
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Union[str, Dict[str, Any]]] = None

    @property
    def _llm_type(self) -> str:
        """Return identifier for this LLM type."""
        return "melting-chat"

    @property
    def _identifying_params(self) -> Dict[str, Any]:
        """Return params that identify this model configuration."""
        return {
            "model": self.model,
            "temperature": self.temperature,
        }

    def _convert_messages_to_openai(self, messages: List[BaseMessage]) -> List[Dict[str, Any]]:
        """Convert LangChain messages to OpenAI format."""
        openai_messages = []

        for msg in messages:
            if msg.type == "system":
                openai_messages.append({"role": "system", "content": msg.content})
            elif msg.type == "human":
                openai_messages.append({"role": "user", "content": msg.content})
            elif msg.type == "ai":
                ai_msg: Dict[str, Any] = {"role": "assistant", "content": msg.content or ""}
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    ai_msg["tool_calls"] = [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": (
                                    tc["args"] if isinstance(tc["args"], str)
                                    else __import__("json").dumps(tc["args"])
                                ),
                            },
                        }
                        for tc in msg.tool_calls
                    ]
                openai_messages.append(ai_msg)
            elif msg.type == "tool":
                openai_messages.append({
                    "role": "tool",
                    "content": msg.content,
                    "tool_call_id": msg.tool_call_id,
                })
            else:  # noqa:ignore - exhaustive type dispatch
                raise SystemOperationException(f"Unknown message type: {msg.type}")

        return openai_messages

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Synchronous generation - not supported, use async."""
        raise NotImplementedError(
            "MeltingChatModel only supports async operations. Use agenerate() or astream()."
        )

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """
        Async generation with full LLMManager middleware.

        This is called when not streaming. It:
        1. Checks quota via LLMManager
        2. Applies rate limiting
        3. Makes the API call
        4. Tracks usage
        """
        from melting.core.llm import LLMMessage, get_llm_manager

        user_id = get_current_user_id()
        if not user_id:
            raise SystemOperationException("No user context available for chat model")

        # Convert to LLMMessage format
        llm_messages = []
        for msg in messages:
            if msg.type == "system":
                llm_messages.append(LLMMessage(role="system", content=msg.content))
            elif msg.type == "human":
                llm_messages.append(LLMMessage(role="user", content=msg.content))
            elif msg.type == "ai":
                tool_calls = None
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    tool_calls = [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": (
                                    tc["args"] if isinstance(tc["args"], str)
                                    else __import__("json").dumps(tc["args"])
                                ),
                            },
                        }
                        for tc in msg.tool_calls
                    ]
                llm_messages.append(LLMMessage(
                    role="assistant",
                    content=msg.content or "",
                    tool_calls=tool_calls,
                ))
            elif msg.type == "tool":
                llm_messages.append(LLMMessage(
                    role="tool",
                    content=msg.content,
                    tool_call_id=msg.tool_call_id,
                ))
            else:  # noqa:ignore - exhaustive type dispatch
                raise SystemOperationException(f"Unknown message type: {msg.type}")

        # Use LLMManager for full middleware chain
        llm_manager = get_llm_manager()
        response = await llm_manager.chat(
            user_id=user_id,
            messages=llm_messages,
            model=self.model,
            temperature=self.temperature,
            tools=self.tools,
            tool_choice=self.tool_choice,
            context_label=self.context_label,
        )

        # Convert response to LangChain format
        tool_calls = []
        if response.message.tool_calls:
            import json
            for tc in response.message.tool_calls:
                args = tc["function"]["arguments"]
                try:
                    parsed_args = json.loads(args) if args.strip() else {}
                except json.JSONDecodeError:
                    app_logger.warning(f"Failed to parse tool arguments: {args!r}")
                    parsed_args = {}

                tool_calls.append({
                    "id": tc["id"],
                    "name": tc["function"]["name"],
                    "args": parsed_args,
                })

        ai_message = AIMessage(
            content=response.message.content,
            tool_calls=tool_calls,
            response_metadata={
                "model": response.model,
                "finish_reason": response.finish_reason,
                "usage": response.usage,
            },
        )

        return ChatResult(
            generations=[ChatGeneration(message=ai_message)],
            llm_output={"model": response.model, "usage": response.usage},
        )

    async def _astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        """
        Async streaming that emits proper LangGraph events.

        This method:
        1. PRE-CALL: Checks quota and applies rate limiting via LLMManager
        2. STREAM: Uses OpenAI API directly for streaming
        3. POST-CALL: Tracks actual usage via LLMManager

        The streaming enables LangGraph's astream_events() to emit
        "on_chat_model_stream" events that the UI uses for real-time display.
        """
        import json
        from openai import AsyncOpenAI

        from melting.core.llm import get_llm_manager
        from melting.core.llm.llm_manager import calculate_cost_cents
        from melting.core.usage_tracking.llm_usage_tracker import llm_usage_tracker

        user_id = get_current_user_id()
        if not user_id:
            raise SystemOperationException("No user context available for chat model")

        llm_manager = get_llm_manager()

        # PRE-CALL: Quota check (estimate based on message length)
        estimated_tokens = sum(len(str(m.content)) // 4 for m in messages) + 500
        await llm_usage_tracker.check_quota_available(estimated_tokens, user_id)

        # PRE-CALL: Rate limiting
        await llm_manager.rate_limiter.acquire_for_user(user_id)

        # Convert messages to OpenAI format
        openai_messages = self._convert_messages_to_openai(messages)

        # Prepare request kwargs
        request_kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": openai_messages,
            "temperature": self.temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }

        if self.tools:
            request_kwargs["tools"] = self.tools
        if self.tool_choice:
            request_kwargs["tool_choice"] = self.tool_choice

        # STREAM: Use OpenAI client directly for streaming
        client = AsyncOpenAI(timeout=60.0)
        response = await client.chat.completions.create(**request_kwargs)

        # Track content and tool calls for final message
        full_content = ""
        tool_calls_by_index: Dict[int, Dict[str, Any]] = {}
        usage_data: Optional[Dict[str, int]] = None
        finish_reason: Optional[str] = None

        async for chunk in response:
            # Extract usage from final chunk
            if chunk.usage:
                usage_data = {
                    "input_tokens": chunk.usage.prompt_tokens,
                    "output_tokens": chunk.usage.completion_tokens,
                    "total_tokens": chunk.usage.total_tokens,
                }

            if not chunk.choices:
                continue

            choice = chunk.choices[0]
            delta = choice.delta

            if choice.finish_reason:
                finish_reason = choice.finish_reason

            # Handle content streaming
            if delta.content:
                full_content += delta.content
                chunk_msg = AIMessageChunk(content=delta.content)
                yield ChatGenerationChunk(message=chunk_msg)

            # Handle tool call streaming
            if delta.tool_calls:
                for tc in delta.tool_calls:
                    idx = tc.index

                    if idx not in tool_calls_by_index:
                        tool_calls_by_index[idx] = {
                            "id": tc.id or "",
                            "name": tc.function.name if tc.function else "",
                            "arguments": "",
                        }

                    if tc.id:
                        tool_calls_by_index[idx]["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            tool_calls_by_index[idx]["name"] = tc.function.name
                        if tc.function.arguments:
                            tool_calls_by_index[idx]["arguments"] += tc.function.arguments

        # Build final tool_calls list
        final_tool_calls = []
        if tool_calls_by_index:
            for idx in sorted(tool_calls_by_index.keys()):
                tc_data = tool_calls_by_index[idx]
                try:
                    parsed_args = json.loads(tc_data["arguments"]) if tc_data["arguments"] else {}
                except json.JSONDecodeError:
                    app_logger.warning(f"Failed to parse streamed tool arguments: {tc_data['arguments']!r}")
                    parsed_args = {}

                final_tool_calls.append({
                    "id": tc_data["id"],
                    "name": tc_data["name"],
                    "args": parsed_args,
                })

            # Emit final chunk with tool calls
            final_chunk = AIMessageChunk(
                content="",
                tool_calls=final_tool_calls,
                response_metadata={
                    "finish_reason": finish_reason or "tool_calls",
                },
            )
            yield ChatGenerationChunk(message=final_chunk)

        # POST-CALL: Track actual usage
        if usage_data:
            cost_cents = calculate_cost_cents(
                self.model,
                usage_data["input_tokens"],
                usage_data["output_tokens"],
            )
            await llm_usage_tracker.track_usage(
                operation_type=self.context_label.lower(),
                units_used=usage_data["total_tokens"],
                user_id=user_id,
                resource_type="llm_call",
                metadata={
                    "model": self.model,
                    "prompt_tokens": usage_data["input_tokens"],
                    "completion_tokens": usage_data["output_tokens"],
                    "cost_cents": cost_cents,
                    "context_label": self.context_label,
                    "streaming": True,
                },
            )

    def _stream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        """Synchronous streaming - not supported, use async."""
        raise NotImplementedError(
            "MeltingChatModel only supports async operations. Use astream()."
        )

    def bind_tools(
        self,
        tools: List[Any],
        tool_choice: Optional[Union[str, Dict[str, Any]]] = "auto",
        **kwargs: Any,
    ) -> "MeltingChatModel":
        """
        Bind tools to the model for function calling.

        Args:
            tools: LangChain tools or OpenAI-format tool definitions
            tool_choice: Tool selection strategy ("auto", "none", "required", or specific)

        Returns:
            New MeltingChatModel instance with tools bound
        """
        from melting.core.llm import convert_tools_to_openai_format

        # Convert LangChain tools to OpenAI format
        openai_tools = convert_tools_to_openai_format(tools)

        # Return new instance with tools
        return MeltingChatModel(
            model=self.model,
            temperature=self.temperature,
            context_label=self.context_label,
            tools=openai_tools,
            tool_choice=tool_choice,
        )
