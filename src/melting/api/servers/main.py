"""
Melting FastAPI Server
Main application entry point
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
from melting.core.infrastructure.database import shutdown_database, startup_database
from melting.core.infrastructure.logging import app_logger

# Load environment variables from .env file
# In test environment, shell-set variables (like DB_NAME=melting_test) should take precedence
# In dev/prod, .env values take precedence over shell environment
is_test_env = os.getenv("ENVIRONMENT") == "test"
load_dotenv(override=not is_test_env)

# Enable faulthandler for debugging segfaults and hangs
faulthandler.enable()


def signal_handler(signum, _frame):
    """Signal handler to dump stack traces of all threads"""
    app_logger.info("Received signal %d, dumping stack traces to logs/thread_dump.txt", signum)

    # Dump all thread stack traces to file
    with open("logs/thread_dump.txt", "a") as f:
        f.write(f"\n\n=== Thread Dump at {threading.current_thread()} ===\n")
        faulthandler.dump_traceback(f, all_threads=True)
        f.write("\n=== End Thread Dump ===\n\n")

    app_logger.info("Thread dump written to logs/thread_dump.txt")


# Register SIGUSR1 signal handler for thread dumps
# Send signal with: kill -SIGUSR1 <pid>
signal.signal(signal.SIGUSR1, signal_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup/shutdown events
    (replaces deprecated @app.on_event)
    """
    # Startup
    app_logger.info("=" * 80)
    app_logger.info("🚀 Starting Melting server...")
    app_logger.info("=" * 80)

    try:
        # Validate environment configuration FIRST - fail fast if config missing
        from melting.core.config import Config
        app_logger.info("Validating environment configuration...")
        Config.validate()

        # Initialize database pool
        app_logger.info("Initializing database connection pool...")
        await startup_database()
        app_logger.info("✅ Database connection pool initialized")

        # Start task scheduler
        from melting.tasks.scheduler import start_scheduler
        app_logger.info("Starting task scheduler...")
        await start_scheduler()
        app_logger.info("✅ Task scheduler started")

        app_logger.info("=" * 80)
        app_logger.info("✅ Server ready at http://localhost:8000")
        app_logger.info("📚 API docs available at http://localhost:8000/docs")
        app_logger.info("🔍 Send SIGUSR1 signal to dump thread traces: kill -SIGUSR1 %d", os.getpid())
        app_logger.info("=" * 80)

        yield

    except Exception as e:
        app_logger.error(f"Error during application startup: {e}")
        app_logger.error(f"Exception details: {traceback.format_exc()}")
        raise

    finally:
        # Shutdown
        app_logger.info("=" * 80)
        app_logger.info("👋 Shutting down Melting server...")
        app_logger.info("=" * 80)

        # Stop task scheduler
        from melting.tasks.scheduler import stop_scheduler
        app_logger.info("Stopping task scheduler...")
        await stop_scheduler()
        app_logger.info("✅ Task scheduler stopped")

        # Close database pool
        app_logger.info("Closing database connection pool...")
        await shutdown_database()
        app_logger.info("✅ Database connection pool closed")

        app_logger.info("=" * 80)
        app_logger.info("✅ Shutdown complete")
        app_logger.info("=" * 80)

# Determine if running in development
is_development = os.getenv("ENVIRONMENT", "development").lower() == "development"

# Create FastAPI app
app = FastAPI(
    title="Melting API",
    description="AI-powered job search automation platform for software engineers",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if is_development else None,  # Swagger UI
    redoc_url="/redoc" if is_development else None,  # ReDoc
    openapi_url="/openapi.json" if is_development else None,
)

# ============================================================================
# MIDDLEWARE STACK
# ============================================================================
# CRITICAL: Middleware execution order is REVERSE of add_middleware order
# Last added = First executed (outermost layer)
# First added = Last executed (innermost layer, closest to routes)
#
# Execution flow (request → response):
# 1. Request ID (outermost) - generates unique ID, sets context
# 2. CORS - handles preflight, adds CORS headers
# 3. JWT Auth - validates token (cheap!), sets request.state.user_id
# 4. Global Rate Limiting - checks limits, uses user_id for 2x multiplier
# 5. Request Logging (innermost) - logs authenticated requests with user+request info
# 6. Routes - actual endpoint handlers
# ============================================================================

