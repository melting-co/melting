import asyncio
import os
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar, Union

import httpx
from openai import AsyncOpenAI
from pydantic import BaseModel

from melting.core.exceptions import SystemOperationException, ValidationException
from melting.core.llm.llm_manager import LLMMessage, LLMResponse, calculate_cost_cents
from melting.core.llm.providers.base import LLMProvider

T = TypeVar("T", bound=BaseModel)


class OpenAIProvider(LLMProvider):
    """OpenAI implementation of LLM provider."""

    def __init__(self, api_key: Optional[str] = None, default_model: str = "gpt-4o"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValidationException("OPENAI_API_KEY not configured")

        self._client: Optional[AsyncOpenAI] = None
        self._client_loop: Optional[asyncio.AbstractEventLoop] = None
        self.default_model = default_model

    @property
    def client(self) -> AsyncOpenAI:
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
            self._client = AsyncOpenAI(
                api_key=self.api_key,
                timeout=httpx.Timeout(60.0, connect=10.0),
            )
            self._client_loop = current_loop

        return self._client

    async def chat_completion(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        tools: Optional[List[Dict]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        """Standard chat completion via OpenAI."""
        model = model or self.default_model

        openai_messages = [self._to_openai_message(m) for m in messages]

        params: Dict[str, Any] = {
            "model": model,
            "messages": openai_messages,
        }
        if temperature is not None:
            params["temperature"] = temperature
        if tools:
            params["tools"] = tools
        if tool_choice:
            params["tool_choice"] = tool_choice
        if max_tokens:
            params["max_tokens"] = max_tokens

        try:
            response = await self.client.chat.completions.create(**params)
            return self._parse_response(response, model)
        except Exception as e:
            raise SystemOperationException("OpenAI chat completion failed", e)

    async def structured_output(
        self,
        messages: List[LLMMessage],
        response_format: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> Tuple[T, Dict[str, int]]:
        """Structured output using OpenAI's beta.chat.completions.parse."""
        model = model or self.default_model
        openai_messages = [self._to_openai_message(m) for m in messages]

        params: Dict[str, Any] = {
            "model": model,
            "messages": openai_messages,
            "response_format": response_format,
        }
        if temperature is not None:
            params["temperature"] = temperature

        try:
            response = await self.client.beta.chat.completions.parse(**params)

            if response.choices[0].message.refusal:
                raise SystemOperationException(
                    "OpenAI refused to generate structured output"
                )

            usage = {
                "input_tokens": response.usage.prompt_tokens,
                "output_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }
            return response.choices[0].message.parsed, usage
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("OpenAI structured output failed", e)

    def _to_openai_message(self, msg: LLMMessage) -> Dict:
        """Convert internal message to OpenAI format."""
        result: Dict[str, Any] = {"role": msg.role, "content": msg.content}
        if msg.name:
            result["name"] = msg.name
        if msg.tool_calls:
            result["tool_calls"] = msg.tool_calls
        if msg.tool_call_id:
            result["tool_call_id"] = msg.tool_call_id
        return result

    def _parse_response(self, response: Any, model: str) -> LLMResponse:
        """Parse OpenAI response to internal format."""
        choice = response.choices[0]
        usage = response.usage

        tool_calls = None
        if choice.message.tool_calls:
            tool_calls = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in choice.message.tool_calls
            ]

        return LLMResponse(
            message=LLMMessage(
                role=choice.message.role,
                content=choice.message.content or "",
                tool_calls=tool_calls,
            ),
            usage={
                "input_tokens": usage.prompt_tokens,
                "output_tokens": usage.completion_tokens,
                "total_tokens": usage.total_tokens,
            },
            model=model,
            finish_reason=choice.finish_reason,
            cost_cents=calculate_cost_cents(
                model, usage.prompt_tokens, usage.completion_tokens
            ),
        )
