"""
Authentication API Routes
"""
import os
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from melting.core.auth.auth_manager import get_auth_manager
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import (
    AuthenticationException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger
from melting.core.response_handler import handle_exceptions

router = APIRouter()

# Security configuration
IS_PRODUCTION = os.getenv("ENVIRONMENT", "").lower() in ["production", "prod"]


class LoginRequest(BaseModel):
    """Login request model"""
    username: str
    password: str


class LoginResponse(BaseModel):
    """Login response model"""
    status: Literal["success", "failed"]
    token: Optional[str] = None
    user_id: Optional[str] = None
    username: Optional[str] = None
    email: Optional[str] = None
    message: Optional[str] = None
    must_change_password: Optional[bool] = None


class RegisterRequest(BaseModel):
    """Register request model"""
    username: str
    email: str
    password: str


class ChangePasswordRequest(BaseModel):
    """Change password request model"""
    current_password: str
    new_password: str


class ForgotPasswordRequest(BaseModel):
    """Forgot password request model"""
    email: str


class ResetPasswordRequest(BaseModel):
    """Reset password request model"""
    token: str
    new_password: str


@handle_exceptions()
@router.post("/register")
async def register(request: RegisterRequest) -> Dict[str, Any]:
    """Register new user"""
    auth_manager = get_auth_manager()

    # Returns User model
    user = await auth_manager.register_user(
        username=request.username,
        email=request.email,
        password=request.password
    )

    return {
        "status": "success",
        "message": "User registered successfully",
        "data": {
            "user_id": user.id,  # Already a string ✅
            "username": user.username,
            "email": user.email,
            "created_at": user.created_at.isoformat()
        }
    }


@handle_exceptions()
@router.post("/login")
async def login(login_request: LoginRequest) -> LoginResponse:
    """Login with username and password"""
    auth_manager = get_auth_manager()

    # Validate input
    if not login_request.username.strip():
        raise ValidationException("Username is required")

    if not login_request.password:
        raise ValidationException("Password is required")

    app_logger.info(f"[AUTH] Login attempt - username: {login_request.username.strip()}")

    # Attempt login
    login_result = await auth_manager.login_user(
        username=login_request.username.strip(),
        password=login_request.password,
    )

    if not login_result:
        app_logger.info(f"[AUTH] Login failed for user: {login_request.username.strip()}")
        return LoginResponse(
            status="failed",
            message="Invalid username or password"
        )

    # Create response with JWT token following standard API format
    response_data = {
        "status": "success",
        "message": "Login successful",
        "data": {
            "token": login_result["token"],
            "user_id": login_result["user_id"],
            "username": login_result["username"],
            "email": login_result["email"],
            "must_change_password": login_result["must_change_password"]
        }
    }

    # Set session cookie
    json_response = JSONResponse(content=response_data)
    json_response.set_cookie(
        key="session_id",
        value=login_result["token"],
        httponly=True,
        secure=IS_PRODUCTION,  # Always secure in production
        samesite="strict",  # Strict for better CSRF protection
        max_age=24 * 60 * 60,  # 24 hours
    )

    return json_response


@handle_exceptions()
@router.post("/logout")
async def logout(request: Request) -> Dict[str, Any]:
    """Logout current user"""
    # Get session ID from cookie or Authorization header
    session_id = request.cookies.get("session_id")
    if not session_id:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_id = auth_header.replace("Bearer ", "")

    if not session_id:
        raise AuthenticationException("No active session")

    auth_manager = get_auth_manager()
    success = auth_manager.logout_user(session_id)

    if success:
        # Clear session cookie
        response = JSONResponse(
            content={"status": "success", "message": "Logout successful"}
        )
        response.delete_cookie(key="session_id")
        return response
    else:
        raise AuthenticationException("Session not found")


@handle_exceptions()
@router.get("/me")
async def get_current_user_info() -> Dict[str, Any]:
    """Get current authenticated user information"""
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    return {
        "status": "success",
        "data": {
            "user_id": user.user_id,
            "username": user.username,
            "email": user.email,
            "is_admin": user.is_admin,
        }
    }


@handle_exceptions()
@router.post("/change-password")
async def change_password(password_request: ChangePasswordRequest) -> Dict[str, Any]:
    """Change user password"""
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    # Don't allow same password
    if password_request.current_password == password_request.new_password:
        raise ValidationException("New password must be different from current password")

    auth_manager = get_auth_manager()
    result = await auth_manager.change_user_password(
        user_id=user.user_id,
        current_password=password_request.current_password,
        new_password=password_request.new_password
    )

    app_logger.info(f"User '{user.username}' changed password successfully")

    return result


@handle_exceptions()
@router.post("/forgot-password")
async def forgot_password(request: ForgotPasswordRequest) -> Dict[str, Any]:
    """
    Request a password reset email.

    Always returns success to prevent email enumeration attacks.
    """
    auth_manager = get_auth_manager()
    return await auth_manager.request_password_reset(email=request.email)


@handle_exceptions()
@router.post("/reset-password")
async def reset_password(request: ResetPasswordRequest) -> Dict[str, Any]:
    """
    Reset password using a valid reset token.

    The token is provided via email and expires after 1 hour.
    """
    auth_manager = get_auth_manager()
    return await auth_manager.reset_password(
        token=request.token,
        new_password=request.new_password
    )