# ============================================================================
# REQUEST ID MIDDLEWARE
# ============================================================================
class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware to generate and track request IDs for correlation"""

    async def dispatch(self, request: Request, call_next):
        # Generate unique request ID
        request_id = str(uuid.uuid4())

        # Store in context for logging
        set_request_id(request_id)

        # Execute request
        response = await call_next(request)

        # Add to response headers for client-side correlation
        response.headers["X-Request-ID"] = request_id

        return response


# ============================================================================
# REQUEST LOGGING MIDDLEWARE
# ============================================================================
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all HTTP requests with timing"""

    async def dispatch(self, request: Request, call_next):
        # Skip logging for health checks to reduce noise
        if request.url.path == "/health":
            return await call_next(request)

        start_time = time.time()
        path = request.url.path
        method = request.method

        # Track response status
        status_code = None
        response = None

        try:
            response = await call_next(request)
            status_code = response.status_code

            # Log successful request with timing
            duration = (time.time() - start_time) * 1000  # Convert to milliseconds
            app_logger.info(f"[HTTP] {method} {path} - {status_code} - {duration:.1f}ms")

            return response

        except Exception as e:
            # Log failed request with timing
            duration = (time.time() - start_time) * 1000
            app_logger.error(f"[HTTP] {method} {path} - 500 - {duration:.1f}ms - Error: {e}")
            raise


# Add middleware in REVERSE order of desired execution
# (Last added = First executed)

# 5. Request Logging - innermost, runs fifth, logs authenticated requests
app.add_middleware(RequestLoggingMiddleware)

# 4. Global Rate Limiting - runs fourth, uses user_id set by auth for 2x multiplier
from melting.core.infrastructure.rate_limiter import GlobalRateLimitMiddleware

app.add_middleware(GlobalRateLimitMiddleware)

# 3. JWT Authentication - runs third, validates token and sets request.state.user_id
from melting.core.auth.auth_middleware import JWTAuthMiddleware

app.add_middleware(JWTAuthMiddleware)

# 2. CORS - runs second, handles preflight requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # React default
        "http://localhost:5173",  # Vite default
        "http://localhost:8000",  # Same origin
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 1. Request ID - outermost, runs first, generates unique ID for correlation
app.add_middleware(RequestIDMiddleware)


# ============================================================================
# EXCEPTION HANDLERS
# ============================================================================

@app.exception_handler(AuthenticationException)
async def authentication_exception_handler(request: Request, exc: AuthenticationException):
    """Handle AuthenticationException - 401 Unauthorized"""
    app_logger.warning(f"AuthenticationException: {exc.detail} - Path: {request.url.path}")
    return JSONResponse(
        status_code=401,
        content={
            "error": "Authentication failed",
            "message": exc.detail
        },
    )


@app.exception_handler(AuthorizationException)
async def authorization_exception_handler(request: Request, exc: AuthorizationException):
    """Handle AuthorizationException - 403 Forbidden"""
    app_logger.warning(f"AuthorizationException: {exc.detail} - Path: {request.url.path}")
    return JSONResponse(
        status_code=403,
        content={
            "error": "Authorization failed",
            "message": exc.detail
        },
    )


@app.exception_handler(ValidationException)
async def validation_exception_handler(request: Request, exc: ValidationException):
    """Handle ValidationException - 400 Bad Request"""
    app_logger.warning(f"ValidationException: {exc.detail} - Path: {request.url.path}")
    return JSONResponse(
        status_code=400,
        content={
            "status": "failed",
            "error": "Validation error",
            "message": exc.detail
        },
    )


@app.exception_handler(ResourceNotFoundException)
async def resource_not_found_exception_handler(request: Request, exc: ResourceNotFoundException):
    """Handle ResourceNotFoundException - 404 Not Found"""
    app_logger.warning(f"ResourceNotFoundException: {str(exc)} - Path: {request.url.path}")
    return JSONResponse(
        status_code=404,
        content={
            "status": "failed",
            "error": "Resource not found",
            "message": str(exc)
        },
    )


@app.exception_handler(SystemOperationException)
async def system_operation_exception_handler(request: Request, exc: SystemOperationException):
    """Handle SystemOperationException - 500 Internal Server Error"""
    # Log the full error with stack trace (exc already has it logged)
    app_logger.error(f"SystemOperationException: {exc.detail}")

    # Return generic error to client (don't expose internal details)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": "An internal system error occurred. Please try again later."
        },
    )


