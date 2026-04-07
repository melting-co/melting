"""
MCP Application Instance

The FastMCP server instance. Imported by tools and server.
Separated to avoid circular imports.

Authentication: Uses FastMCP's JWTVerifier + RemoteAuthProvider with OAuth 2.1 tokens.
Middleware: Error handling, logging, and rate limiting.
"""

import os
import time

import anyio
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import JWTVerifier, RemoteAuthProvider
from fastmcp.server.middleware import Middleware, MiddlewareContext
from fastmcp.server.middleware.rate_limiting import RateLimitError

from melting.core.auth.auth_config import get_jwt_secret
from melting.core.auth.user_context import clear_current_user, set_current_user_context
from melting.core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    ExternalServiceAuthException,
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting.infra.logging import app_logger
from melting.infra.sentry import capture_exception_with_context

# Dev mode user ID for MCP (bypasses OAuth)
_mcp_dev_user_id = os.environ.get("MCP_USER_ID")


# =============================================================================
# Middleware
# =============================================================================


class MeltingRateLimitingMiddleware(Middleware):
    """Custom rate limiting middleware with logging for debugging.

    Uses a token bucket algorithm: starts with burst_capacity tokens,
    refills at max_requests_per_second rate.
    """

    def __init__(self, max_requests_per_second: float = 10.0, burst_capacity: int = 20):
        self.max_requests_per_second = max_requests_per_second
        self.burst_capacity = burst_capacity
        self.tokens = float(burst_capacity)
        self.last_refill = time.time()
        self._lock = anyio.Lock()
        self._request_count = 0
        app_logger.info(
            f"[MCP Rate Limit] Initialized: {max_requests_per_second} req/sec, "
            f"burst capacity {burst_capacity}"
        )

    async def _consume_token(self) -> tuple[bool, float]:
        """Try to consume a token. Returns (allowed, current_tokens)."""
        async with self._lock:
            now = time.time()
            elapsed = now - self.last_refill

            # Refill tokens based on elapsed time
            self.tokens = min(
                self.burst_capacity,
                self.tokens + elapsed * self.max_requests_per_second
            )
            self.last_refill = now

            if self.tokens >= 1:
                self.tokens -= 1
                return True, self.tokens
            return False, self.tokens

    async def on_request(self, context: MiddlewareContext, call_next):
        """Apply rate limiting to all requests."""
        self._request_count += 1
        request_num = self._request_count

        allowed, tokens_remaining = await self._consume_token()

        if allowed:
            app_logger.debug(
                f"[MCP Rate Limit] Request #{request_num} ALLOWED "
                f"(tokens remaining: {tokens_remaining:.1f})"
            )
            return await call_next(context)
        else:
            app_logger.warning(
                f"[MCP Rate Limit] Request #{request_num} REJECTED "
                f"(tokens: {tokens_remaining:.1f})"
            )
            raise RateLimitError(
                f"Rate limit exceeded. Try again shortly. "
                f"(limit: {self.max_requests_per_second}/sec)"
            )


class ScopeEnforcementMiddleware(Middleware):
    """Enforce mcp:read vs mcp:write scopes per tool."""

    READ_PREFIXES = ("get_", "list_", "search_", "find_")

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        from fastmcp.server.dependencies import get_access_token

        token = get_access_token()
        if token and token.scopes is not None:
            if "mcp:write" not in token.scopes:
                if not context.message.name.startswith(self.READ_PREFIXES):
                    raise ToolError(
                        f"Insufficient scope for {context.message.name}. "
                        f"Required: mcp:write"
                    )
        return await call_next(context)


