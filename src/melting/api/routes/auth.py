"""
Authentication API Routes - V2

V2 Changes:
- Email-only authentication (no username)
- Login/register use email as primary identifier
"""

import os
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr

from melting.api.response_handler import handle_exceptions
from melting.core.auth.auth_manager import auth_manager
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import AuthenticationException, ValidationException
from melting.infra.logging import app_logger

router = APIRouter()

# Security configuration
IS_PRODUCTION = os.getenv("ENVIRONMENT", "").lower() in ["production", "prod"]


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class LoginRequest(BaseModel):
    """Login request model (V2: email-only)"""

    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """Login response model"""

    status: Literal["success", "failed"]
    token: Optional[str] = None
    user_id: Optional[str] = None
    email: Optional[str] = None
    message: Optional[str] = None
    must_change_password: Optional[bool] = None


class RegisterRequest(BaseModel):
    """Register request model (V2: email-only, no username)"""

    email: EmailStr
    password: str


class ChangePasswordRequest(BaseModel):
    """Change password request model"""

    current_password: str
    new_password: str


class ForgotPasswordRequest(BaseModel):
    """Forgot password request model"""

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    """Reset password request model"""

    token: str
    new_password: str


# =============================================================================
# ROUTES
# =============================================================================


@router.post("/register")
@handle_exceptions
async def register(request: RegisterRequest) -> Dict[str, Any]:
    """Register new user (V2: email-only)"""
    user = await auth_manager.register_user(
        email=request.email,
        password=request.password,
    )

    return {
        "status": "success",
        "message": "User registered successfully",
        "data": {
            "user_id": user.id,
            "email": user.email,
            "created_at": user.created_at.isoformat(),
        },
    }


@router.post("/login")
@handle_exceptions
async def login(login_request: LoginRequest) -> LoginResponse:
    """Login with email and password (V2: email-only)"""
    # Validate input
    if not login_request.email.strip():
        raise ValidationException("Email is required")

    if not login_request.password:
        raise ValidationException("Password is required")

    app_logger.info(f"[AUTH] Login attempt - email: {login_request.email.strip()}")

    # Attempt login
    login_result = await auth_manager.login_user(
        email=login_request.email.strip(),
        password=login_request.password,
    )

    if not login_result:
        app_logger.info(f"[AUTH] Login failed for email: {login_request.email.strip()}")
        return LoginResponse(status="failed", message="Invalid email or password")

    # Create response with JWT token
    response_data = {
        "status": "success",
        "message": "Login successful",
        "data": {
            "token": login_result["token"],
            "user_id": login_result["user_id"],
            "email": login_result["email"],
            "must_change_password": login_result["must_change_password"],
        },
    }

    # Set session cookie
    # path="/" ensures cookie is sent for all API routes (critical when using Vite proxy)
    # samesite="lax" allows cookies on same-site requests and top-level navigations
    json_response = JSONResponse(content=response_data)
    json_response.set_cookie(
        key="session_id",
        value=login_result["token"],
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="lax",
        path="/",
        max_age=24 * 60 * 60,  # 24 hours
    )

    return json_response


@router.post("/logout")
@handle_exceptions
async def logout(request: Request) -> Dict[str, Any]:
    """Invalidate session and clear cookie."""
    # Get session ID from cookie or Authorization header
    session_id = request.cookies.get("session_id")
    if not session_id:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_id = auth_header.replace("Bearer ", "")

    if not session_id:
        raise AuthenticationException("No active session")

    success = auth_manager.logout_user(session_id)

    if success:
        response = JSONResponse(
            content={"status": "success", "message": "Logout successful"}
        )
        response.delete_cookie(key="session_id")
        return response
    else:
        raise AuthenticationException("Session not found")


@router.get("/me")
@handle_exceptions
async def get_current_user_info() -> Dict[str, Any]:
    """Get current authenticated user information"""
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    return {
        "status": "success",
        "data": {
            "user_id": user.user_id,
            "email": user.email,
            "is_admin": user.is_admin,
            "must_change_password": user.must_change_password,
        },
    }


@router.post("/change-password")
@handle_exceptions
async def change_password(password_request: ChangePasswordRequest) -> Dict[str, Any]:
    """Change user password"""
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    # Don't allow same password
    if password_request.current_password == password_request.new_password:
        raise ValidationException("New password must be different from current password")

    result = await auth_manager.change_user_password(
        user_id=user.user_id,
        current_password=password_request.current_password,
        new_password=password_request.new_password,
    )

    app_logger.info(f"User '{user.email}' changed password successfully")

    return result


@router.post("/forgot-password")
@handle_exceptions
async def forgot_password(request: ForgotPasswordRequest) -> Dict[str, Any]:
    """
    Request a password reset email.

    Always returns success to prevent email enumeration attacks.
    """
    return await auth_manager.request_password_reset(email=request.email)


@router.post("/reset-password")
@handle_exceptions
async def reset_password(request: ResetPasswordRequest) -> Dict[str, Any]:
    """
    Reset password using a valid reset token.

    The token is provided via email and expires after 1 hour.
    """
    return await auth_manager.reset_password(
        token=request.token,
        new_password=request.new_password,
    )
