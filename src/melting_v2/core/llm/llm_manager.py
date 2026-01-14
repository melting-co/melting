import json
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Type, TypeVar, Union

from pydantic import BaseModel

from melting_v2.core.exceptions import SystemOperationException
from melting_v2.core.usage_tracking.llm_usage_tracker import llm_usage_tracker
from melting_v2.infra.client_rate_limiter import PerUserRateLimiter
from melting_v2.infra.logging import app_logger

if TYPE_CHECKING:
    from melting_v2.core.llm.providers.base import LLMProvider

T = TypeVar("T", bound=BaseModel)


# =============================================================================
# Models
# =============================================================================


class LLMMessage(BaseModel):
    """Provider-agnostic message format."""

    role: str  # "user" | "assistant" | "system" | "tool"
    content: str
    name: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None  # For assistant function calls
    tool_call_id: Optional[str] = None  # For tool responses


class LLMResponse(BaseModel):
    """Standardized response from any provider."""

    message: LLMMessage
    usage: Dict[str, int]  # {"input_tokens": N, "output_tokens": N, "total_tokens": N}
    model: str
    finish_reason: str  # "stop" | "tool_calls" | "length"
    cost_cents: float  # Calculated from usage + pricing


# =============================================================================
# Pricing
# =============================================================================

# Pricing per 1M tokens (input, output)
# Last updated: 2025-01
# Sources: https://openai.com/api/pricing/, https://www.anthropic.com/pricing
# NOTE: Order matters! More specific prefixes must come before shorter ones
LLM_PRICING = {
    # OpenAI models
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4-turbo": (10.00, 30.00),
    "gpt-4": (30.00, 60.00),
    "gpt-3.5-turbo": (0.50, 1.50),
    # Claude models
    "claude-sonnet-4": (3.00, 15.00),
    "claude-opus-4": (15.00, 75.00),
    "claude-3-5-sonnet": (3.00, 15.00),
    "claude-3-opus": (15.00, 75.00),
    "claude-3-sonnet": (3.00, 15.00),
    "claude-3-haiku": (0.25, 1.25),
}

def calculate_cost_cents(model: str, input_tokens: int, output_tokens: int) -> float:
    """
    Calculate cost in cents for a given model and token usage.

    Args:
        model: Model name (e.g., "gpt-4o")
        input_tokens: Number of input/prompt tokens
        output_tokens: Number of output/completion tokens

    Returns:
        Cost in cents (USD)
    """
    for model_prefix, (input_price, output_price) in LLM_PRICING.items():
        if model.startswith(model_prefix):
            input_cost = (input_tokens / 1_000_000) * input_price * 100
            output_cost = (output_tokens / 1_000_000) * output_price * 100
            return round(input_cost + output_cost, 4)

    app_logger.warning(f"Unknown model for pricing: {model}")
    return 0.0


# =============================================================================
# LLM Manager
# =============================================================================


