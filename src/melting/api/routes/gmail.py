"""
Gmail API Routes

Handles Gmail OAuth and email messaging operations.
"""

import hashlib
import hmac
import os
import time
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from melting.connectors.gmail_client import gmail_client
from melting.core.auth.auth_config import get_jwt_secret
from melting.core.auth.user_context import get_current_user
from melting.core.common.encryption import encrypt_token
from melting.core.common.logging import app_logger
from melting.core.exceptions import AuthenticationException, ValidationException
from melting.core.response_handler import handle_exceptions
from melting.core.user_manager import user_manager

# OAuth state expiration in seconds (10 minutes)
OAUTH_STATE_EXPIRY_SECONDS = 600

# ============================================
# OAuth Helpers 
# ============================================

def _generate_signed_state(user_id: str) -> str:
    """
    Generate a cryptographically signed OAuth state parameter.

    Format: {user_id}:{timestamp}:{signature}
    The signature is an HMAC-SHA256 of "{user_id}:{timestamp}" using JWT secret.
    """
    timestamp = int(time.time())
    data = f"{user_id}:{timestamp}"
    signature = hmac.new(
        get_jwt_secret().encode(),
        data.encode(),
        hashlib.sha256
    ).hexdigest()[:32]
    return f"{data}:{signature}"


def _validate_signed_state(state: str) -> str:
    """
    Validate a signed OAuth state parameter.

    Returns the user_id if valid.
    Raises ValidationException if invalid or expired.
    """
    parts = state.split(":")
    if len(parts) != 3:
        raise ValidationException("Invalid OAuth state format")

    user_id, timestamp_str, signature = parts

    # Validate timestamp
    try:
        timestamp = int(timestamp_str)
    except ValueError:
        raise ValidationException("Invalid OAuth state format")

    # Check expiration
    if time.time() - timestamp > OAUTH_STATE_EXPIRY_SECONDS:
        raise ValidationException("OAuth state expired")

    # Verify signature
    data = f"{user_id}:{timestamp_str}"
    expected_signature = hmac.new(
        get_jwt_secret().encode(),
        data.encode(),
        hashlib.sha256
    ).hexdigest()[:32]

    if not hmac.compare_digest(signature, expected_signature):
        raise ValidationException("Invalid OAuth state signature")

    return user_id

router = APIRouter(prefix="/api/gmail", tags=["Gmail"])


# ============================================
# REQUEST/RESPONSE MODELS
# ============================================


class GmailCallbackRequest(BaseModel):
    """OAuth callback request model"""

    code: str
    state: str


# ============================================
# GMAIL OAUTH ROUTES
# ============================================


@handle_exceptions()
@router.get("/authorize")
async def gmail_authorize() -> Dict[str, Any]:
    """
    Get Gmail OAuth authorization URL.

    Returns URL to redirect user to for Gmail authorization.
    The state parameter is cryptographically signed to prevent CSRF attacks.
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    # Generate cryptographically signed state for CSRF protection
    state = _generate_signed_state(user.user_id)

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
    Handle Gmail OAuth callback (POST version for API calls).

    Exchanges authorization code for tokens and stores encrypted credentials.
    Validates the cryptographically signed state parameter.
    """
    user = get_current_user()
    if not user:
        raise AuthenticationException("Not authenticated")

    # Validate signed state and extract user_id
    state_user_id = _validate_signed_state(request.state)

    # Verify state user_id matches authenticated user
    if state_user_id != user.user_id:
        raise ValidationException("OAuth state user mismatch")

    # Exchange code for tokens
    tokens = await gmail_client.exchange_code_for_tokens(request.code)

    # Encrypt tokens for storage
    access_token_encrypted = encrypt_token(tokens["access_token"])
    refresh_token_encrypted = encrypt_token(tokens["refresh_token"])

    # Store encrypted credentials
    await user_manager.update_gmail_credentials(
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


@router.get("/callback")
async def gmail_callback_get(
    code: str = Query(...),
    state: str = Query(...),
) -> RedirectResponse:
    """
    Handle Gmail OAuth callback (GET version for browser redirect).

    This endpoint handles the redirect from Google's OAuth server.
    Note: This endpoint does NOT require JWT auth since it's a browser
    redirect from Google. Security is ensured by cryptographically signed state.

    Note: No @handle_exceptions() decorator - this endpoint must always
    redirect the browser, even on errors, rather than returning JSON.
    """
    frontend_url = os.getenv("FRONTEND_URL")
    if not frontend_url:
        raise ValidationException("FRONTEND_URL environment variable is not configured")

    try:
        # Validate signed state and extract user_id
        user_id = _validate_signed_state(state)

        # Exchange code for tokens
        tokens = await gmail_client.exchange_code_for_tokens(code)

        # Encrypt tokens for storage
        access_token_encrypted = encrypt_token(tokens["access_token"])
        refresh_token_encrypted = encrypt_token(tokens["refresh_token"])

        # Store encrypted credentials
        await user_manager.update_gmail_credentials(
            user_id=user_id,
            access_token_encrypted=access_token_encrypted,
            refresh_token_encrypted=refresh_token_encrypted,
            expires_at=tokens["expires_at"],
            gmail_email=tokens["email"],
        )

        app_logger.info(f"Gmail connected for user: {user_id}, email: {tokens['email']}")

        # Redirect back to settings page on success
        return RedirectResponse(url=f"{frontend_url}/?tab=settings&gmail=connected")

    except Exception as e:
        app_logger.error(f"Gmail OAuth callback failed: {e}")
        # Redirect back to settings page with error
        return RedirectResponse(url=f"{frontend_url}/?tab=settings&gmail=error")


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

    await user_manager.clear_gmail_credentials(user.user_id)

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

    credentials = await user_manager.get_gmail_credentials(user.user_id)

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