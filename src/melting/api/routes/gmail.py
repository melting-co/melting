"""
Gmail API Routes

Handles Gmail OAuth and email messaging operations.
"""

import secrets
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from melting.connectors.gmail_client import gmail_client
from melting.core.auth.user_context import get_current_user
from melting.core.common.encryption import decrypt_token, encrypt_token
from melting.core.common.logging import app_logger
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import AuthenticationException, ValidationException
from melting.core.response_handler import handle_exceptions

router = APIRouter(prefix="/api/gmail", tags=["Gmail"])


# ============================================
# REQUEST/RESPONSE MODELS
# ============================================


class GmailCallbackRequest(BaseModel):
    """OAuth callback request model"""

    code: str
    state: str


class GmailStatusResponse(BaseModel):
    """Gmail connection status response"""

    connected: bool
    email: Optional[str] = None
    connected_at: Optional[str] = None


# ============================================
# GMAIL OAUTH ROUTES
# ============================================


@handle_exceptions()
@router.get("/authorize")
async def gmail_authorize() -> Dict[str, Any]:
    """
    Get Gmail OAuth authorization URL.

    Returns URL to redirect user to for Gmail authorization.
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    # Generate state with user_id for CSRF protection
    state_token = secrets.token_urlsafe(32)
    state = f"{user.user_id}:{state_token}"

    authorization_url = gmail_client.get_authorization_url(state)

    app_logger.info(f"Gmail OAuth initiated for user: {user.user_id}")

    return {
        "status": "success",
        "data": {
            "authorization_url": authorization_url,
            "state": state,
        },
    }


@handle_exceptions()
@router.post("/callback")
async def gmail_callback(request: GmailCallbackRequest) -> Dict[str, Any]:
    """
    Handle Gmail OAuth callback.

    Exchanges authorization code for tokens and stores encrypted credentials.
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    # Validate state parameter (CSRF protection)
    state_parts = request.state.split(":", 1)
    if len(state_parts) != 2 or state_parts[0] != user.user_id:
        raise ValidationException("Invalid OAuth state")

    # Exchange code for tokens
    tokens = await gmail_client.exchange_code_for_tokens(request.code)

    # Encrypt tokens for storage
    access_token_encrypted = encrypt_token(tokens["access_token"])
    refresh_token_encrypted = encrypt_token(tokens["refresh_token"])

    # Store encrypted credentials
    await users_dao.update_gmail_credentials(
        user_id=user.user_id,
        access_token_encrypted=access_token_encrypted,
        refresh_token_encrypted=refresh_token_encrypted,
        expires_at=tokens["expires_at"],
        gmail_email=tokens["email"],
    )

    app_logger.info(f"Gmail connected for user: {user.user_id}, email: {tokens['email']}")

    return {
        "status": "success",
        "message": "Gmail account connected successfully",
        "data": {
            "email": tokens["email"],
        },
    }


@handle_exceptions()
@router.get("/callback")
async def gmail_callback_get(
    code: str = Query(...),
    state: str = Query(...),
) -> Dict[str, Any]:
    """
    Handle Gmail OAuth callback (GET version for browser redirect).

    This endpoint handles the redirect from Google's OAuth server.
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    # Validate state parameter (CSRF protection)
    state_parts = state.split(":", 1)
    if len(state_parts) != 2 or state_parts[0] != user.user_id:
        raise ValidationException("Invalid OAuth state")

    # Exchange code for tokens
    tokens = await gmail_client.exchange_code_for_tokens(code)

    # Encrypt tokens for storage
    access_token_encrypted = encrypt_token(tokens["access_token"])
    refresh_token_encrypted = encrypt_token(tokens["refresh_token"])

    # Store encrypted credentials
    await users_dao.update_gmail_credentials(
        user_id=user.user_id,
        access_token_encrypted=access_token_encrypted,
        refresh_token_encrypted=refresh_token_encrypted,
        expires_at=tokens["expires_at"],
        gmail_email=tokens["email"],
    )

    app_logger.info(f"Gmail connected for user: {user.user_id}, email: {tokens['email']}")

    return {
        "status": "success",
        "message": "Gmail account connected successfully",
        "data": {
            "email": tokens["email"],
        },
    }


@handle_exceptions()
@router.delete("/disconnect")
async def gmail_disconnect() -> Dict[str, Any]:
    """
    Disconnect Gmail account.

    Clears stored OAuth credentials.
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    await users_dao.clear_gmail_credentials(user.user_id)

    app_logger.info(f"Gmail disconnected for user: {user.user_id}")

    return {
        "status": "success",
        "message": "Gmail account disconnected",
    }


@handle_exceptions()
@router.get("/status")
async def gmail_status() -> Dict[str, Any]:
    """
    Get Gmail connection status.

    Returns whether Gmail is connected and associated email.
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    credentials = await users_dao.get_gmail_credentials(user.user_id)

    if not credentials:
        return {
            "status": "success",
            "data": {
                "connected": False,
            },
        }

    return {
        "status": "success",
        "data": {
            "connected": True,
            "email": credentials["gmail_email"],
            "connected_at": credentials["connected_at"].isoformat()
            if credentials["connected_at"]
            else None,
        },
    }
