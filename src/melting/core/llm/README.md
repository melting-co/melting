# LLM Abstraction Layer

Unified interface for all LLM calls with quota checking, rate limiting, usage tracking, and provider abstraction.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      LangGraph Agents                        │
│                            ↓                                 │
├─────────────────────────────────────────────────────────────┤
│  MeltingChatModel (langchain_wrapper.py)                    │
│  - BaseChatModel subclass for LangGraph compatibility       │
│  - Enables astream_events() token streaming                 │
│  - Routes through LLMManager for middleware                 │
│                            ↓                                 │
├─────────────────────────────────────────────────────────────┤
│  LLMManager (llm_manager.py)                                │
│  - Primary interface for all LLM calls                      │
│  - Pre-call: quota check, rate limiting                     │
│  - Post-call: usage tracking                                │
│                            ↓                                 │
├─────────────────────────────────────────────────────────────┤
│  LLMProvider (providers/base.py)                            │
│  - Abstract interface for provider implementations          │
│  - OpenAIProvider (providers/openai_provider.py)            │
│  - Future: AnthropicProvider, etc.                          │
│                            ↓                                 │
├─────────────────────────────────────────────────────────────┤
│                     External LLM APIs                        │
└─────────────────────────────────────────────────────────────┘
```

## Components

### LLMManager

Central manager for all LLM calls. Provides middleware chain:

1. **Pre-call quota check** - Prevents over-budget usage
2. **Per-user rate limiting** - Fair access across users
3. **Provider call** - Delegates to configured provider
4. **Post-call usage tracking** - Records actual token usage

```python
from melting.core.llm import get_llm_manager, LLMMessage

llm_manager = get_llm_manager()

# Standard chat
response = await llm_manager.chat(
    user_id="user_123",
    messages=[LLMMessage(role="user", content="Hello")],
    model="gpt-4o",
    context_label="COMPANY_EXPERT",
)

# Structured output with Pydantic validation
result = await llm_manager.structured(
    user_id="user_123",
    messages=[LLMMessage(role="user", content="Extract job data...")],
    response_format=JobExtractionResult,
    model="gpt-4o-mini",
    context_label="CAREER_SCRAPER",
)
```

### MeltingChatModel

LangChain `BaseChatModel` wrapper that enables LangGraph streaming events.

**Why it exists:** LangGraph's `astream_events()` only emits `on_chat_model_stream` events when it detects a `BaseChatModel`. `LLMManager.chat()` returns complete responses without streaming events. This wrapper bridges that gap.

```python
from melting.core.llm import MeltingChatModel

# Used in agent nodes
chat_model = MeltingChatModel(
    model="gpt-4o",
    temperature=0.3,
    context_label="COMPANY_EXPERT",
)
model_with_tools = chat_model.bind_tools(tools)

# LangGraph can now stream tokens via astream_events()
ai_message = await model_with_tools.ainvoke(messages)
```

### LLMProvider

Abstract base class for provider implementations. Currently supports OpenAI.

```python
from melting.core.llm.providers.base import LLMProvider

class LLMProvider(ABC):
    @abstractmethod
    async def chat_completion(self, messages, model, ...) -> LLMResponse:
        pass

    @abstractmethod
    async def structured_output(self, messages, response_format, ...) -> Tuple[T, Dict]:
        pass
```

## How It Works

Both `_agenerate()` and `_astream()` delegate to `LLMManager.chat()`:

```
MeltingChatModel._agenerate() or _astream()
    → LLMManager.chat()
        → Quota check
        → Rate limiting
        → OpenAIProvider.chat_completion()
        → Usage tracking
```

The `_astream()` method yields the complete response as a single chunk for LangGraph
compatibility. This is not true token-by-token streaming - the frontend can simulate
typing animation if desired.

## Message Format

Provider-agnostic message format used internally:

```python
class LLMMessage(BaseModel):
    role: str           # "user" | "assistant" | "system" | "tool"
    content: str
    name: Optional[str]              # Tool name for tool responses
    tool_calls: Optional[List[Dict]] # For assistant function calls
    tool_call_id: Optional[str]      # For tool responses
```

## Conversion Utilities

Convert between LangChain and internal formats:

```python
from melting.core.llm import (
    convert_langchain_to_llm_messages,  # LangChain → LLMMessage
    convert_llm_to_langchain_response,  # LLMResponse → AIMessage
    convert_tools_to_openai_format,     # BaseTool → OpenAI format
)
```

## Cost Calculation

Automatic cost tracking based on model and token usage:

```python
from melting.core.llm import calculate_cost_cents

cost = calculate_cost_cents("gpt-4o", input_tokens=1000, output_tokens=500)
# Returns cost in cents (USD)
```

Supported models with pricing (as of 2025-01):
- `gpt-4o`: $2.50/1M input, $10.00/1M output
- `gpt-4o-mini`: $0.15/1M input, $0.60/1M output
- `gpt-4-turbo`: $10.00/1M input, $30.00/1M output
- `gpt-4`: $30.00/1M input, $60.00/1M output
- `gpt-3.5-turbo`: $0.50/1M input, $1.50/1M output

## Adding a New Provider

1. Create `providers/anthropic_provider.py`:

```python
from melting.core.llm.providers.base import LLMProvider

class AnthropicProvider(LLMProvider):
    async def chat_completion(self, messages, ...) -> LLMResponse:
        # Convert messages to Anthropic format
        # Call Anthropic API
        # Convert response to LLMResponse
        pass

    async def structured_output(self, messages, response_format, ...) -> Tuple[T, Dict]:
        pass
```

2. Update `LLMManager.__init__()` to select provider based on config

## Testing

Tests are in `tests/module/test_llm_manager.py`. Key test patterns:

```python
# Mock the provider for unit tests
mock_provider = MagicMock()
mock_provider.chat_completion = AsyncMock(return_value=...)

manager = LLMManager(provider=mock_provider)

# Mock the usage tracker
with patch("melting.core.llm.llm_manager.llm_usage_tracker") as mock_tracker:
    mock_tracker.check_quota_available = AsyncMock()
    mock_tracker.track_usage = AsyncMock()

    response = await manager.chat(...)
```

## Future Improvements

1. **Recording/Playback** - Similar to datalynx pattern for deterministic test playback

2. **Additional Providers** - Anthropic, local models, etc.