class LLMManager:
    """
    Unified LLM interface with rate limiting, quota checking, and usage tracking.

    This is the primary interface all application code should use for LLM calls.
    It provides:
    - Pre-call quota checking (prevents over-budget usage)
    - Per-user rate limiting (fair access across users)
    - Post-call usage tracking (for billing/analytics)
    - Provider abstraction (swap OpenAI for Anthropic without code changes)

    Usage:
        llm_manager = get_llm_manager()

        # Standard chat
        response = await llm_manager.chat(
            user_id="user_123",
            messages=[LLMMessage(role="user", content="Hello")],
            context_label="COMPANY_EXPERT"
        )

        # Structured output
        result = await llm_manager.structured(
            user_id="user_123",
            messages=[...],
            response_format=JobExtractionResult,
            context_label="CAREER_SCRAPER"
        )
    """

    def __init__(
        self,
        provider: Optional["LLMProvider"] = None,
        rate_limiter: Optional[PerUserRateLimiter] = None,
    ):
        if provider is None:
            from melting_v2.core.llm.providers.openai_provider import OpenAIProvider

            provider = OpenAIProvider()
        self.provider = provider

        self.rate_limiter = rate_limiter or PerUserRateLimiter(
            max_requests_per_window=20, window_seconds=60
        )

    async def chat(
        self,
        user_id: str,
        messages: List[LLMMessage],
        model: str = "gpt-4o",
        temperature: float = 0.3,
        tools: Optional[List] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
        context_label: str = "CHAT",
        estimated_tokens: int = 1000,
    ) -> LLMResponse:
        """
        Standard chat completion with full middleware chain.

        Args:
            user_id: User making the request (for quota + tracking)
            messages: Conversation messages
            model: Model to use (default: gpt-4o)
            temperature: Sampling temperature
            tools: OpenAI-format tool definitions for function calling
            tool_choice: Tool selection strategy. Can be:
                - "auto": Let model decide (default)
                - "none": Don't use tools
                - "required": Must use a tool
                - {"type": "function", "function": {"name": "..."}} to force specific tool
            max_tokens: Max completion tokens
            context_label: Label for tracking (e.g., "COMPANY_EXPERT", "WELCOME_MSG")
            estimated_tokens: Estimated total tokens for pre-call quota check.
                Rule of thumb: 4 chars ~ 1 token. Include both input and expected output.

        Returns:
            LLMResponse with message, usage, cost

        Raises:
            ValidationException: If quota exceeded
            SystemOperationException: If provider call fails
        """
        # PRE-CALL: Quota check
        await llm_usage_tracker.check_quota_available(estimated_tokens, user_id)

        # PRE-CALL: Per-user rate limit
        await self.rate_limiter.acquire_for_user(user_id)

        # CALL PROVIDER
        response = await self.provider.chat_completion(
            messages=messages,
            model=model,
            temperature=temperature,
            tools=tools,
            tool_choice=tool_choice,
            max_tokens=max_tokens,
        )

        # POST-CALL: Track usage with actual tokens
        await llm_usage_tracker.track_usage(
            operation_type=context_label.lower(),
            units_used=response.usage["total_tokens"],
            user_id=user_id,
            resource_type="llm_call",
            metadata={
                "model": model,
                "prompt_tokens": response.usage["input_tokens"],
                "completion_tokens": response.usage["output_tokens"],
                "cost_cents": response.cost_cents,
                "context_label": context_label,
            },
        )

        return response

    async def chat_untracked(
        self,
        messages: List[LLMMessage],
        model: str = "gpt-4o",
        temperature: float = 0.3,
        tools: Optional[List] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
        context_label: str = "UNTRACKED",
    ) -> LLMResponse:
        """
        Chat completion WITHOUT quota checking or usage tracking.

        Use for system operations (job extraction, news summarization) where
        we don't have a user to bill. Still applies rate limiting to protect
        against hitting provider limits.

        Args:
            messages: Conversation messages
            model: Model to use (default: gpt-4o)
            temperature: Sampling temperature
            tools: OpenAI-format tool definitions for function calling
            tool_choice: Tool selection strategy
            max_tokens: Max completion tokens
            context_label: Label for logging only

        Returns:
            LLMResponse with message, usage, cost
        """
        # Rate limit using a global key (not per-user)
        await self.rate_limiter.acquire_for_user("__system__")

        app_logger.debug(f"LLM untracked call: {context_label}, model={model}")

        # CALL PROVIDER (no quota check, no usage tracking)
        response = await self.provider.chat_completion(
            messages=messages,
            model=model,
            temperature=temperature,
            tools=tools,
            tool_choice=tool_choice,
            max_tokens=max_tokens,
        )

        return response

    async def structured(
        self,
        user_id: str,
        messages: List[LLMMessage],
        response_format: Type[T],
        model: str = "gpt-4o-mini",
        temperature: float = 0.0,
        context_label: str = "STRUCTURED",
        estimated_tokens: int = 2000,
    ) -> T:
        """
        Structured output with Pydantic validation.

        Args:
            user_id: User making the request
            messages: Conversation messages
            response_format: Pydantic model class for response validation
            model: Model to use (default: gpt-4o-mini - sufficient for structured
                extraction tasks and significantly cheaper than gpt-4o)
            temperature: Sampling temperature (default: 0.0 for determinism)
            context_label: Label for tracking (e.g., "JOB_EXTRACTION")
            estimated_tokens: Estimated total tokens for quota check.
                Rule of thumb: 4 chars ~ 1 token. Include both input and expected output.

        Returns:
            Parsed and validated Pydantic model instance

        Raises:
            ValidationException: If quota exceeded
            SystemOperationException: If provider call or parsing fails
        """
        # PRE-CALL: Quota check
        await llm_usage_tracker.check_quota_available(estimated_tokens, user_id)

        # PRE-CALL: Per-user rate limit
        await self.rate_limiter.acquire_for_user(user_id)

        # CALL PROVIDER - returns (result, usage)
        result, usage = await self.provider.structured_output(
            messages=messages,
            response_format=response_format,
            model=model,
            temperature=temperature,
        )

        # POST-CALL: Track usage with actual tokens
        cost_cents = calculate_cost_cents(
            model, usage["input_tokens"], usage["output_tokens"]
        )
        await llm_usage_tracker.track_usage(
            operation_type=context_label.lower(),
            units_used=usage["total_tokens"],
            user_id=user_id,
            resource_type="llm_call",
            metadata={
                "model": model,
                "prompt_tokens": usage["input_tokens"],
                "completion_tokens": usage["output_tokens"],
                "cost_cents": cost_cents,
                "context_label": context_label,
                "response_format": response_format.__name__,
            },
        )

        return result


