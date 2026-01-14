from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple, Type, TypeVar, Union

from pydantic import BaseModel

if TYPE_CHECKING:
    from melting_v2.core.llm.llm_manager import LLMMessage, LLMResponse

T = TypeVar("T", bound=BaseModel)


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    All providers implement the same interface, enabling:
    - Provider switching via configuration
    - Consistent testing patterns
    """

    @abstractmethod
    async def chat_completion(
        self,
        messages: List["LLMMessage"],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        tools: Optional[List[Dict]] = None,
        tool_choice: Optional[Union[str, Dict[str, Any]]] = None,
        max_tokens: Optional[int] = None,
    ) -> "LLMResponse":
        """Standard chat completion."""
        pass

    @abstractmethod
    async def structured_output(
        self,
        messages: List["LLMMessage"],
        response_format: Type[T],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> Tuple[T, Dict[str, int]]:
        """
        Structured output with Pydantic validation.

        Returns:
            Tuple of (parsed result, usage dict)
        """
        pass
