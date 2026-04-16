"""
Melting V2 FastAPI Server

Main application entry point for V2 API.
"""

import faulthandler
import os
import signal
import threading
import time
import traceback
import uuid
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from melting.core.auth.user_context import set_request_id
from melting.core.exceptions import (
    AuthenticationException,
    AuthorizationException,
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting.infra.database import shutdown_database, startup_database
from melting.infra.logging import app_logger
from melting.infra.sentry import capture_exception_with_context, init_sentry
from melting.mcp_server.app import get_mcp_http_app

# Load environment variables first
is_test_env = os.getenv("ENVIRONMENT") == "test"
load_dotenv(override=not is_test_env)

# Initialize Sentry after env vars are loaded
init_sentry()

# Enable faulthandler for debugging
faulthandler.enable()


def signal_handler(signum, _frame):
    """Signal handler to dump stack traces of all threads."""
    app_logger.info("Received signal %d, dumping stack traces to logs/thread_dump.txt", signum)
    with open("logs/thread_dump.txt", "a") as f:
        f.write(f"\n\n=== Thread Dump at {threading.current_thread()} ===\n")
        faulthandler.dump_traceback(f, all_threads=True)
        f.write("\n=== End Thread Dump ===\n\n")
    app_logger.info("Thread dump written to logs/thread_dump.txt")


signal.signal(signal.SIGUSR1, signal_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown events."""
    app_logger.info("=" * 80)
    app_logger.info("Starting Melting V2 server...")
    app_logger.info("=" * 80)

    # Get MCP app and its lifespan
    mcp_http_app = get_mcp_http_app()
    # Store it on app.state so MCPRoutingMiddleware can access it
    app.state.mcp_app = mcp_http_app

    try:
        from melting.core.config import Config

        app_logger.info("Validating environment configuration...")
        Config.validate()

        app_logger.info("Initializing database connection pool...")
        await startup_database()
        app_logger.info("Database connection pool initialized")

        # Register event bus handlers
        from melting.core.event_subscriptions import register_event_handlers
        register_event_handlers()

        # Start MCP app's lifespan (initializes task group)
        app_logger.info("Initializing MCP server...")
        async with mcp_http_app.router.lifespan_context(mcp_http_app):
            app_logger.info("MCP server initialized")

            # Initialize agent system (must run AFTER MCP tools are registered)
            from melting.core.agent.agent_manager import agent_manager

            await agent_manager.mark_active_runs_interrupted()

            anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
            if anthropic_api_key:
                try:
                    import anthropic

                    from melting.core.agent import claude_managed_agent_client

                    anthropic_client = anthropic.AsyncAnthropic(api_key=anthropic_api_key)
                    await claude_managed_agent_client.ensure_startup(anthropic_client)
                    agent_manager.set_client(anthropic_client)

                    app_logger.info("Agent system initialized")
                except Exception as e:
                    app_logger.warning(f"Agent system initialization failed (non-fatal): {e}")
            else:
                app_logger.info("ANTHROPIC_API_KEY not set — agent system disabled")

            app_logger.info("=" * 80)
            app_logger.info("Server ready at http://localhost:8000")
            app_logger.info("API docs available at http://localhost:8000/docs")
            app_logger.info("Send SIGUSR1 to dump thread traces: kill -SIGUSR1 %d", os.getpid())
            app_logger.info("=" * 80)

            yield

    except Exception as e:
        app_logger.error(f"Error during application startup: {e}")
        app_logger.error(f"Exception details: {traceback.format_exc()}")
        raise

    finally:
        app_logger.info("=" * 80)
        app_logger.info("Shutting down Melting V2 server...")
        app_logger.info("=" * 80)

        try:
            from melting.core.agent.agent_manager import agent_manager
            count = await agent_manager.mark_active_runs_interrupted()
            if count and count > 0:
                app_logger.info(f"Marked {count} active runs as interrupted on shutdown")
        except Exception as e:
            app_logger.warning(f"Failed to clean up agent runs on shutdown: {e}")

        app_logger.info("Closing database connection pool...")
        await shutdown_database()
        app_logger.info("Database connection pool closed")

        app_logger.info("=" * 80)
        app_logger.info("Shutdown complete")
        app_logger.info("=" * 80)


is_development = os.getenv("ENVIRONMENT", "development").lower() == "development"

app = FastAPI(
    title="Melting API",
    description="AI-powered job search automation platform - V2",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs" if is_development else None,
    redoc_url="/redoc" if is_development else None,
    openapi_url="/openapi.json" if is_development else None,
)


# =============================================================================
# MIDDLEWARE
# =============================================================================


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Generate and track request IDs for correlation."""

    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        set_request_id(request_id)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log all HTTP requests with timing."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/health":
            return await call_next(request)

        start_time = time.time()
        path = request.url.path
        method = request.method

        try:
            response = await call_next(request)
            duration = (time.time() - start_time) * 1000
            app_logger.info(f"[HTTP] {method} {path} - {response.status_code} - {duration:.1f}ms")
            return response
        except Exception as e:
            duration = (time.time() - start_time) * 1000
            app_logger.error(f"[HTTP] {method} {path} - 500 - {duration:.1f}ms - Error: {e}")
            raise


# Add middleware in REVERSE order (last added = first executed)
app.add_middleware(RequestLoggingMiddleware)

from melting.infra.rate_limiter import GlobalRateLimitMiddleware

app.add_middleware(GlobalRateLimitMiddleware)

from melting.core.auth.auth_middleware import JWTAuthMiddleware

app.add_middleware(JWTAuthMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",  # Melting V2 frontend
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RequestIDMiddleware)


# =============================================================================
# EXCEPTION HANDLERS
# =============================================================================


@app.exception_handler(AuthenticationException)
async def authentication_exception_handler(request: Request, exc: AuthenticationException):
    """Handle AuthenticationException - 401 Unauthorized."""
    app_logger.warning(f"AuthenticationException: {exc.detail} - Path: {request.url.path}")
    return JSONResponse(
        status_code=401,
        content={"error": "Authentication failed", "message": exc.detail},
    )


@app.exception_handler(AuthorizationException)
async def authorization_exception_handler(request: Request, exc: AuthorizationException):
    """Handle AuthorizationException - 403 Forbidden."""
    app_logger.warning(f"AuthorizationException: {exc.detail} - Path: {request.url.path}")
    return JSONResponse(
        status_code=403,
        content={"error": "Authorization failed", "message": exc.detail},
    )


@app.exception_handler(ValidationException)
async def validation_exception_handler(request: Request, exc: ValidationException):
    """Handle ValidationException - 400 Bad Request."""
    app_logger.warning(f"ValidationException: {exc.detail} - Path: {request.url.path}")
    return JSONResponse(
        status_code=400,
        content={"status": "failed", "error": "Validation error", "message": exc.detail},
    )


@app.exception_handler(ResourceNotFoundException)
async def resource_not_found_exception_handler(request: Request, exc: ResourceNotFoundException):
    """Handle ResourceNotFoundException - 404 Not Found."""
    app_logger.warning(f"ResourceNotFoundException: {str(exc)} - Path: {request.url.path}")
    return JSONResponse(
        status_code=404,
        content={"status": "failed", "error": "Resource not found", "message": str(exc)},
    )


@app.exception_handler(SystemOperationException)
async def system_operation_exception_handler(request: Request, exc: SystemOperationException):
    """Handle SystemOperationException - 500 Internal Server Error."""
    app_logger.error(f"SystemOperationException: {exc.detail}")
    capture_exception_with_context(exc, path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An internal system error occurred. Please try again later.",
        },
    )


@app.exception_handler(RequestValidationError)
async def pydantic_validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors with user-friendly messages."""
    errors = exc.errors()
    error_messages = []

    for error in errors:
        field = " -> ".join(str(loc) for loc in error["loc"][1:])
        msg = error["msg"]
        error_type = error["type"]

        if error_type == "value_error.email":
            error_messages.append(f"Invalid email format for '{field}'")
        elif error_type == "missing":
            error_messages.append(f"Missing required field: '{field}'")
        elif error_type == "type_error":
            error_messages.append(f"Invalid type for '{field}': {msg}")
        else:
            error_messages.append(f"Validation error for '{field}': {msg}")

    primary_message = error_messages[0] if error_messages else "Validation error"
    app_logger.warning(f"RequestValidationError: {primary_message} - Path: {request.url.path}")

    return JSONResponse(
        status_code=422,
        content={
            "error": "Request validation error",
            "message": primary_message,
            "validation_errors": error_messages,
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle any unhandled exceptions - fallback handler."""
    app_logger.error(
        f"Unhandled exception on {request.method} {request.url.path}: {str(exc)}",
        exc_info=exc,
    )
    capture_exception_with_context(exc, path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Unexpected error",
            "message": "An unexpected error occurred. Please contact support.",
        },
    )


