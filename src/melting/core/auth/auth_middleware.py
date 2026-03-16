"""
JWT Authentication Middleware

This module provides middleware for automatic JWT token validation on protected routes.
It handles token extraction from Authorization headers and sets up the user context.
"""
# Authentication requires careful exception handling for security

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError

from melting.core.auth.auth_config import get_jwt_secret
from melting.core.auth.request_context import RequestContext
from melting.core.auth.request_context_cache import get_request_context_cache
from melting.core.auth.user_context import (
    clear_current_user,
    get_current_user,
    set_current_user,
)
from melting.core.dao import users_dao
from melting.core.exceptions import AuthenticationException
from melting.infra.logging import app_logger
from melting.infra.sentry import clear_user_context, set_user_context

# JWT Configuration
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24


class JWTPayload(BaseModel):
    """Pydantic model for JWT payload validation"""

    user_id: str
    is_admin: Optional[bool] = None  # Admin flag from user record
    iat: Optional[int] = None  # Standard JWT issued at time
    exp: Optional[int] = None  # Standard JWT expiration time

    def get_created_at(self) -> datetime:
        """Get created_at as datetime from iat"""
        if self.iat:
            return datetime.fromtimestamp(self.iat, tz=timezone.utc)
        else:
            # Default to now if iat not found
            return datetime.now(timezone.utc)

    def get_expires_at(self) -> datetime:
        """Get expires_at as datetime from exp"""
        if self.exp:
            return datetime.fromtimestamp(self.exp, tz=timezone.utc)
        else:
            # Default to 24 hours from now if exp not found
            return datetime.now(timezone.utc) + timedelta(hours=24)


