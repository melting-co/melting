"""
Gmail API Routes - V2

Handles Gmail OAuth and connection management.

Note: Auth is handled by JWTAuthMiddleware for all /api/* routes.
The GET /callback endpoint is public (OAuth redirect from Google).
"""

import hashlib
import hmac
import os
import time
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.connectors.gmail_client import gmail_client
from melting.core.auth.auth_config import get_jwt_secret
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.user_manager import user_manager
from melting.core.utils.encryption import encrypt_token
from melting.infra.logging import app_logger

# OAuth state expiration in seconds (10 minutes)
OAUTH_STATE_EXPIRY_SECONDS = 600

router = APIRouter()


# =============================================================================
# OAuth Helpers
# =============================================================================


def _generate_signed_state(user_id: str) -> str:
    """
    Generate a cryptographically signed OAuth state parameter.

    Format: {user_id}:{timestamp}:{signature}
    """
    timestamp = int(time.time())
    data = f"{user_id}:{timestamp}"
    signature = hmac.new(
        get_jwt_secret().encode(),
        data.encode(),
        hashlib.sha256,
    ).hexdigest()[:32]
    return f"{data}:{signature}"


def _validate_signed_state(state: str) -> str:
    """
    Validate a signed OAuth state parameter and return user_id.

    Raises ValidationException if invalid or expired.
    """
    parts = state.split(":")
    if len(parts) != 3:
        raise ValidationException("Invalid OAuth state format")

    user_id, timestamp_str, signature = parts

    try:
        timestamp = int(timestamp_str)
    except ValueError:
        raise ValidationException("Invalid OAuth state format")

    if time.time() - timestamp > OAUTH_STATE_EXPIRY_SECONDS:
        raise ValidationException("OAuth state expired")

    data = f"{user_id}:{timestamp_str}"
    expected_signature = hmac.new(
        get_jwt_secret().encode(),
        data.encode(),
        hashlib.sha256,
    ).hexdigest()[:32]

    if not hmac.compare_digest(signature, expected_signature):
        raise ValidationException("Invalid OAuth state signature")

    return user_id


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class GmailCallbackRequest(BaseModel):
    """OAuth callback request model"""

    code: str
    state: str


# =============================================================================
# ROUTES
# =============================================================================


@router.get("/authorize")
@handle_exceptions
async def gmail_authorize(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get Gmail OAuth authorization URL.

    Returns URL to redirect user to for Gmail authorization.
    The state parameter is cryptographically signed to prevent CSRF attacks.
    """
    state = _generate_signed_state(current_user.user_id)
    authorization_url = gmail_client.get_authorization_url(state)

    app_logger.info(f"Gmail OAuth initiated for user: {current_user.user_id}")

    return {
        "status": "success",
        "data": {
            "authorization_url": authorization_url,
            "state": state,
        },
    }


@router.post("/callback")
@handle_exceptions
async def gmail_callback(
    request: GmailCallbackRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Handle Gmail OAuth callback (POST version for API calls).

    Exchanges authorization code for tokens and stores encrypted credentials.
    """
    state_user_id = _validate_signed_state(request.state)

    if state_user_id != current_user.user_id:
        raise ValidationException("OAuth state user mismatch")

    tokens = await gmail_client.exchange_code_for_tokens(request.code)

    access_token_encrypted = encrypt_token(tokens["access_token"])
    refresh_token_encrypted = encrypt_token(tokens["refresh_token"])

    await user_manager.update_gmail_credentials(
        user_id=current_user.user_id,
        access_token_encrypted=access_token_encrypted,
        refresh_token_encrypted=refresh_token_encrypted,
        expires_at=tokens["expires_at"],
        gmail_email=tokens["email"],
    )

    app_logger.info(f"Gmail connected for user: {current_user.user_id}, email: {tokens['email']}")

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
    No JWT auth required since it's a browser redirect - security via signed state.
    """
    frontend_url = os.getenv("FRONTEND_URL")
    if not frontend_url:
        raise ValidationException("FRONTEND_URL environment variable is not configured")

    try:
        user_id = _validate_signed_state(state)

        tokens = await gmail_client.exchange_code_for_tokens(code)

        access_token_encrypted = encrypt_token(tokens["access_token"])
        refresh_token_encrypted = encrypt_token(tokens["refresh_token"])

        await user_manager.update_gmail_credentials(
            user_id=user_id,
            access_token_encrypted=access_token_encrypted,
            refresh_token_encrypted=refresh_token_encrypted,
            expires_at=tokens["expires_at"],
            gmail_email=tokens["email"],
        )

        app_logger.info(f"Gmail connected for user: {user_id}, email: {tokens['email']}")

        return RedirectResponse(url=f"{frontend_url}/settings?gmail=connected")

    except Exception as e:
        app_logger.error(f"Gmail OAuth callback failed: {e}")
        return RedirectResponse(url=f"{frontend_url}/settings?gmail=error")


@router.delete("/disconnect")
@handle_exceptions
async def gmail_disconnect(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Clear stored OAuth credentials for Gmail."""
    await user_manager.clear_gmail_credentials(current_user.user_id)

    app_logger.info(f"Gmail disconnected for user: {current_user.user_id}")

    return {
        "status": "success",
        "message": "Gmail account disconnected",
    }


@router.get("/status")
@handle_exceptions
async def gmail_status(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get Gmail connection status for current user."""
    gmail_info = await user_manager.get_gmail_info(current_user.user_id)

    return {
        "status": "success",
        "data": {
            "connected": gmail_info is not None and gmail_info.gmail_email is not None,
            "email": gmail_info.gmail_email if gmail_info else None,
        },
    }


@router.get("/test-request/status")
@handle_exceptions
async def get_test_request_status(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Get current user's Gmail test request status."""
    data = await user_manager.get_gmail_request_status(current_user.user_id)
    return {"status": "success", "data": data}


@router.post("/test-request")
@handle_exceptions
async def submit_test_request(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Submit a Gmail test user access request."""
    data = await user_manager.submit_gmail_test_request(current_user.user_id)
    return {"status": "success", "data": data}
