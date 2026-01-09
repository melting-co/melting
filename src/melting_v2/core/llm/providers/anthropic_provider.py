"""
Anthropic Claude Provider for LLM interface.

Supports Claude models with native web search tool.

Server-side tools:
- web_search_20250305: Search the web for information
"""
import asyncio
import json
import os
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple, Type, TypeVar, Union

import anthropic
from pydantic import BaseModel

from melting_v2.core.exceptions import (
    RateLimitException,
    SystemOperationException,
    ValidationException,
)
from melting_v2.core.infrastructure.client_rate_limiter import InMemoryRateLimiter
from melting_v2.core.infrastructure.logging import app_logger
from melting_v2.core.llm.providers.base import LLMProvider

if TYPE_CHECKING:
    from melting_v2.core.llm.llm_manager import LLMMessage, LLMResponse

T = TypeVar("T", bound=BaseModel)


class AnthropicProvider(LLMProvider):
    """
    Anthropic Claude implementation of LLM provider.

    Supports Claude's native server-side tools:
    - web_search: Real-time web search across the internet
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_model: str = "claude-sonnet-4-20250514",
        enable_web_search: bool = True,
        max_web_searches: int = 5,
    ):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValidationException("ANTHROPIC_API_KEY not configured")

        self._client: Optional[anthropic.AsyncAnthropic] = None
        self._client_loop: Optional[asyncio.AbstractEventLoop] = None
        self.default_model = default_model
        self.enable_web_search = enable_web_search
        self.max_web_searches = max_web_searches

        # Global rate limiter for Anthropic API key (1000 RPM)
        self._rate_limiter = InMemoryRateLimiter(
            max_requests_per_window=1000,
            window_seconds=60,
        )

    @property
    def client(self) -> anthropic.AsyncAnthropic:
        """
        Lazy-initialize client, recreating if event loop changed.

        This handles server hot-reloads where the event loop changes
        but the singleton provider persists.
        """
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        # Recreate client if loop changed or client doesn't exist
        if self._client is None or self._client_loop != current_loop:
            self._client = anthropic.AsyncAnthropic(
                api_key=self.api_key,
                timeout=600.0,  # 10 min timeout for web search (can take minutes)
            )
            self._client_loop = current_loop

        return self._client

    def _get_server_tools(self) -> List[Dict[str, Any]]:
        """
        Get server-side tool definitions for web search.

        These are Anthropic's native tools that run on their servers.
        """
        tools = []

        if self.enable_web_search:
            tools.append({
                "type": "web_search_20250305",
                "name": "web_search",
                "max_uses": self.max_web_searches,
            })

        return tools

    async def chat_completion(
        self,
        messages: List["LLMMessage"],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        tools: Optional[List[Dict]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
    ) -> "LLMResponse":
        """
        Chat completion via Anthropic Claude API.

        Automatically includes web_search and web_fetch server tools
        alongside any custom tools provided.
        """

        model = model or self.default_model

        # Build messages in Anthropic format
        anthropic_messages, system_prompt = self._convert_messages(messages)

        # Combine server tools with custom tools
        all_tools = self._get_server_tools()
        if tools:
            # Convert custom tools to Anthropic format
            for tool in tools:
                if tool.get("type") == "function":
                    all_tools.append({
                        "name": tool["function"]["name"],
                        "description": tool["function"]["description"],
                        "input_schema": tool["function"]["parameters"],
                    })
                else:
                    all_tools.append(tool)

        params: Dict[str, Any] = {
            "model": model,
            "messages": anthropic_messages,
            "max_tokens": max_tokens or 4096,
        }

        if system_prompt:
            params["system"] = system_prompt

        if temperature is not None:
            params["temperature"] = temperature

        if all_tools:
            params["tools"] = all_tools

        if tool_choice:
            params["tool_choice"] = self._convert_tool_choice(tool_choice)

        for attempt in range(3):
            try:
                await self._rate_limiter.acquire()
                response = await self.client.messages.create(**params)
                return self._parse_response(response, model)
            except anthropic.RateLimitError as e:
                if attempt == 2:
                    retry_after = e.response.headers.get("retry-after")
                    raise RateLimitException(
                        "Anthropic rate limit exceeded",
                        retry_after=int(retry_after) if retry_after else None,
                    )
                app_logger.warning(f"Anthropic rate limited, retrying ({attempt + 1}/3)")
                await asyncio.sleep(2 ** attempt)
            except anthropic.InternalServerError as e:
                if attempt == 2:
                    raise SystemOperationException("Anthropic server error", e)
                app_logger.warning(f"Anthropic server error, retrying ({attempt + 1}/3)")
                await asyncio.sleep(2 ** attempt)
            except anthropic.AuthenticationError:
                raise ValidationException("Anthropic API key invalid")
            except anthropic.BadRequestError as e:
                raise ValidationException(f"Anthropic bad request: {e.message}")
            except anthropic.APIError as e:
                raise SystemOperationException("Anthropic API error", e)

    async def structured_output(
        self,
        messages: List["LLMMessage"],
        response_format: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> Tuple[T, Dict[str, int]]:
        """
        Structured output using tool-based extraction.

        Claude doesn't have native structured output like OpenAI, so we use
        a tool call to extract structured data.
        """

        model = model or self.default_model

        # Create a tool from the Pydantic schema
        schema = response_format.model_json_schema()
        extraction_tool = {
            "name": "extract_structured_data",
            "description": f"Extract {response_format.__name__} from the content",
            "input_schema": schema,
        }

        # Build messages with instruction to use the tool
        anthropic_messages, system_prompt = self._convert_messages(messages)

        # Add instruction to use the extraction tool
        system_with_instruction = (system_prompt or "") + (
            f"\n\nYou must use the extract_structured_data tool to provide your response "
            f"in the {response_format.__name__} format."
        )

        params: Dict[str, Any] = {
            "model": model,
            "messages": anthropic_messages,
            "max_tokens": 4096,
            "system": system_with_instruction,
            "tools": [extraction_tool],
            "tool_choice": {"type": "tool", "name": "extract_structured_data"},
        }

        if temperature is not None:
            params["temperature"] = temperature

        for attempt in range(3):
            try:
                await self._rate_limiter.acquire()
                response = await self.client.messages.create(**params)

                # Extract tool input from response
                tool_use_block = None
                for block in response.content:
                    if block.type == "tool_use" and block.name == "extract_structured_data":
                        tool_use_block = block
                        break

                if not tool_use_block:
                    raise SystemOperationException(
                        "Claude did not return structured data"
                    )

                # Parse and validate with Pydantic
                result = response_format.model_validate(tool_use_block.input)

                usage = {
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                    "total_tokens": response.usage.input_tokens + response.usage.output_tokens,
                }

                return result, usage
            except anthropic.RateLimitError as e:
                if attempt == 2:
                    retry_after = e.response.headers.get("retry-after")
                    raise RateLimitException(
                        "Anthropic rate limit exceeded",
                        retry_after=int(retry_after) if retry_after else None,
                    )
                app_logger.warning(f"Anthropic rate limited, retrying ({attempt + 1}/3)")
                await asyncio.sleep(2 ** attempt)
            except anthropic.InternalServerError as e:
                if attempt == 2:
                    raise SystemOperationException("Anthropic server error", e)
                app_logger.warning(f"Anthropic server error, retrying ({attempt + 1}/3)")
                await asyncio.sleep(2 ** attempt)
            except anthropic.AuthenticationError:
                raise ValidationException("Anthropic API key invalid")
            except anthropic.BadRequestError as e:
                raise ValidationException(f"Anthropic bad request: {e.message}")
            except anthropic.APIError as e:
                raise SystemOperationException("Anthropic API error", e)
            except SystemOperationException:
                raise

    def _convert_messages(
        self,
        messages: List["LLMMessage"]
    ) -> Tuple[List[Dict], Optional[str]]:
        """
        Convert internal messages to Anthropic format.

        Anthropic uses a separate system parameter, so we extract it.
        """
        anthropic_messages = []
        system_prompt = None

        for msg in messages:
            if msg.role == "system":
                # Accumulate system messages
                if system_prompt:
                    system_prompt += "\n\n" + msg.content
                else:
                    system_prompt = msg.content
                continue

            role = msg.role
            if role == "assistant" and msg.tool_calls:
                # Assistant message with tool calls
                content = []
                if msg.content:
                    content.append({"type": "text", "text": msg.content})

                for tc in msg.tool_calls:
                    content.append({
                        "type": "tool_use",
                        "id": tc["id"],
                        "name": tc["function"]["name"],
                        "input": self._parse_tool_args(tc["function"]["arguments"]),
                    })

                anthropic_messages.append({
                    "role": "assistant",
                    "content": content,
                })

            elif role == "tool":
                # Tool result message
                anthropic_messages.append({
                    "role": "user",
                    "content": [{
                        "type": "tool_result",
                        "tool_use_id": msg.tool_call_id,
                        "content": msg.content,
                    }],
                })

            else:
                # Regular user or assistant message
                anthropic_messages.append({
                    "role": role,
                    "content": msg.content,
                })

        return anthropic_messages, system_prompt

    def _parse_tool_args(self, arguments: str) -> Dict:
        """Parse tool arguments from JSON string."""
        try:
            return json.loads(arguments) if arguments.strip() else {}
        except json.JSONDecodeError:
            app_logger.warning(f"Failed to parse tool arguments: {arguments!r}")
            return {}

    def _convert_tool_choice(
        self,
        tool_choice: Union[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Convert OpenAI-style tool_choice to Anthropic format."""
        if tool_choice == "auto":
            return {"type": "auto"}
        elif tool_choice == "none":
            return {"type": "none"}
        elif tool_choice == "required":
            return {"type": "any"}
        elif isinstance(tool_choice, dict):
            # Specific tool selection
            if "function" in tool_choice:
                return {"type": "tool", "name": tool_choice["function"]["name"]}
            return tool_choice
        return {"type": "auto"}

    def _parse_response(
        self,
        response: Any,
        model: str
    ) -> "LLMResponse":
        """
        Parse Anthropic response to internal format.

        Handles both regular responses and responses with server tool results
        (web_search_tool_result, url_fetch_tool_result).
        """
        from melting_v2.core.llm.llm_manager import LLMMessage, LLMResponse

        # Extract content and tool calls
        content_parts = []
        tool_calls = []

        for block in response.content:
            if block.type == "text":
                content_parts.append(block.text)

            elif block.type == "tool_use":
                # Custom tool call (not server tool)
                tool_calls.append({
                    "id": block.id,
                    "type": "function",
                    "function": {
                        "name": block.name,
                        "arguments": json.dumps(block.input),
                    },
                })

            elif block.type == "server_tool_use":
                # Server-side tool (web_search, web_fetch) being invoked
                # This indicates the model is using the tool - results come in separate blocks
                app_logger.debug(f"Server tool use: {block.name}")

            elif block.type == "web_search_tool_result":
                # Results from web search - these are handled by Claude internally
                # The search results inform the model's response
                app_logger.debug("Web search completed with results")

        # Build response content
        content = "\n".join(content_parts) if content_parts else ""

        # Determine finish reason
        finish_reason = response.stop_reason
        if finish_reason == "tool_use":
            finish_reason = "tool_calls"
        elif finish_reason == "end_turn":
            finish_reason = "stop"

        # Calculate cost
        cost_cents = self._calculate_cost(
            model,
            response.usage.input_tokens,
            response.usage.output_tokens
        )

        return LLMResponse(
            message=LLMMessage(
                role="assistant",
                content=content,
                tool_calls=tool_calls if tool_calls else None,
            ),
            usage={
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens,
            },
            model=model,
            finish_reason=finish_reason,
            cost_cents=cost_cents,
        )

    def _calculate_cost(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int
    ) -> float:
        """
        Calculate cost in cents for Claude models.

        Pricing as of 2025-01 (per million tokens):
        - claude-sonnet-4: $3 input, $15 output
        - claude-opus-4: $15 input, $75 output
        - claude-3-5-sonnet: $3 input, $15 output
        - claude-3-opus: $15 input, $75 output
        - claude-3-haiku: $0.25 input, $1.25 output

        Web search adds ~$0.01 per search (included in token costs via
        search result tokens)
        """
        # Pricing per million tokens (input, output)
        claude_pricing = {
            "claude-sonnet-4": (3.00, 15.00),
            "claude-opus-4": (15.00, 75.00),
            "claude-3-5-sonnet": (3.00, 15.00),
            "claude-3-opus": (15.00, 75.00),
            "claude-3-sonnet": (3.00, 15.00),
            "claude-3-haiku": (0.25, 1.25),
        }

        for model_prefix, (input_price, output_price) in claude_pricing.items():
            if model.startswith(model_prefix):
                input_cost = (input_tokens / 1_000_000) * input_price * 100
                output_cost = (output_tokens / 1_000_000) * output_price * 100
                return round(input_cost + output_cost, 4)

        app_logger.warning(f"Unknown Claude model for pricing: {model}")
        return 0.0