class JWTAuthMiddleware:
    """JWT Authentication Middleware for FastAPI"""

    def __init__(self, app):
        self.app = app

    async def _validate_user_exists(self, user_id: str):
        """
        Validate that a user exists in the database.
        Returns User model if valid.
        Raises AuthenticationException if invalid.

        V2: No username validation - email is the primary identifier.
        """
        user = await users_dao.get_by_id(user_id)
        if not user:
            app_logger.warning(
                f"Authentication failed: User {user_id} not found in database"
            )
            raise AuthenticationException("Invalid authentication: user not found")

        return user

    async def __call__(self, scope, receive, send):
        """ASGI interface for JWT authentication middleware"""


        if scope["type"] != "http":
            # Skip authentication for non-HTTP requests
            await self.app(scope, receive, send)
            return

        path = scope["path"]
        method = scope.get("method", "")

        is_protected = self._is_protected_endpoint(path, method)
        is_optional_auth = self._is_optional_auth_endpoint(path)

        # Skip authentication entirely for public endpoints (not optional-auth)
        if not is_protected and not is_optional_auth:
            clear_current_user()
            await self.app(scope, receive, send)
            return

        # Extract token from Authorization header or cookies
        headers = dict(scope.get("headers"))
        auth_header = headers.get(b"authorization", b"").decode()  # optional HTTP header

        token = None
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]  # Remove "Bearer " prefix
        else:
            # Try session cookie as fallback
            cookie_header = headers.get(b"cookie", b"").decode()  # optional HTTP header
            if cookie_header:
                # Parse cookies to find session_id
                cookies = {}
                for cookie in cookie_header.split("; "):
                    if "=" in cookie:
                        key, value = cookie.split("=", 1)
                        cookies[key] = value
                token = cookies.get("session_id")

        user_session = None
        if token:
            # Validate token format and decode JWT (no database validation here)
            try:
                user_session = await self._validate_and_decode_jwt(token)
                app_logger.debug(
                    f"JWT decoded successfully for user: {user_session.email}"
                )
            except AuthenticationException as e:
                app_logger.warning(f"JWT validation failed: {e.detail}")
                # For protected endpoints, return 401 immediately on invalid token
                response = JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"detail": str(e.detail)},
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await response(scope, receive, send)
                return


        # Try to get cached data first
        cache = get_request_context_cache()
        cached_data = None
        if user_session:
            cached_data = cache.get(user_session.user_id)
            if cached_data:
                # Populate RequestContext from cache (V2: email is primary identifier)
                user_session.email = cached_data["email"]
                user_session.is_admin = cached_data["is_admin"]
                user_session.must_change_password = cached_data.get("must_change_password", False)

                # Mark that we have cached data (skip DB validation)
                user_session._from_cache = True
                app_logger.debug(
                    f"🔐 Using cached session for user '{user_session.email}'"
                )

        # Validate user exists in database
        # Skip if we got data from cache
        if (
            user_session
            and not user_session.user
            and not getattr(user_session, "_from_cache", False)
        ):
            try:
                user = await self._validate_user_exists(user_session.user_id)
                # Cache the validated user and fill in missing details (V2: email is primary)
                user_session.user = user
                user_session.email = user.email
                user_session.is_admin = user.is_admin
                user_session.must_change_password = user.must_change_password

                app_logger.info(
                    f"✓ Database validation successful for user '{user.email}'"
                )

                # Cache the user data for future requests
                cache_data = {
                    "email": user_session.email,
                    "is_admin": user_session.is_admin,
                    "must_change_password": user_session.must_change_password,
                }
                cache.set(user_session.user_id, cache_data)
                app_logger.debug(
                    f"Cached data for user {user_session.email}"
                )

            except AuthenticationException as e:
                app_logger.warning(f"Database validation failed: {e.detail}")
                # Clear the user context if validation fails
                clear_current_user()
                # Return 401 for protected endpoints
                response = JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"detail": str(e.detail)},
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await response(scope, receive, send)
                return

        # Set user context (thread-local for business logic)
        set_current_user(user_session)

        # Set Sentry user context for error tracking
        if user_session:
            set_user_context(user_session.user_id, user_session.email)
        else:
            clear_user_context()

        # Set user_id in ASGI scope state for downstream middleware (e.g., rate limiter)
        if user_session:
            scope.setdefault("state", {})["user_id"] = user_session.user_id

        # Check if this is a protected endpoint that requires authentication
        # Skip 401 for optional-auth endpoints (they handle missing auth themselves)
        if is_protected and not is_optional_auth and not user_session:
            response = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Authentication required"},
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        # Log request for protected endpoints
        if user_session and self._is_protected_endpoint(path, method):
            app_logger.info(
                f"📍 {method} {path} - User: '{user_session.email}'"
            )

        await self.app(scope, receive, send)

    def _is_protected_endpoint(self, path: str, method: str = "") -> bool:
        """Check if endpoint requires authentication"""
        # Public endpoints that don't require authentication
        public_endpoints = [
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/test-sentry",  # Temporary - remove after testing
            "/api/auth/forgot-password",  # Password reset request (no auth needed)
            "/api/auth/reset-password",  # Password reset with token (no auth needed)
            "/api/auth/admin/login",
            "/api/auth/mfa/verify-login",  # MFA verification during login
            "/api/gmail/callback",  # OAuth callback from Google (no JWT in browser redirect)
            "/api/internal/",  # Internal microservice callbacks (authenticated via Bearer token, not JWT)
            "/api/mcp/token",  # OAuth token endpoint (clients call this, not users)
            "/api/mcp/revoke",  # OAuth token revocation (requires valid token)
            "/api/mcp/register",  # OAuth dynamic client registration (RFC 7591)
            "/.well-known/",  # OAuth metadata endpoints
            "/mcp/",  # MCP server handles auth via JWTVerifier
            "/api/health",
            "/health",
            "/assets/",
            "/logo.png",
            "/favicon.ico",
            # OpenAPI schema endpoints disabled for security
            # "/openapi.json"
        ]

        # Prompts: list and static endpoints are public, /hydrated uses optional auth
        if path.startswith("/api/prompts") and not path.endswith("/hydrated"):
            return False

        # Method-specific public endpoints (tuple of path, method)
        # These are only public for specific HTTP methods
        method_specific_public = [
            ("/api/admin/applications", "POST"),  # Public application submission
        ]

        # Special case for root path
        if path == "/":
            return False

        # Check method-specific public endpoints first
        for public_path, allowed_method in method_specific_public:
            if path == public_path and method.upper() == allowed_method:
                return False

        # Check if path starts with any public endpoint
        for public_path in public_endpoints:
            if path.startswith(public_path):
                return False

        # Only /api/ endpoints require authentication
        return path.startswith("/api/")

    def _is_optional_auth_endpoint(self, path: str) -> bool:
        """
        Check if endpoint uses optional authentication.

        These endpoints:
        - Try to read auth (set user context if available)
        - Don't require auth (no 401 if missing)
        - Handle unauthenticated users themselves (e.g., redirect to login)
        """
        optional_auth_endpoints = [
            "/api/mcp/authorize",  # OAuth: redirects to login if not authenticated
        ]

        for endpoint in optional_auth_endpoints:
            if path.startswith(endpoint):
                return True
        return False

    async def _validate_and_decode_jwt(self, token: str) -> Optional[RequestContext]:
        """Validate JWT token format and decode it (no database validation here)"""
        try:
            # Basic token format validation
            if not token:
                raise AuthenticationException("Invalid token format")

            # JWT should have 3 parts separated by dots
            token_parts = token.split(".")
            if len(token_parts) != 3:
                raise AuthenticationException("Invalid JWT token structure")

            # Check if token parts are not empty
            if not all(part.strip() for part in token_parts):
                raise AuthenticationException("Invalid JWT token parts")

            # Decode JWT token
            payload = jwt.decode(token, get_jwt_secret(), algorithms=["HS256"])

            # Validate required fields using Pydantic model
            try:
                jwt_payload = JWTPayload(**payload)
            except ValidationError as e:
                app_logger.warning(f"JWT payload validation failed: {e}")
                raise AuthenticationException(
                    "Invalid token payload: missing required fields"
                )

            # Create user session from validated JWT payload
            # V2: email is extracted from JWT payload (set during login)
            return RequestContext(
                user_id=jwt_payload.user_id,
                email=payload["email"],  # V2: email in JWT payload
                is_admin=jwt_payload.is_admin or False,
                session_id=token,
                created_at=jwt_payload.get_created_at(),
                expires_at=jwt_payload.get_expires_at(),
            )

        except jwt.ExpiredSignatureError:
            app_logger.warning("JWT validation failed: Token has expired")
            raise AuthenticationException("Token has expired")
        except jwt.InvalidTokenError as e:
            app_logger.warning(f"JWT validation failed: Invalid JWT token: {str(e)}")
            raise AuthenticationException("Invalid JWT token")
        except AuthenticationException as e:
            # Re-raise authentication exceptions as-is
            app_logger.warning(f"JWT validation failed: {e.detail}")
            raise
        except Exception as e:
            app_logger.error(f"Unexpected error during JWT validation: {e}")
            raise AuthenticationException("Token validation failed")


