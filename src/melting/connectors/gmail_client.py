"""
Gmail API Client

Handles Gmail OAuth and email operations via Gmail API.
Uses raw OAuth with httpx (no google-auth libraries).
"""

import os
from datetime import datetime, timedelta
from typing import Any, Dict
from urllib.parse import urlencode

import httpx

from melting.core.common.logging import app_logger
from melting.core.exceptions import SystemOperationException


class GmailClient:
    """Client for Gmail API operations"""

    # OAuth endpoints
    OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
    GMAIL_API_URL = "https://gmail.googleapis.com/gmail/v1"

    # Scopes needed for sending and reading emails
    SCOPES = [
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/userinfo.email",
    ]

    def __init__(self):
        self.client_id = os.getenv("GMAIL_CLIENT_ID")
        self.client_secret = os.getenv("GMAIL_CLIENT_SECRET")
        self.redirect_uri = os.getenv("GMAIL_REDIRECT_URI")

    # ============================================
    # OAUTH METHODS
    # ============================================

    def get_authorization_url(self, state: str) -> str:
        """
        Generate OAuth authorization URL for user to grant access.

        Args:
            state: State parameter for CSRF protection (should include user_id)

        Returns:
            Authorization URL to redirect user to
        """
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": " ".join(self.SCOPES),
            "access_type": "offline",  # Get refresh token
            "prompt": "consent",  # Force consent to get refresh token
            "state": state,
        }
        return f"{self.OAUTH_AUTH_URL}?{urlencode(params)}"

    async def exchange_code_for_tokens(self, code: str) -> Dict[str, Any]:
        """
        Exchange authorization code for access and refresh tokens.

        Args:
            code: Authorization code from OAuth callback

        Returns:
            {
                "access_token": "...",
                "refresh_token": "...",
                "expires_at": datetime,
                "email": "user@gmail.com"
            }

        Raises:
            SystemOperationException: If token exchange fails
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.OAUTH_TOKEN_URL,
                    data={
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": self.redirect_uri,
                    },
                )

                if response.status_code != 200:
                    error_body = response.text
                    app_logger.error(f"Gmail token exchange failed: {error_body}")
                    raise SystemOperationException("Failed to connect Gmail account")

                data = response.json()

                # Calculate expiration time
                expires_in = data.get("expires_in", 3600)
                expires_at = datetime.now() + timedelta(seconds=expires_in)

                # Get user's email address
                email = await self._get_user_email(data["access_token"])

                return {
                    "access_token": data["access_token"],
                    "refresh_token": data["refresh_token"],
                    "expires_at": expires_at,
                    "email": email,
                }

        except httpx.TimeoutException as e:
            raise SystemOperationException("Gmail OAuth request timed out", e)
        except httpx.HTTPError as e:
            raise SystemOperationException("Gmail OAuth request failed", e)
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Gmail OAuth failed", e)

    async def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        """
        Refresh an expired access token.

        Args:
            refresh_token: The refresh token

        Returns:
            {
                "access_token": "...",
                "expires_at": datetime
            }

        Raises:
            SystemOperationException: If refresh fails
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.OAUTH_TOKEN_URL,
                    data={
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                )

                if response.status_code != 200:
                    error_body = response.text
                    app_logger.error(f"Gmail token refresh failed: {error_body}")
                    raise SystemOperationException("Failed to refresh Gmail access")

                data = response.json()

                # Calculate expiration time
                expires_in = data.get("expires_in", 3600)
                expires_at = datetime.now() + timedelta(seconds=expires_in)

                return {
                    "access_token": data["access_token"],
                    "expires_at": expires_at,
                }

        except httpx.TimeoutException as e:
            raise SystemOperationException("Gmail token refresh timed out", e)
        except httpx.HTTPError as e:
            raise SystemOperationException("Gmail token refresh failed", e)
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Gmail token refresh failed", e)

    async def _get_user_email(self, access_token: str) -> str:
        """
        Get user's email address from Gmail API.

        Args:
            access_token: Valid access token

        Returns:
            User's email address
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{self.GMAIL_API_URL}/users/me/profile",
                    headers={"Authorization": f"Bearer {access_token}"},
                )

                if response.status_code != 200:
                    app_logger.error(f"Failed to get Gmail profile: {response.text}")
                    raise SystemOperationException("Failed to get Gmail profile")

                data = response.json()
                return data["emailAddress"]

        except httpx.HTTPError as e:
            raise SystemOperationException("Failed to get Gmail profile", e)
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Failed to get Gmail profile", e)


# Singleton instance
gmail_client = GmailClient()
