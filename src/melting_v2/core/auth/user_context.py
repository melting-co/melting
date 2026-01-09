"""
User Context Management using contextvars

This module provides a clean way to access the current user context throughout
the application without having to pass request objects or user information
down through the call stack.

Uses Python's contextvars which is designed for async applications and
automatically handles context isolation between concurrent requests.
"""

from contextvars import ContextVar
from typing import Optional

from melting_v2.core.auth.request_context import RequestContext
from melting_v2.core.exceptions import AuthenticationException
from melting_v2.core.infrastructure.logging import app_logger

# Context variable to store the current user session
_current_user_context: ContextVar[Optional[RequestContext]] = ContextVar(
    "current_user", default=None
)

# Context variable to store the current request ID
_current_request_id: ContextVar[Optional[str]] = ContextVar(
    "request_id", default=None
)


def set_current_user(user_session: RequestContext) -> None:
    """
    Set the current user context for the request.

    This should typically be called by middleware after authentication.

    Args:
        user_session: The authenticated user session
    """
    if user_session:
        app_logger.debug(
            f"Setting user context - user_id: {user_session.user_id}, "
            f"username: {user_session.username}"
        )
    _current_user_context.set(user_session)


def get_current_user() -> Optional[RequestContext]:
    """
    Get the current user from context.

    Returns:
        RequestContext if user is authenticated, None otherwise
    """
    return _current_user_context.get()


def get_current_user_id() -> Optional[str]:
    """
    Get the current user ID from context.

    Returns:
        User ID if user is authenticated, None otherwise
    """
    user = get_current_user()
    return user.user_id if user else None


def get_current_username() -> Optional[str]:
    """
    Get the current username from context.

    Returns:
        Username if user is authenticated, None otherwise
    """
    user = get_current_user()
    return user.username if user else None




def require_current_user() -> RequestContext:
    """
    Get the current user from context, raise exception if not authenticated.

    Returns:
        RequestContext if user is authenticated

    Raises:
        RuntimeError: If no user is authenticated in the current context
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("No authenticated user in current context")
    return user


def require_current_user_id() -> str:
    """
    Get the current user ID from context, raise exception if not authenticated.

    Returns:
        User ID if user is authenticated

    Raises:
        RuntimeError: If no user is authenticated in the current context
    """
    user = require_current_user()
    return user.user_id


def set_current_user_context(
    user_id: str,
    username: str,
    email: Optional[str] = None,
) -> None:
    """
    Helper to set current user context with minimal information.

    Used by auth middleware to set context for users.

    Args:
        user_id: User ID
        username: Username
        email: User email (optional)
    """
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    # Create a RequestContext with the provided information
    user_context = RequestContext(
        user_id=user_id,
        username=username,
        email=email,
        created_at=now,
        expires_at=now + timedelta(hours=24),
    )

    set_current_user(user_context)


def clear_current_user() -> None:
    """
    Clear the current user context.

    This is typically called at the end of request processing
    or in cleanup scenarios.
    """
    _current_user_context.set(None)


def is_authenticated() -> bool:
    """
    Check if there is an authenticated user in the current context.

    Returns:
        True if user is authenticated, False otherwise
    """
    return get_current_user() is not None


def get_context_summary() -> dict:
    """
    Get a summary of the current user context for debugging.

    Returns:
        Dictionary with current context information
    """
    user = get_current_user()
    if not user:
        return {"authenticated": False}

    return {
        "authenticated": True,
        "user_id": user.user_id,
        "username": user.username,
        "email": user.email,
        "expires_at": user.expires_at.isoformat() if user.expires_at else None,
    }


# ============================================================================
# REQUEST ID CONTEXT
# ============================================================================

def set_request_id(request_id: str) -> None:
    """
    Set the request ID for the current request.

    This should be called by middleware at the start of each request.

    Args:
        request_id: Unique identifier for the request
    """
    _current_request_id.set(request_id)


def get_request_id() -> Optional[str]:
    """
    Get the current request ID from context.

    Returns:
        Request ID if set, None otherwise
    """
    return _current_request_id.get()