# =============================================================================
# ENDPOINTS
# =============================================================================


@app.get("/api")
async def api_root():
    """Return version info and links to docs."""
    return {
        "message": "Welcome to Melting API V2",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
async def health():
    """Health check endpoint with database connectivity test."""
    from melting.infra.database import acquire_connection, release_connection

    try:
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.fetchval("SELECT 1")
            db_status = "healthy"
        finally:
            await release_connection(managed_conn)
    except Exception as e:
        app_logger.error(f"Database health check failed: {e}")
        db_status = "unhealthy"

    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "version": "2.0.0",
        "service": "melting-v2",
        "database": db_status,
        "environment": os.getenv("ENVIRONMENT", "development"),
    }


# =============================================================================
# ROUTER INCLUDES
# =============================================================================

from melting.api.routes import (
    admin,
    agents,
    auth,
    chat,
    companies,
    frontend,
    gmail,
    internal,
    mcp_oauth,
    outreach,
    prompts,
    sequences,
    signals,
    skills,
    tasks,
    users,
)
from melting.api.routes.tracking import (
    companies as tracking_companies,
)
from melting.api.routes.tracking import (
    contacts as tracking_contacts,
)
from melting.api.routes.tracking import (
    interviews as tracking_interviews,
)
from melting.api.routes.tracking import (
    jobs as tracking_jobs,
)

