# Plan: Fix LLM Provider Global Rate Limiting

## Problem Summary

Two issues with LLM provider rate limiting:

1. **No 429 response handling** - Providers catch all exceptions generically, burying rate limit errors as `SystemOperationException` (500) instead of `RateLimitException` (429)
2. **No global rate limiting** - Only per-user limiting exists (20 req/min per user). With many users, we could exceed OpenAI/Anthropic API key limits.

---

## Solution Design

### Fix 1: Add Specific Rate Limit Error Handling to Providers

**Files to modify:**
- `src/melting/core/llm/providers/openai_provider.py`
- `src/melting/core/llm/providers/anthropic_provider.py`

**Changes:**

1. Import `RateLimitException` from `melting.core.exceptions`
2. Catch `openai.RateLimitError` / `anthropic.RateLimitError` specifically
3. Extract `Retry-After` header from response
4. Re-raise as `RateLimitException` with retry_after value

**OpenAI Provider pattern:**
```python
import openai
from melting.core.exceptions import RateLimitException, SystemOperationException

try:
    response = await self.client.chat.completions.create(**params)
except openai.RateLimitError as e:
    retry_after = self._extract_retry_after(e.response.headers)
    raise RateLimitException("OpenAI rate limit exceeded", retry_after=retry_after)
except openai.APIError as e:
    raise SystemOperationException("OpenAI API call failed", e)
```

**Anthropic Provider pattern:**
```python
import anthropic
from melting.core.exceptions import RateLimitException, SystemOperationException

try:
    response = await self.client.messages.create(**params)
except anthropic.RateLimitError as e:
    retry_after = self._extract_retry_after(e.response.headers)
    raise RateLimitException("Anthropic rate limit exceeded", retry_after=retry_after)
except anthropic.BadRequestError as e:
    raise SystemOperationException("Anthropic API request failed", e)
except anthropic.APIError as e:
    raise SystemOperationException("Anthropic API call failed", e)
```

---

### Fix 2: Add Global Rate Limiting at Provider Level

**Files to modify:**
- `src/melting/core/llm/providers/openai_provider.py`
- `src/melting/core/llm/providers/anthropic_provider.py`

**Rationale:** Each provider has different rate limits (OpenAI Tier 1 = 500 RPM, Anthropic = 1000 RPM). Putting the global limit at the provider level allows provider-specific limits.

**OpenAI Provider:**
```python
from melting.core.infrastructure.client_rate_limiter import InMemoryRateLimiter

class OpenAIProvider(LLMProvider):
    def __init__(self, ...):
        # ...existing init...

        # OpenAI-specific global limit (Tier 1: 500 RPM)
        self._rate_limiter = InMemoryRateLimiter(
            max_requests_per_window=500,
            window_seconds=60
        )

    async def chat_completion(self, ...):
        await self._rate_limiter.acquire()  # Global limit before call
        return await self._call_with_retry(...)
```

**Anthropic Provider:**
```python
from melting.core.infrastructure.client_rate_limiter import InMemoryRateLimiter

class AnthropicProvider(LLMProvider):
    def __init__(self, ...):
        # ...existing init...

        # Anthropic-specific global limit (1000 RPM)
        self._rate_limiter = InMemoryRateLimiter(
            max_requests_per_window=1000,
            window_seconds=60
        )

    async def chat_completion(self, ...):
        await self._rate_limiter.acquire()  # Global limit before call
        return await self._call_with_retry(...)
```

**LLMManager stays unchanged** - it keeps the per-user rate limiter for fair access:
```python
# PRE-CALL: Per-user rate limit only (fair access)
await self.per_user_rate_limiter.acquire_for_user(user_id)

# Provider handles its own global limit internally
response = await self.provider.chat_completion(...)
```

---

## Fix 3: Retry with Exponential Backoff (Simple Inline)

**Pattern** (inline retry loop, no helper method):

```python
for attempt in range(3):
    try:
        await self._rate_limiter.acquire()
        response = await self.client.chat.completions.create(**params)
        return self._parse_response(response, model)
    except openai.RateLimitError as e:
        if attempt == 2:
            retry_after = e.response.headers.get("retry-after")
            raise RateLimitException(
                "OpenAI rate limit exceeded",
                retry_after=int(retry_after) if retry_after else None,
            )
        app_logger.warning(f"OpenAI rate limited, retrying ({attempt + 1}/3)")
        await asyncio.sleep(2 ** attempt)  # 1s, 2s, 4s
    except openai.InternalServerError as e:
        if attempt == 2:
            raise SystemOperationException("OpenAI server error", e)
        app_logger.warning(f"OpenAI server error, retrying ({attempt + 1}/3)")
        await asyncio.sleep(2 ** attempt)
    except openai.AuthenticationError:
        raise ValidationException("OpenAI API key invalid")
    except openai.BadRequestError as e:
        raise ValidationException(f"OpenAI bad request: {e.message}")
    except openai.APIError as e:
        raise SystemOperationException("OpenAI API error", e)
```

**Retry behavior:**
- 3 attempts with exponential backoff (1s, 2s, 4s)
- Retry on: `RateLimitError` (429), `InternalServerError` (5xx)
- Fail fast on: `AuthenticationError`, `BadRequestError`, other `APIError`

---

## Implementation Steps

1. **Update OpenAI provider** (`openai_provider.py`)
   - Add imports: `RateLimitException`, `InMemoryRateLimiter`, `app_logger`
   - Add `_rate_limiter` instance in `__init__` (500 RPM)
   - Add `_extract_retry_after()` helper method
   - Add `_call_with_retry()` wrapper with exponential backoff
   - Update `chat_completion()` to acquire rate limit then use retry wrapper
   - Update `structured_output()` to acquire rate limit then use retry wrapper

2. **Update Anthropic provider** (`anthropic_provider.py`)
   - Add imports: `RateLimitException`, `InMemoryRateLimiter`
   - Add `_rate_limiter` instance in `__init__` (1000 RPM)
   - Add `_extract_retry_after()` helper method
   - Add `_call_with_retry()` wrapper with exponential backoff
   - Update `chat_completion()` to acquire rate limit then use retry wrapper
   - Update `structured_output()` to acquire rate limit then use retry wrapper

3. **No changes to LLMManager** - keeps existing per-user rate limiter

---

## Rate Limit Values

| Limiter | Location | Limit | Rationale |
|---------|----------|-------|-----------|
| OpenAI global | OpenAIProvider | 500 req/min | OpenAI Tier 1 limit |
| Anthropic global | AnthropicProvider | 1000 req/min | Anthropic default limit |
| Per-user | LLMManager | 20 req/min | Existing value, ensures fair access |

---

## Testing Considerations

- Unit tests should mock rate limiters
- Can't easily test actual 429 responses without hitting real limits
- Existing tests should continue to pass (rate limiters can be injected)
