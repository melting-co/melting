"""
Session utility functions for authentication.

Contains helper functions for extracting and managing user sessions from requests.
"""

from typing import Optional

from fastapi import Request

from melting_v2.core.auth.request_context import RequestContext
from melting_v2.core.exceptions import (
    AuthenticationException,
    SystemOperationException,
)


def get_session_id(request: Request) -> Optional[str]:
    """Extract session ID from request headers or cookies"""
    # Try Authorization header first
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header[7:]  # Remove "Bearer " prefix

    # Try session cookie
    return request.cookies.get("session_id")


async def get_current_session(request: Request) -> Optional[RequestContext]:
    """Get current user session from request"""
    # The middleware already handles JWT validation and sets user context
    # So we can just get the current user from the context
    try:
        from melting_v2.core.auth.user_context import get_current_user

        user_session = get_current_user()
        if user_session:
            return user_session
    except Exception as e:
        raise SystemOperationException(
            "Get Current Session failed",
            e
        )

    return None


async def require_session(request: Request) -> RequestContext:
    """Dependency to require valid session for protected routes"""
    session = await get_current_session(request)
    if not session:
        raise AuthenticationException("Authentication required")

    return session