class MeltingErrorHandlingMiddleware(Middleware):
    """Convert Melting exceptions to LLM-friendly ToolError."""

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        tool_name = context.message.name
        app_logger.debug(f"[MCP ErrorHandler] Entering on_call_tool for {tool_name}")
        try:
            result = await call_next(context)
            app_logger.debug(f"[MCP ErrorHandler] Tool {tool_name} completed successfully")
            return result
        except ToolError as e:
            app_logger.debug(f"[MCP ErrorHandler] ToolError in {tool_name}: {e}")
            raise
        except AuthenticationException as e:
            app_logger.warning(f"[MCP] Authentication error in {tool_name}: {e}")
            raise ToolError(f"Authentication required: {e.detail}")
        except AuthorizationException as e:
            app_logger.warning(f"[MCP] Authorization error in {tool_name}: {e}")
            raise ToolError(f"Access denied: {e.detail}")
        except ValidationException as e:
            app_logger.warning(f"[MCP] Validation error in {tool_name}: {e}")
            raise ToolError(str(e))
        except ExternalServiceAuthException as e:
            app_logger.warning(f"[MCP] External auth error in {tool_name}: {e.service}")
            raise ToolError(f"{e.service} authentication expired. Please reconnect in Settings.")
        except SystemOperationException as e:
            app_logger.warning(f"[MCP ErrorHandler] SystemOperationException in {tool_name}: {e}")
            capture_exception_with_context(e, function_name=tool_name)
            raise ToolError(f"System error in {tool_name}. Please try again.")
        except Exception as e:
            app_logger.warning(f"[MCP ErrorHandler] Unexpected {type(e).__name__} in {tool_name}: {e}")
            capture_exception_with_context(e, function_name=tool_name)
            raise ToolError(f"Unexpected error in {tool_name}. Please try again.")


class MCPLoggingMiddleware(Middleware):
    """Log MCP tool calls with timing and user context."""

    def _set_user_context(self) -> None:
        """Set user context for logging from MCP auth."""
        from fastmcp.server.dependencies import get_access_token

        user_id = None

        # Dev mode: use MCP_USER_ID env var
        if _mcp_dev_user_id:
            user_id = _mcp_dev_user_id
        else:
            # Production: extract from JWT
            token = get_access_token()
            if token:
                user_id = token.claims.get("sub")

        if user_id:
            set_current_user_context(user_id=user_id, email="mcp@melting.co")

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        tool_name = context.message.name
        start_time = time.time()

        # Set user context for logging
        self._set_user_context()

        app_logger.info(f"[MCP] Tool called: {tool_name}")

        try:
            result = await call_next(context)
            duration_ms = (time.time() - start_time) * 1000
            app_logger.info(f"[MCP] Tool completed: {tool_name} ({duration_ms:.0f}ms)")
            return result
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            app_logger.error(
                f"[MCP] Tool failed: {tool_name} ({duration_ms:.0f}ms) - {type(e).__name__}"
            )
            raise
        finally:
            clear_current_user()


# =============================================================================
# MCP Server Setup
# =============================================================================


def _get_api_base_url() -> str:
    """Get the main API base URL for OAuth authorization server."""
    if "BASE_URL" in os.environ:
        return os.environ["BASE_URL"]
    # Dev fallback
    return "http://localhost:8000"


# Development mode: set MCP_USER_ID to bypass OAuth
_dev_mode = "MCP_USER_ID" in os.environ

if _dev_mode:
    # Dev mode: no auth, tools use MCP_USER_ID env var for user context
    # mask_error_details=False: Let ValidationException messages through (they're user-safe)
    # Our middleware catches unexpected exceptions and converts to generic ToolError
    mcp = FastMCP(
        name="melting",
        version="1.0.0",
        mask_error_details=False,
    )
else:
    # Production: OAuth 2.1 with JWT tokens
    api_base_url = _get_api_base_url()  # Main API (authorization server + metadata)

    jwt_verifier = JWTVerifier(
        public_key=get_jwt_secret(),  # For HS256, this is the shared secret
        algorithm="HS256",
        issuer=api_base_url,
        audience="melting",
    )

    # Create RemoteAuthProvider that points clients to our OAuth server
    # base_url is where the well-known metadata is served (main API, not /mcp)
    # The resource field in the metadata already points to /mcp
    remote_auth = RemoteAuthProvider(
        token_verifier=jwt_verifier,
        authorization_servers=[api_base_url],
        base_url=api_base_url,  # Where /.well-known/oauth-protected-resource is served
        resource_name="melting",
    )

    # Create the MCP server with remote auth
    # mask_error_details=False: Let ValidationException messages through (they're user-safe)
    # Our middleware catches unexpected exceptions and converts to generic ToolError
    mcp = FastMCP(
        name="melting",
        version="1.0.0",
        auth=remote_auth,
        mask_error_details=False,
    )

