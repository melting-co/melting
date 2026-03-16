"""
Sentry Error Tracking Integration (Production Only)

Provides centralized Sentry initialization and helpers for capturing exceptions
with enriched context. Only initializes when ENVIRONMENT=production and
SENTRY_DSN is set. Gracefully no-ops in development/test.

Usage:
    from melting.infra.sentry import init_sentry, capture_exception_with_context

    # Initialize at app startup (no-ops if not production)
    init_sentry()

    # Capture exceptions with context (no-ops if Sentry disabled)
    except Exception as exc:
        capture_exception_with_context(exc, function_name="my_function")
        raise

See docs/sentry.md for full documentation.
"""

import os
from typing import Any

from melting.infra.logging import app_logger

# Flag to track if Sentry is enabled
_sentry_enabled = False


def init_sentry() -> bool:
    """
    Initialize Sentry SDK if SENTRY_DSN is configured.

    Reads configuration from environment variables:
    - SENTRY_DSN: Required to enable Sentry
    - SENTRY_RELEASE: Optional release version (defaults to GIT_SHA)
    - SENTRY_TRACES_ENABLED: Enable performance monitoring (default: true)
    - ENVIRONMENT: Used for Sentry environment tag

    Returns:
        True if Sentry was initialized, False if disabled (no DSN)
    """
    global _sentry_enabled

    environment = os.getenv("ENVIRONMENT", "development")

    # Only enable Sentry in production
    if environment != "production":
        app_logger.info(f"Sentry disabled: environment is '{environment}' (production only)")
        return False

    dsn = os.getenv("SENTRY_DSN")
    if not dsn:
        app_logger.info("Sentry disabled: SENTRY_DSN not set")
        return False

    try:
        import sentry_sdk

        release = os.getenv("SENTRY_RELEASE") or os.getenv("GIT_SHA")

        # Production-only init - FastAPI integration auto-enables
        sentry_sdk.init(
            dsn=dsn,
            environment=environment,
            release=release,
            send_default_pii=True,
            traces_sample_rate=0.2,  # Sample 20% of requests for performance
        )

        _sentry_enabled = True
        app_logger.info(f"Sentry initialized: env={environment}, release={release or 'unset'}")
        return True

    except Exception as e:
        app_logger.error(f"Failed to initialize Sentry: {e}")
        return False


def is_sentry_enabled() -> bool:
    """Check if Sentry is enabled."""
    return _sentry_enabled


def capture_exception_with_context(
    exc: Exception,
    *,
    function_name: str | None = None,
    path: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """
    Capture an exception to Sentry with additional context.

    No-ops gracefully if Sentry is not initialized.

    Args:
        exc: The exception to capture
        function_name: Name of the function where the error occurred
        path: Request path if applicable
        extra: Additional context to attach to the event
    """
    if not _sentry_enabled:
        return

    try:
        import sentry_sdk

        if function_name:
            sentry_sdk.set_tag("function_name", function_name)
        if path:
            sentry_sdk.set_tag("path", path)
        if extra:
            for key, value in extra.items():
                sentry_sdk.set_extra(key, value)

        sentry_sdk.capture_exception(exc)

    except Exception as e:
        app_logger.warning(f"Failed to capture exception to Sentry: {e}")


def set_user_context(user_id: str, email: str | None = None) -> None:
    """
    Set user context for Sentry events.

    Call this after authentication to associate errors with users.

    Args:
        user_id: User's unique identifier
        email: User's email (optional)
    """
    if not _sentry_enabled:
        return

    try:
        import sentry_sdk

        sentry_sdk.set_user({"id": user_id, "email": email})

    except Exception as e:
        app_logger.warning(f"Failed to set Sentry user context: {e}")


def clear_user_context() -> None:
    """Clear the current user context from Sentry."""
    if not _sentry_enabled:
        return

    try:
        import sentry_sdk

        sentry_sdk.set_user(None)

    except Exception as e:
        app_logger.warning(f"Failed to clear Sentry user context: {e}")


def _before_send(event: dict, hint: dict) -> dict | None:
    """
    Enrich Sentry events with request context before sending.

    Called by Sentry SDK before each event is sent. Adds request_id
    and user_id from contextvars to event tags.

    Note: This callback MUST NOT raise exceptions - Sentry SDK requires
    before_send to be fault-tolerant. Any failure here would prevent
    the error event from being sent.
    """
    # Import here to avoid circular imports
    from melting.core.auth.user_context import get_current_user_id, get_request_id

    # Ensure tags dict exists
    if "tags" not in event:
        event["tags"] = {}

    # Add request_id tag
    request_id = get_request_id()
    if request_id:
        event["tags"]["request_id"] = request_id

    # Add user_id tag (in addition to user context)
    user_id = get_current_user_id()
    if user_id:
        event["tags"]["user_id"] = user_id

    return event


def _traces_sampler(sampling_context: dict) -> float:
    """
    Determine trace sampling rate based on the transaction.

    Returns sample rate between 0.0 and 1.0:
    - 0.0 for health checks (no sampling)
    - 0.05 (5%) for high-volume endpoints
    - 0.20 (20%) default for production
    - 1.0 (100%) for development

    Note: sampling_context keys are optional per Sentry SDK spec.
    We extract path info when available but fall back gracefully.
    """
    environment = os.environ.get("ENVIRONMENT")
    if not environment:
        environment = "development"

    # Development: sample everything
    if environment == "development":
        return 1.0

    # Test: no tracing
    if environment == "test":
        return 0.0

    # Extract path from sampling context (keys may not exist)
    path = ""
    transaction_name = ""

    if "transaction_context" in sampling_context:
        transaction_ctx = sampling_context["transaction_context"]
        if "name" in transaction_ctx:
            transaction_name = transaction_ctx["name"]

    if "asgi_scope" in sampling_context:
        asgi_scope = sampling_context["asgi_scope"]
        if "path" in asgi_scope:
            path = asgi_scope["path"]

    # Skip health checks entirely
    if "/health" in path or "/health" in transaction_name:
        return 0.0

    # Lower rate for high-volume endpoints
    high_volume_patterns = ["/api/tracking/", "/api/companies/search"]
    for pattern in high_volume_patterns:
        if pattern in path:
            return 0.05

    # Default production rate
    return 0.20