# Global singleton
_llm_manager: Optional[LLMManager] = None


def get_llm_manager() -> LLMManager:
    """Get global LLMManager singleton."""
    global _llm_manager
    if _llm_manager is None:
        _llm_manager = LLMManager()
    return _llm_manager


# =============================================================================
# LangChain Conversion Helpers
# =============================================================================


def convert_langchain_to_llm_messages(messages: List[Any]) -> List[LLMMessage]:
    """
    Convert LangChain message format to LLMMessage format.

    Handles all LangChain message types:
    - SystemMessage -> system role
    - HumanMessage -> user role
    - AIMessage -> assistant role (with optional tool_calls)
    - ToolMessage -> tool role (with tool_call_id)

    Args:
        messages: List of LangChain BaseMessage instances

    Returns:
        List of LLMMessage instances
    """
    llm_messages = []

    for msg in messages:
        llm_msg = _convert_single_langchain_message(msg)
        llm_messages.append(llm_msg)

    return llm_messages


def _convert_single_langchain_message(msg: Any) -> LLMMessage:
    """Convert a single LangChain message to LLMMessage format."""
    from langchain_core.messages import (
        AIMessage,
        HumanMessage,
        SystemMessage,
        ToolMessage,
    )

    # SystemMessage -> system role
    if type(msg) is SystemMessage:
        return LLMMessage(role="system", content=msg.content)

    # HumanMessage -> user role
    if type(msg) is HumanMessage:
        return LLMMessage(role="user", content=msg.content)

    # AIMessage -> assistant role (with optional tool_calls)
    if type(msg) is AIMessage:
        tool_calls = []
        if msg.tool_calls:
            for tc in msg.tool_calls:
                tool_calls.append(
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc["args"]),
                        },
                    }
                )

        return LLMMessage(
            role="assistant",
            content=msg.content or "",
            tool_calls=tool_calls if tool_calls else None,
        )

    # ToolMessage -> tool role (with tool_call_id)
    if type(msg) is ToolMessage:
        return LLMMessage(
            role="tool",
            content=msg.content,
            tool_call_id=msg.tool_call_id,
            name=msg.name,
        )

    # Unknown type - fail fast
    raise SystemOperationException(f"Unknown message type: {type(msg)}")


def convert_llm_to_langchain_response(response: LLMResponse) -> Any:
    """
    Convert LLMResponse to LangChain AIMessage.

    Args:
        response: LLMResponse from LLMManager

    Returns:
        LangChain AIMessage
    """
    from langchain_core.messages import AIMessage

    tool_calls = []

    if response.message.tool_calls:
        for tc in response.message.tool_calls:
            arguments = tc["function"]["arguments"]
            try:
                args = json.loads(arguments) if arguments.strip() else {}
            except json.JSONDecodeError:
                app_logger.warning(f"Failed to parse tool arguments: {arguments!r}")
                args = {}

            tool_calls.append(
                {
                    "id": tc["id"],
                    "name": tc["function"]["name"],
                    "args": args,
                }
            )

    return AIMessage(
        content=response.message.content,
        tool_calls=tool_calls if tool_calls else [],
        response_metadata={
            "model": response.model,
            "finish_reason": response.finish_reason,
            "usage": response.usage,
        },
    )


def convert_tools_to_openai_format(tools: List[Any]) -> List[dict]:
    """
    Convert LangChain tools to OpenAI function format.

    Args:
        tools: List of LangChain BaseTool instances or dicts

    Returns:
        List of OpenAI-format tool definitions
    """
    openai_tools = []

    for tool in tools:
        tool_def = _convert_single_tool(tool)
        openai_tools.append(tool_def)

    return openai_tools


def _convert_single_tool(tool: Any) -> dict:
    """Convert a single tool to OpenAI format."""
    from langchain_core.tools import BaseTool

    # Already in dict format - pass through
    if type(tool) is dict:
        return tool

    # LangChain BaseTool - convert to OpenAI format
    if isinstance(tool, BaseTool):
        if not tool.args_schema:
            raise SystemOperationException(
                f"Tool '{tool.name}' missing args_schema"
            )
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.args_schema.model_json_schema(),
            },
        }

    # Unknown type - fail fast
    raise SystemOperationException(
        f"Unknown tool type: {type(tool)}. Expected BaseTool or dict."
    )