# Add middleware (order matters: first added = outermost/runs first)
# 1. Rate limiting: reject before any processing
# 2. Logging: capture full request lifecycle including errors
# 3. Error handling: convert exceptions to user-safe ToolError
# 4. Scope enforcement: check mcp:read vs mcp:write (closest to tool)
mcp.add_middleware(MeltingRateLimitingMiddleware(max_requests_per_second=50.0, burst_capacity=50))
mcp.add_middleware(MCPLoggingMiddleware())
mcp.add_middleware(MeltingErrorHandlingMiddleware())
mcp.add_middleware(ScopeEnforcementMiddleware())


# =============================================================================
# Wrap mcp.tool to handle Melting exceptions
# =============================================================================
#
# FastMCP catches exceptions at the tool level and converts them to ToolError
# BEFORE middleware sees them. We wrap mcp.tool to handle our exceptions first:
#
# - ValidationException → ToolError with user-friendly message (passed through)
# - SystemOperationException → ToolError with generic message (no internal details)
# - Other exceptions → ToolError with generic message (no internal details)
#
_original_mcp_tool = mcp.tool


def _wrap_tool_function(func):
    """Wrap a tool function with Melting exception handling."""
    import functools

    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except ToolError:
            raise
        except AuthenticationException as e:
            app_logger.warning(f"[MCP] Authentication error in {func.__name__}: {e}")
            raise ToolError(f"Authentication required: {e.detail}")
        except AuthorizationException as e:
            app_logger.warning(f"[MCP] Authorization error in {func.__name__}: {e}")
            raise ToolError(f"Access denied: {e.detail}")
        except ValidationException as e:
            app_logger.warning(f"[MCP] Validation error in {func.__name__}: {e}")
            raise ToolError(str(e))
        except ResourceNotFoundException as e:
            app_logger.warning(f"[MCP] Not found in {func.__name__}: {e}")
            raise ToolError(str(e))
        except ExternalServiceAuthException as e:
            app_logger.warning(f"[MCP] External auth error in {func.__name__}: {e.service}")
            raise ToolError(f"{e.service} authentication expired. Please reconnect in Settings.")
        except SystemOperationException as e:
            app_logger.warning(f"[MCP] System error in {func.__name__}: {e}")
            capture_exception_with_context(e, function_name=func.__name__)
            raise ToolError(f"System error in {func.__name__}. Please try again.")
        except Exception as e:
            app_logger.error(f"[MCP] Unexpected error in {func.__name__}: {e}", exc_info=True)
            capture_exception_with_context(e, function_name=func.__name__)
            raise ToolError(f"Unexpected error in {func.__name__}. Please try again.")

    return wrapper


def _melting_tool_decorator(func=None, **kwargs):
    """Replacement for mcp.tool that adds Melting exception handling.

    Supports both @mcp.tool and @mcp.tool(name="...") syntax.
    """
    if func is not None:
        # Called as @mcp.tool (no parentheses)
        wrapped = _wrap_tool_function(func)
        return _original_mcp_tool(wrapped)
    else:
        # Called as @mcp.tool(...) (with parentheses/kwargs)
        def decorator(fn):
            wrapped = _wrap_tool_function(fn)
            return _original_mcp_tool(**kwargs)(wrapped)
        return decorator


# Replace mcp.tool with our wrapped version
mcp.tool = _melting_tool_decorator


def get_mcp_http_app():
    """Get MCP HTTP app for mounting in FastAPI.

    Imports tools and resources here to register them with the mcp instance.
    Done lazily to avoid circular imports at module load time.
    """
    # Import tools to register them with the mcp instance
    # Resources kept but not registered - tools provide same functionality     
    # Import resources to register them with the mcp instance
    # from melting.mcp_server.resources import (  # noqa: F401
    #     company_resources,
    #     contact_resources,
    #     job_resources,
    #     outreach_resources,
    #     user_resources,
    # )
    # Import prompts to register them with the mcp instance
    from melting.mcp_server.prompts import workflow_prompts  # noqa: F401
    from melting.mcp_server.tools import (  # noqa: F401
        application_tools,
        company_tools,
        contact_tools,
        interview_tools,
        job_tools,
        linkedin_tools,
        outreach_tools,
        sequence_tools,
        signal_tools,
        task_tools,
        user_tools,
    )

    return mcp.http_app(path="/")