def get_current_user_from_request(request) -> Optional[RequestContext]:
    """Get current user from request state (set by middleware)"""
    return getattr(request.state, "user", None)


def require_user_from_request(request) -> RequestContext:
    """Get current user from request state, raise exception if not found"""
    user = get_current_user_from_request(request)
    if not user:
        raise AuthenticationException("Authentication required")
    return user


def verify_jwt_token(token: str) -> dict:
    """Verify JWT token and return user context (V2: no username)"""
    try:
        # Decode JWT token
        payload = jwt.decode(token, get_jwt_secret(), algorithms=["HS256"])

        # Extract user information (V2: email is primary identifier)
        return {
            "uid": payload["user_id"],
            "email": payload["email"],
            "exp": payload["exp"],
        }

    except jwt.ExpiredSignatureError:
        raise AuthenticationException("Token has expired")
    except jwt.InvalidTokenError as e:
        app_logger.warning(f"JWT token error: {str(e)}")
        raise AuthenticationException("Invalid token")


# ============================================
# ADMIN AUTHORIZATION DEPENDENCY
# ============================================

def require_admin() -> RequestContext:
    """
    FastAPI dependency that requires admin access.

    Usage:
        from fastapi import Depends
        from melting.core.auth.auth_middleware import require_admin

        @router.get("/admin/users")
        async def list_users(user: RequestContext = Depends(require_admin)):
            ...

    Returns:
        RequestContext for the authenticated admin user

    Raises:
        HTTPException 401 if not authenticated
        HTTPException 403 if not an admin
    """
    from fastapi import HTTPException

    user = get_current_user()
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user
