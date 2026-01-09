"""
LangChain Chat Model Wrapper for LLMManager.

Provides a LangChain-compatible interface that enables LangGraph's
astream_events() while using our centralized LLMManager for quota,
rate limiting, and usage tracking.

Why This Exists:
    LangGraph requires a BaseChatModel subclass to emit "on_chat_model_stream"
    events. This wrapper bridges that gap by:
    1. Implementing BaseChatModel so LangGraph recognizes it
    2. Delegating to LLMManager for quota, rate limiting, and tracking
    3. Yielding responses as chunks for LangGraph compatibility

Note:
    This is not true token-by-token streaming. The full response is fetched
    first via LLMManager, then yielded as a single chunk. The frontend can
    simulate typing animation if desired.
"""

from typing import Any, AsyncIterator, Dict, Iterator, List, Optional, Union

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from melting_v2.core.auth.user_context import get_current_user_id
from melting_v2.core.exceptions import SystemOperationException


class MeltingChatModel(BaseChatModel):
    """
    LangChain-compatible chat model that wraps LLMManager.

    This class implements the BaseChatModel interface so that LangGraph
    can recognize it and emit events via astream_events(). All LLM calls
    go through LLMManager which provides:
    - Pre-call quota checking
    - Per-user rate limiting
    - Post-call usage tracking
    - Provider abstraction

    Usage:
        chat_model = MeltingChatModel(
            context_label="COMPANY_EXPERT",
        )
        model_with_tools = chat_model.bind_tools(langchain_tools)
        response = await model_with_tools.ainvoke(messages)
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
        from melting_v2.core.llm import (
            convert_langchain_to_llm_messages,
            convert_llm_to_langchain_response,
            get_llm_manager,
        )

        user_id = get_current_user_id()
        if not user_id:
            raise SystemOperationException("No user context available for chat model")

        # Convert LangChain messages to LLMMessage format
        llm_messages = convert_langchain_to_llm_messages(messages)

        # Use LLMManager for full middleware chain
        response = await get_llm_manager().chat(
            user_id=user_id,
            messages=llm_messages,
            model=self.model,
            temperature=self.temperature,
            tools=self.tools,
            tool_choice=self.tool_choice,
            context_label=self.context_label,
        )

        # Convert response to LangChain format
        ai_message = convert_llm_to_langchain_response(response)

        # Debug: log what LLM returned
        from melting_v2.core.infrastructure.logging import app_logger
        has_tools = hasattr(ai_message, 'tool_calls') and ai_message.tool_calls
        tool_names = [tc['name'] for tc in ai_message.tool_calls] if has_tools else []
        content_len = len(ai_message.content) if ai_message.content else 0
        app_logger.info(
            f"[{self.context_label}] LLM response: tool_calls={tool_names}, content_len={content_len}"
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
        Async streaming for LangGraph compatibility.

        Delegates to _agenerate() and yields the response as a single chunk.
        This preserves the provider abstraction while still enabling LangGraph's
        astream_events() to emit "on_chat_model_stream" events.

        Note: This is not true token-by-token streaming. The full response is
        fetched first, then yielded. The frontend can simulate typing if desired.
        """
        result = await self._agenerate(messages, stop, run_manager, **kwargs)
        message = result.generations[0].message

        yield ChatGenerationChunk(
            message=AIMessageChunk(
                content=message.content,
                tool_calls=message.tool_calls if hasattr(message, "tool_calls") else None,
                response_metadata=message.response_metadata if hasattr(message, "response_metadata") else None,
            )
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
        from melting_v2.core.infrastructure.logging import app_logger
        from melting_v2.core.llm import convert_tools_to_openai_format

        # Convert LangChain tools to OpenAI format
        openai_tools = convert_tools_to_openai_format(tools)

        # Debug: log tools being bound
        tool_names = [t["function"]["name"] for t in openai_tools]
        app_logger.info(f"[{self.context_label}] Binding tools: {tool_names}")

        # Return new instance with tools
        return MeltingChatModel(
            model=self.model,
            temperature=self.temperature,
            context_label=self.context_label,
            tools=openai_tools,
            tool_choice=tool_choice,
        )
