"""Sentry error tracking (production only). See docs/sentry.md."""

import os
from typing import Any

from melting.infra.logging import app_logger

_sentry_enabled = False


def init_sentry() -> bool:
    """Initialize Sentry if ENVIRONMENT=production and SENTRY_DSN is set."""
    global _sentry_enabled

    environment = os.getenv("ENVIRONMENT", "development")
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
        sentry_sdk.init(
            dsn=dsn,
            environment=environment,
            release=release,
            send_default_pii=True,
            traces_sample_rate=0.2,
            before_send=_before_send,
        )

        _sentry_enabled = True
        app_logger.info(f"Sentry initialized: env={environment}, release={release or 'unset'}")
        return True

    except Exception as e:
        app_logger.error(f"Failed to initialize Sentry: {e}")
        return False


def is_sentry_enabled() -> bool:
    return _sentry_enabled


def capture_exception_with_context(
    exc: Exception,
    *,
    function_name: str | None = None,
    path: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """Capture exception with optional context tags. No-ops if Sentry disabled."""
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
    """Associate errors with a user."""
    if not _sentry_enabled:
        return
    try:
        import sentry_sdk
        sentry_sdk.set_user({"id": user_id, "email": email})
    except Exception as e:
        app_logger.warning(f"Failed to set Sentry user context: {e}")


def clear_user_context() -> None:
    if not _sentry_enabled:
        return
    try:
        import sentry_sdk
        sentry_sdk.set_user(None)
    except Exception as e:
        app_logger.warning(f"Failed to clear Sentry user context: {e}")


def _before_send(event: dict, hint: dict) -> dict | None:
    """Add request_id tag to correlate Sentry errors with server logs."""
    from melting.core.auth.user_context import get_request_id

    if "tags" not in event:
        event["tags"] = {}

    request_id = get_request_id()
    if request_id:
        event["tags"]["request_id"] = request_id

    return event