# Auth & Admin
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])

# User
app.include_router(users.router, prefix="/api/users", tags=["users"])

# Companies (global entities)
app.include_router(companies.router, prefix="/api/companies", tags=["companies"])

# Signals (funding/hiring news)
app.include_router(signals.router, prefix="/api/signals", tags=["signals"])

# Prompts (workflow prompt templates)
app.include_router(prompts.router, prefix="/api/prompts", tags=["prompts"])

# Skills (Claude Desktop skill files)
app.include_router(skills.router, prefix="/api/skills", tags=["skills"])

# Tracking (user pipeline)
app.include_router(
    tracking_companies.router, prefix="/api/tracking/companies", tags=["tracking"]
)
app.include_router(tracking_jobs.router, prefix="/api/tracking/jobs", tags=["tracking"])
app.include_router(
    tracking_contacts.router, prefix="/api/tracking/contacts", tags=["tracking"]
)
app.include_router(
    tracking_interviews.router, prefix="/api/tracking/interviews", tags=["tracking"]
)

# Tasks
app.include_router(tasks.router, prefix="/api/tasks", tags=["tasks"])

# Chat (agent sessions and messages)
app.include_router(chat.router, prefix="/api/chat/sessions", tags=["chat"])

# Agents (run management and SSE stream)
app.include_router(agents.router, prefix="/api/agents", tags=["agents"])

# Sequences
app.include_router(sequences.router, prefix="/api/sequences", tags=["sequences"])

# Outreach (templates, drafts, conversations)
app.include_router(outreach.router, prefix="/api/outreach", tags=["outreach"])

# Gmail OAuth
app.include_router(gmail.router, prefix="/api/gmail", tags=["gmail"])

# MCP OAuth 2.1
app.include_router(mcp_oauth.well_known_router, prefix="/.well-known", tags=["oauth"])
app.include_router(mcp_oauth.oauth_router, prefix="/api/mcp", tags=["oauth"])

# Internal (microservice callbacks)
app.include_router(internal.router, prefix="/api/internal", tags=["internal"])

# Extension WebSocket
from melting.infra.extension_websocket import extension_websocket_handler

app.add_api_websocket_route("/api/extension/ws", extension_websocket_handler)

# Frontend static files (must be last)
app.include_router(frontend.router)
frontend.register_static_file_mounts(app)

# MCP Server - wrap the app to handle /mcp before FastAPI routing
# This is necessary because FastAPI routes (like the frontend catch-all)
# are checked before mounts, so we need to intercept at the ASGI level
_fastapi_app = app


class MCPRoutingMiddleware:
    """ASGI middleware that routes /mcp requests to MCP server.

    The MCP app is retrieved from fastapi_app.state.mcp_app, which is set
    during lifespan initialization to ensure the MCP app's lifespan
    context (task group) is properly initialized.
    """

    def __init__(self, fastapi_app):
        self.fastapi_app = fastapi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/mcp"):
            # Get MCP app from FastAPI app state (set during lifespan)
            mcp_app = self.fastapi_app.state.mcp_app
            # Strip /mcp prefix for the MCP app (it expects requests at /)
            scope = dict(scope)
            scope["path"] = scope["path"][4:] or "/"  # Remove "/mcp" prefix
            if "root_path" in scope:
                scope["root_path"] = scope["root_path"] + "/mcp"
            await mcp_app(scope, receive, send)
        else:
            await self.fastapi_app(scope, receive, send)


app = MCPRoutingMiddleware(_fastapi_app)


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import uvicorn

    app_logger.info("Starting server initialization...")

    host = os.environ.get("SERVER_HOST", "0.0.0.0")
    port = int(os.environ.get("SERVER_PORT", "8000"))
    reload = os.environ.get("RELOAD", "true").lower() == "true"
    log_level = os.environ.get("LOG_LEVEL", "info").lower()

    app_logger.info("Server configuration:")
    app_logger.info(f"  Host: {host}")
    app_logger.info(f"  Port: {port}")
    app_logger.info(f"  Reload: {reload}")
    app_logger.info(f"  Log Level: {log_level}")
    app_logger.info(f"  PID: {os.getpid()}")

    try:
        uvicorn.run(
            "melting.api.servers.main:app",
            host=host,
            port=port,
            reload=reload,
            reload_dirs=["src"] if reload else None,
            log_level=log_level,
            access_log=True,
        )
        app_logger.info("Server completed successfully")
    except Exception as e:
        app_logger.error(f"Server failed with exception: {e}")
        app_logger.error(f"Exception details: {traceback.format_exc()}")
        raise
    finally:
        app_logger.info("Main execution block completed")
