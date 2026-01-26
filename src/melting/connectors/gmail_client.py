"""
Gmail API Client

Handles Gmail OAuth and email operations via Gmail API.
Uses raw OAuth with httpx (no google-auth libraries).

Supports two authentication methods:
1. User OAuth (refresh tokens) - for user-connected Gmail accounts
2. Service Account with Domain-Wide Delegation - for system emails (no token expiry)
"""

import base64
import json
import os
import time
from datetime import datetime, timedelta
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import aiofiles
import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from melting.core.auth.user_context import get_current_user_id
from melting.core.exceptions import (
    ExternalServiceAuthException,
    SystemOperationException,
)
from melting.infra.client_rate_limiter import (
    InMemoryRateLimiter,
    PerUserRateLimiter,
)
from melting.infra.logging import app_logger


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

        # Rate limiting for email sending
        # Per-user: max 20 emails per minute
        self._per_user_limiter = PerUserRateLimiter(
            max_requests_per_window=20,
            window_seconds=60
        )
        # Platform-wide: max 500 emails per minute
        self._platform_limiter = InMemoryRateLimiter(
            max_requests_per_window=500,
            window_seconds=60
        )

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

                    # Check if this is an invalid_grant error (token revoked or expired)
                    if "invalid_grant" in error_body:
                        raise ExternalServiceAuthException(
                            service="gmail",
                            detail="Your Gmail connection has expired. Please reconnect your Gmail account."
                        )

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
        except (SystemOperationException, ExternalServiceAuthException):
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

    # ============================================
    # SERVICE ACCOUNT AUTHENTICATION
    # ============================================

    async def get_service_account_token(
        self,
        service_account_path: str,
        impersonate_email: str,
    ) -> str:
        """
        Get access token using service account with domain-wide delegation.

        This method creates a JWT signed with the service account's private key,
        then exchanges it for an access token that can send emails as the
        impersonated user.

        Args:
            service_account_path: Path to service account JSON key file
            impersonate_email: Email address to send as (must be in the Workspace domain)

        Returns:
            Access token string

        Raises:
            SystemOperationException: If authentication fails
        """
        try:
            # Load service account credentials
            async with aiofiles.open(service_account_path, "r") as f:
                content = await f.read()
                sa_creds = json.loads(content)

            # Create JWT header
            header = {
                "alg": "RS256",
                "typ": "JWT",
            }

            # Create JWT claims
            now = int(time.time())
            claims = {
                "iss": sa_creds["client_email"],
                "sub": impersonate_email,  # User to impersonate
                "scope": "https://www.googleapis.com/auth/gmail.send",
                "aud": "https://oauth2.googleapis.com/token",
                "iat": now,
                "exp": now + 3600,  # 1 hour
            }

            # Encode header and claims
            header_b64 = base64.urlsafe_b64encode(
                json.dumps(header).encode()
            ).rstrip(b"=").decode()
            claims_b64 = base64.urlsafe_b64encode(
                json.dumps(claims).encode()
            ).rstrip(b"=").decode()

            # Create signature input
            unsigned_jwt = f"{header_b64}.{claims_b64}"

            # Load private key and sign
            private_key = serialization.load_pem_private_key(
                sa_creds["private_key"].encode(),
                password=None,
            )
            signature = private_key.sign(
                unsigned_jwt.encode(),
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
            signature_b64 = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()

            # Complete JWT
            signed_jwt = f"{unsigned_jwt}.{signature_b64}"

            # Exchange JWT for access token
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                        "assertion": signed_jwt,
                    },
                )

                if response.status_code != 200:
                    error_body = response.text
                    app_logger.error(f"Service account token exchange failed: {error_body}")
                    raise SystemOperationException(
                        "Failed to get service account token"
                    )

                data = response.json()
                return data["access_token"]

        except FileNotFoundError:
            raise SystemOperationException(
                "Service account key file not found"
            )
        except json.JSONDecodeError:
            raise SystemOperationException(
                "Invalid service account key file format"
            )
        except SystemOperationException:
            raise
        except Exception as e:
            app_logger.error(f"Service account authentication failed: {e}")
            raise SystemOperationException(
                "Service account authentication failed", e
            )

    # ============================================
    # EMAIL METHODS
    # ============================================

    def _build_multipart_message(
        self,
        to_email: str,
        from_email: str,
        subject: str,
        body: str,
        attachments: List[Dict[str, Any]]
    ) -> MIMEMultipart:
        """
        Build a multipart MIME message with attachments.

        Args:
            to_email: Recipient email
            from_email: Sender email
            subject: Email subject
            body: Plain text body
            attachments: List of attachment dicts with filename, data, content_type

        Returns:
            MIMEMultipart message ready for sending
        """
        # Create multipart message container
        message = MIMEMultipart("mixed")
        message["To"] = to_email
        message["From"] = from_email
        message["Subject"] = subject

        # Add body as first part
        text_part = MIMEText(body, "plain")
        message.attach(text_part)

        # Add each attachment
        for attachment in attachments:
            filename = attachment["filename"]
            data = attachment["data"]
            content_type = attachment.get("content_type", "application/octet-stream")

            # Extract subtype from content_type (e.g., "pdf" from "application/pdf")
            if "/" in content_type:
                maintype, subtype = content_type.split("/", 1)
            else:
                maintype, subtype = "application", "octet-stream"

            # Create attachment part
            if maintype == "application":
                part = MIMEApplication(data, _subtype=subtype)
            else:
                # Fallback for other types
                part = MIMEApplication(data, _subtype="octet-stream")

            # Set Content-Disposition header for attachment
            part.add_header(
                "Content-Disposition",
                "attachment",
                filename=filename
            )
            message.attach(part)

        return message

    async def send_email(
        self,
        access_token: str,
        to_email: str,
        subject: str,
        body: str,
        from_email: str,
        thread_id: Optional[str] = None,
        attachments: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Send an email via Gmail API.

        Args:
            access_token: Valid Gmail access token
            to_email: Recipient email address
            subject: Email subject
            body: Email body (plain text)
            from_email: Sender email (Gmail address)
            thread_id: Optional Gmail thread ID to reply to an existing thread
            attachments: Optional list of attachments, each with:
                - filename: str (display name for attachment)
                - data: bytes (file content)
                - content_type: str (MIME type, e.g., "application/pdf")

        Returns:
            {
                "gmail_message_id": "...",
                "gmail_thread_id": "...",
                "labels": [...]
            }

        Raises:
            ValidationException: If daily send limit exceeded
            SystemOperationException: If sending fails
        """
        from melting.core.usage_tracking.gmail_usage_tracker import (
            gmail_usage_tracker,
        )

        # Get user_id for quota tracking
        user_id = get_current_user_id()

        # PRE-SEND: Check daily quota (Google enforces daily limits)
        if user_id:
            await gmail_usage_tracker.check_quota_available(1, user_id)

        # Enforce rate limits - platform-wide first, then per-user
        await self._platform_limiter.acquire()
        if user_id:
            await self._per_user_limiter.acquire_for_user(user_id)

        try:
            # Build MIME message - multipart if attachments, simple text otherwise
            if attachments:
                message = self._build_multipart_message(
                    to_email, from_email, subject, body, attachments
                )
            else:
                message = MIMEText(body, "plain")
                message["To"] = to_email
                message["From"] = from_email
                message["Subject"] = subject

            # Encode as base64url (Gmail API requirement)
            raw_message = base64.urlsafe_b64encode(
                message.as_bytes()
            ).decode("utf-8")

            # Build request body - include threadId for reply threading
            request_body: Dict[str, str] = {"raw": raw_message}
            if thread_id:
                request_body["threadId"] = thread_id

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.GMAIL_API_URL}/users/me/messages/send",
                    headers={"Authorization": f"Bearer {access_token}"},
                    json=request_body
                )

                if response.status_code == 200:
                    data = response.json()
                    app_logger.info(f"Email sent successfully, message_id: {data.get('id')}")

                    # POST-SEND: Track usage for daily quota enforcement
                    if user_id:
                        await gmail_usage_tracker.track_usage(
                            operation_type="send_email",
                            units_used=1,
                            user_id=user_id,
                            resource_type="email",
                            resource_id=data.get("id"),
                            metadata={
                                "to": to_email,
                                "thread_id": data.get("threadId"),
                            }
                        )

                    return {
                        "gmail_message_id": data.get("id"),
                        "gmail_thread_id": data.get("threadId"),
                        "labels": data.get("labelIds", [])
                    }

                elif response.status_code == 401:
                    raise SystemOperationException("Gmail access token expired or invalid")

                elif response.status_code == 403:
                    app_logger.error(f"Gmail permission denied: {response.text}")
                    raise SystemOperationException("Gmail permission denied")

                else:
                    app_logger.error(f"Gmail send failed {response.status_code}: {response.text}")
                    raise SystemOperationException("Failed to send email")

        except httpx.TimeoutException as e:
            raise SystemOperationException("Gmail send request timed out", e)
        except httpx.HTTPError as e:
            raise SystemOperationException("Gmail send request failed", e)
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Failed to send email", e)

    async def list_messages(
        self,
        access_token: str,
        query: str,
        max_results: int = 100
    ) -> List[Dict[str, Any]]:
        """
        List messages matching a query.

        Args:
            access_token: Valid Gmail access token
            query: Gmail search query (e.g., "from:user@example.com after:2024/01/01")
            max_results: Maximum messages to return

        Returns:
            List of message metadata: [{"id": "...", "threadId": "..."}, ...]

        Raises:
            SystemOperationException: If listing fails
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{self.GMAIL_API_URL}/users/me/messages",
                    headers={"Authorization": f"Bearer {access_token}"},
                    params={
                        "q": query,
                        "maxResults": max_results
                    }
                )

                if response.status_code == 200:
                    data = response.json()
                    return data.get("messages", [])

                elif response.status_code == 401:
                    raise SystemOperationException("Gmail access token expired or invalid")

                else:
                    app_logger.error(f"Gmail list failed {response.status_code}: {response.text}")
                    raise SystemOperationException("Failed to list Gmail messages")

        except httpx.TimeoutException as e:
            raise SystemOperationException("Gmail list request timed out", e)
        except httpx.HTTPError as e:
            raise SystemOperationException("Gmail list request failed", e)
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Failed to list Gmail messages", e)

    async def get_message(
        self,
        access_token: str,
        message_id: str,
        format: str = "full"
    ) -> Dict[str, Any]:
        """
        Get a single message by ID.

        Args:
            access_token: Valid Gmail access token
            message_id: Gmail message ID
            format: Response format ("full", "metadata", "minimal")

        Returns:
            Message data including headers and body

        Raises:
            SystemOperationException: If retrieval fails
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{self.GMAIL_API_URL}/users/me/messages/{message_id}",
                    headers={"Authorization": f"Bearer {access_token}"},
                    params={"format": format}
                )

                if response.status_code == 200:
                    return response.json()

                elif response.status_code == 401:
                    raise SystemOperationException("Gmail access token expired or invalid")

                elif response.status_code == 404:
                    raise SystemOperationException("Gmail message not found")

                else:
                    app_logger.error(f"Gmail get failed {response.status_code}: {response.text}")
                    raise SystemOperationException("Failed to get Gmail message")

        except httpx.TimeoutException as e:
            raise SystemOperationException("Gmail get request timed out", e)
        except httpx.HTTPError as e:
            raise SystemOperationException("Gmail get request failed", e)
        except SystemOperationException:
            raise
        except Exception as e:
            raise SystemOperationException("Failed to get Gmail message", e)

    def parse_message_headers(self, message: Dict[str, Any]) -> Dict[str, str]:
        """
        Extract common headers from a Gmail message.

        Args:
            message: Gmail message response

        Returns:
            Dict with from, to, subject, date headers
        """
        headers = {}
        payload = message.get("payload", {})

        for header in payload.get("headers", []):
            name = header.get("name", "").lower()
            if name in ["from", "to", "subject", "date"]:
                headers[name] = header.get("value", "")

        return headers

    def parse_message_body(self, message: Dict[str, Any]) -> str:
        """
        Extract plain text body from a Gmail message.

        Args:
            message: Gmail message response

        Returns:
            Plain text body (decoded from base64)
        """
        payload = message.get("payload", {})

        # Simple message with body directly in payload
        if "body" in payload and payload["body"].get("data"):
            return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8")

        # Multipart message - find text/plain part
        parts = payload.get("parts", [])
        for part in parts:
            if part.get("mimeType") == "text/plain":
                body_data = part.get("body", {}).get("data", "")
                if body_data:
                    return base64.urlsafe_b64decode(body_data).decode("utf-8")

            # Check nested parts
            nested_parts = part.get("parts", [])
            for nested in nested_parts:
                if nested.get("mimeType") == "text/plain":
                    body_data = nested.get("body", {}).get("data", "")
                    if body_data:
                        return base64.urlsafe_b64decode(body_data).decode("utf-8")

        return ""


# Singleton instance
gmail_client = GmailClient()