@app.exception_handler(RequestValidationError)
async def pydantic_validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors with user-friendly messages"""
    errors = exc.errors()

    # Extract user-friendly error messages
    error_messages = []
    for error in errors:
        field = " -> ".join(str(loc) for loc in error["loc"][1:])  # Skip 'body' prefix
        msg = error["msg"]
        error_type = error["type"]

        # Create user-friendly message based on error type
        if error_type == "value_error.email":
            error_messages.append(f"Invalid email format for '{field}'")
        elif error_type == "missing":
            error_messages.append(f"Missing required field: '{field}'")
        elif error_type == "type_error":
            error_messages.append(f"Invalid type for '{field}': {msg}")
        else:
            # Generic fallback
            error_messages.append(f"Validation error for '{field}': {msg}")

    # Return first error message as the primary message
    primary_message = error_messages[0] if error_messages else "Validation error"

    app_logger.warning(f"RequestValidationError: {primary_message} - Path: {request.url.path}")

    return JSONResponse(
        status_code=422,
        content={
            "error": "Request validation error",
            "message": primary_message,
            "validation_errors": error_messages
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle any unhandled exceptions - fallback handler"""
    app_logger.error(
        f"Unhandled exception on {request.method} {request.url.path}: {str(exc)}",
        exc_info=exc
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "Unexpected error",
            "message": "An unexpected error occurred. Please contact support."
        },
    )


# ============================================================================
# ENDPOINTS
# ============================================================================

@app.get("/api")
async def api_root():
    """API root endpoint - welcome message"""
    return {
        "message": "Welcome to Melting API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
async def health():
    """Health check endpoint with database connectivity test"""
    from melting.core.infrastructure.database import (
        acquire_connection,
        release_connection,
    )

    # Check database connectivity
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
        "version": "0.1.0",
        "service": "melting-io",
        "database": db_status,
        "environment": os.getenv("ENVIRONMENT", "development")
    }


# ============================================================================
# ROUTER INCLUDES
# ============================================================================

from melting.api.routes import (
    admin,
    applications,
    auth,
    companies,
    company_expert,
    frontend,
    gmail,
    hunt,
    outreach,
    pipeline,
    profile_agent,
    pursuit,
    reports,
    studio,
    users,
    webhooks,
)

app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(admin.router, tags=["Admin"])  # Prefix already in router definition
app.include_router(applications.router, tags=["Applications"])  # Prefix already in router definition
app.include_router(pipeline.router, tags=["Pipeline"])  # /api/pipeline/*
app.include_router(reports.router, tags=["Reports"])  # /api/reports/*

# Companies module - includes companies, jobs, contacts routers (consolidated)
app.include_router(companies.companies_router)  # /api/companies/*
app.include_router(companies.jobs_router)  # /api/jobs/*
app.include_router(companies.contacts_router)  # /api/contacts/*

# Outreach module - includes messages, templates, outreach routers (consolidated)
app.include_router(outreach.messages_router)  # /api/messages/*
app.include_router(outreach.templates_router)  # /api/templates/*
app.include_router(outreach.outreach_router)  # /api/outreach/*

app.include_router(users.router)  # /api/users/* (user settings, resume, usage)
app.include_router(gmail.router)  # Prefix already in router definition
app.include_router(company_expert.router)  # Prefix already in router definition
app.include_router(profile_agent.router)  # Prefix already in router definition
app.include_router(hunt.router)  # /api/hunt/* (job + contact discovery)
app.include_router(pursuit.router)  # /api/pursuit/* (company pursuit orchestration)
app.include_router(studio.router)  # /api/studio/* (email composition with AI)
app.include_router(webhooks.router)  # /api/webhooks/* (microservice callbacks)
app.include_router(frontend.router)  # Serve frontend index.html at /

# Mount static files LAST (after all API routes)
frontend.register_static_file_mounts(app)


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    app_logger.info("Starting server initialization...")

    # Get configuration from environment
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
        # Run server directly with: python src/melting/api/servers/main.py
        # Configure Uvicorn to use default logging (stdout) - no custom log_config
        uvicorn.run(
            "melting.api.servers.main:app",
            host=host,
            port=port,
            reload=reload,
            reload_dirs=["src"] if reload else None,
            log_level=log_level,
            access_log=True  # Enable access logs
        )
        app_logger.info("Server completed successfully")
    except Exception as e:
        app_logger.error(f"Server failed with exception: {e}")
        app_logger.error(f"Exception details: {traceback.format_exc()}")
        raise
    finally:
        app_logger.info("🏁 Main execution block completed")
