"""
MCP OAuth 2.1 Manager

Handles OAuth 2.1 authentication flows for MCP server:
- Authorization code flow with PKCE
- Token issuance and refresh with rotation
- Dynamic client registration
- CIMD (Client ID Metadata Document) support
"""

import base64
import hashlib
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx
import jwt

from melting.core.auth.auth_config import get_jwt_secret
from melting.core.dao.mcp_oauth_dao import mcp_oauth_dao
from melting.core.exceptions import ValidationException
from melting.infra.logging import app_logger

# JWT settings for OAuth tokens
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRES_HOURS = 1
REFRESH_TOKEN_EXPIRES_DAYS = 30
AUTHORIZATION_CODE_EXPIRES_SECONDS = 600  # 10 minutes per OAuth 2.1 spec
REFRESH_TOKEN_GRACE_PERIOD_SECONDS = 300

# Consent request TTL
CONSENT_REQUEST_TTL_SECONDS = 600  # 10 minutes

# CIMD cache TTL
CIMD_CACHE_TTL_SECONDS = 3600  # 1 hour

# Available scopes
VALID_SCOPES = {"mcp:read", "mcp:write"}


class McpOAuthManager:
    """Manages OAuth 2.1 flows for MCP authentication."""

    def __init__(self):
        # In-memory consent request storage (TTL-based)
        # Key: consent_request_id, Value: {params, user_id, created_at}
        self._consent_requests: Dict[str, Dict[str, Any]] = {}

        # In-memory CIMD cache
        # Key: client_id URL hash, Value: {metadata, fetched_at}
        self._cimd_cache: Dict[str, Dict[str, Any]] = {}

        # In-memory revocation cache for critical revocations
        # Key: JTI, Value: revoked_at timestamp
        self._revoked_jtis: Dict[str, float] = {}

    # =========================================================================
    # PKCE VALIDATION
    # =========================================================================

    def validate_pkce(
        self,
        code_verifier: str,
        code_challenge: str,
        code_challenge_method: str,
    ) -> bool:
        """
        Validate PKCE code_verifier against stored code_challenge.

        Only S256 method is supported per OAuth 2.1 spec.
        """
        if code_challenge_method != "S256":
            raise ValidationException("Only S256 code_challenge_method is supported")

        # S256: BASE64URL(SHA256(code_verifier)) == code_challenge
        verifier_hash = hashlib.sha256(code_verifier.encode("ascii")).digest()
        computed_challenge = (
            base64.urlsafe_b64encode(verifier_hash).rstrip(b"=").decode("ascii")
        )

        return secrets.compare_digest(computed_challenge, code_challenge)

    # =========================================================================
    # CONSENT REQUEST MANAGEMENT
    # =========================================================================

    def create_consent_request(
        self,
        user_id: str,
        client_id: str,
        redirect_uri: str,
        code_challenge: str,
        code_challenge_method: str,
        scope: str,
        state: Optional[str] = None,
        resource: Optional[str] = None,
    ) -> str:
        """
        Store consent request params and return a consent_request_id.

        Used to preserve OAuth params while user is redirected to consent page.
        """
        self._cleanup_expired_consent_requests()

        consent_request_id = secrets.token_urlsafe(32)

        self._consent_requests[consent_request_id] = {
            "user_id": user_id,
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "code_challenge": code_challenge,
            "code_challenge_method": code_challenge_method,
            "scope": scope,
            "state": state,
            "resource": resource,
            "created_at": time.time(),
        }

        return consent_request_id

    def get_consent_request(
        self, consent_request_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get consent request by ID. Validates user_id matches.

        Returns None if not found, expired, or user mismatch.
        """
        self._cleanup_expired_consent_requests()

        request = self._consent_requests.get(consent_request_id)
        if not request:
            return None

        if request["user_id"] != user_id:
            return None

        # Don't include internal fields in response
        return {
            "client_id": request["client_id"],
            "redirect_uri": request["redirect_uri"],
            "scope": request["scope"],
            "state": request["state"],
            "resource": request["resource"],
        }

    def consume_consent_request(
        self, consent_request_id: str, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get and delete consent request (single use).

        Returns full request data including PKCE params.
        """
        self._cleanup_expired_consent_requests()

        request = self._consent_requests.get(consent_request_id)
        if not request:
            return None

        if request["user_id"] != user_id:
            return None

        # Remove from storage (single use)
        del self._consent_requests[consent_request_id]

        return request

    def _cleanup_expired_consent_requests(self):
        """Remove expired consent requests."""
        now = time.time()
        expired = [
            rid
            for rid, req in self._consent_requests.items()
            if now - req["created_at"] > CONSENT_REQUEST_TTL_SECONDS
        ]
        for rid in expired:
            del self._consent_requests[rid]

    # =========================================================================
    # CLIENT VALIDATION
    # =========================================================================

    async def validate_client(
        self,
        client_id: str,
        redirect_uri: str,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        Validate client_id and redirect_uri.

        For CIMD clients (URL-based client_id), fetches and validates metadata.
        For registered clients, looks up in database.
        """
        # Check if client_id is a URL (CIMD)
        if client_id.startswith("http://") or client_id.startswith("https://"):
            return await self._validate_cimd_client(client_id, redirect_uri)

        # Registered client - lookup in database
        client = await mcp_oauth_dao.get_client(client_id)
        if not client:
            return False, None, "invalid_client"

        # Validate redirect_uri
        if redirect_uri not in client["redirect_uris"]:
            return False, None, "invalid_redirect_uri"

        return True, client, None

    async def _validate_cimd_client(
        self,
        client_id: str,
        redirect_uri: str,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """Validate CIMD (URL-based) client."""
        metadata = await self.fetch_client_metadata(client_id)
        if not metadata:
            return False, None, "invalid_client"

        # Validate required fields exist in metadata
        if "client_id" not in metadata:
            app_logger.warning(f"CIMD metadata missing client_id: {client_id}")
            return False, None, "invalid_client"

        if "redirect_uris" not in metadata:
            app_logger.warning(f"CIMD metadata missing redirect_uris: {client_id}")
            return False, None, "invalid_client"

        if "client_name" not in metadata:
            app_logger.warning(f"CIMD metadata missing client_name: {client_id}")
            return False, None, "invalid_client"

        # Validate client_id in metadata matches
        if metadata["client_id"] != client_id:
            app_logger.warning(
                f"CIMD client_id mismatch: expected {client_id}, "
                f"got {metadata['client_id']}"
            )
            return False, None, "invalid_client"

        # Validate redirect_uri
        redirect_uris = metadata["redirect_uris"]
        if redirect_uri not in redirect_uris:
            return False, None, "invalid_redirect_uri"

        # Validate grant types include authorization_code (required field)
        if "grant_types" not in metadata:
            app_logger.warning(f"CIMD metadata missing grant_types: {client_id}")
            return False, None, "invalid_client"

        grant_types = metadata["grant_types"]
        if "authorization_code" not in grant_types:
            return False, None, "unauthorized_client"

        # Validate public client - token_endpoint_auth_method must be "none" if present
        if "token_endpoint_auth_method" in metadata:
            if metadata["token_endpoint_auth_method"] != "none":  # noqa: S105
                return False, None, "invalid_client"

        # Ensure client exists in our database (create if needed)
        existing = await mcp_oauth_dao.get_client(client_id)
        if not existing:
            await mcp_oauth_dao.create_client(
                client_id=client_id,
                client_name=metadata["client_name"],
                redirect_uris=redirect_uris,
                grant_types=grant_types,
            )

        return True, metadata, None

    async def fetch_client_metadata(self, client_id_url: str) -> Optional[Dict[str, Any]]:
        """
        Fetch CIMD metadata from client_id URL.

        Implements caching to avoid repeated fetches.
        """
        cache_key = hashlib.sha256(client_id_url.encode()).hexdigest()

        # Check cache
        cached = self._cimd_cache.get(cache_key)
        if cached:
            if time.time() - cached["fetched_at"] < CIMD_CACHE_TTL_SECONDS:
                return cached["metadata"]
            else:
                del self._cimd_cache[cache_key]

        # Fetch metadata
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(client_id_url)
                response.raise_for_status()
                metadata = response.json()

            # Cache result
            self._cimd_cache[cache_key] = {
                "metadata": metadata,
                "fetched_at": time.time(),
            }

            return metadata

        except httpx.HTTPStatusError as e:
            app_logger.warning(f"CIMD fetch failed for {client_id_url}: HTTP {e.response.status_code}")
            return None
        except httpx.RequestError as e:
            app_logger.warning(f"CIMD fetch failed for {client_id_url}: {e}")
            return None
        except Exception as e:
            app_logger.warning(f"CIMD fetch failed for {client_id_url}: {e}")
            return None

    # =========================================================================
    # SCOPE VALIDATION
    # =========================================================================

    def validate_scopes(self, scope_string: Optional[str]) -> Tuple[bool, List[str], Optional[str]]:
        """Validate and parse scope string."""
        if not scope_string:
            # Default to read scope
            return True, ["mcp:read"], None

        scopes = scope_string.split()
        invalid_scopes = [s for s in scopes if s not in VALID_SCOPES]

        if invalid_scopes:
            return False, [], f"Invalid scopes: {', '.join(invalid_scopes)}"

        return True, scopes, None

    # =========================================================================
    # AUTHORIZATION CODE
    # =========================================================================

    async def create_authorization_code(
        self,
        client_id: str,
        user_id: str,
        redirect_uri: str,
        code_challenge: str,
        code_challenge_method: str,
        scope: Optional[str] = None,
        resource: Optional[str] = None,
    ) -> str:
        """Create and store authorization code."""
        return await mcp_oauth_dao.create_authorization_code(
            client_id=client_id,
            user_id=user_id,
            redirect_uri=redirect_uri,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
            scope=scope,
            resource=resource,
            expires_in_seconds=AUTHORIZATION_CODE_EXPIRES_SECONDS,
        )

    # =========================================================================
    # TOKEN EXCHANGE
    # =========================================================================

    async def exchange_code_for_tokens(
        self,
        code: str,
        client_id: str,
        redirect_uri: str,
        code_verifier: str,
    ) -> Dict[str, Any]:
        """
        Exchange authorization code for access and refresh tokens.

        Validates PKCE, marks code as used, and issues tokens.
        """
        # Get authorization code
        auth_code = await mcp_oauth_dao.get_authorization_code(code)
        if not auth_code:
            raise ValidationException("Invalid or expired authorization code")

        # Validate client_id matches
        if auth_code["client_id"] != client_id:
            raise ValidationException("Client ID mismatch")

        # Validate redirect_uri matches
        if auth_code["redirect_uri"] != redirect_uri:
            raise ValidationException("Redirect URI mismatch")

        # Validate PKCE
        if not self.validate_pkce(
            code_verifier,
            auth_code["code_challenge"],
            auth_code["code_challenge_method"],
        ):
            raise ValidationException("PKCE validation failed")

        # Mark code as used (single-use enforcement)
        marked = await mcp_oauth_dao.mark_code_used(code)
        if not marked:
            raise ValidationException("Authorization code already used")

        # Issue tokens
        return await self._issue_tokens(
            client_id=client_id,
            user_id=auth_code["user_id"],
            scope=auth_code["scope"],
            resource=auth_code["resource"],
        )

    async def refresh_access_token(
        self,
        refresh_token: str,
        client_id: str,
    ) -> Dict[str, Any]:
        """
        Refresh access token using refresh token.

        Implements token rotation with grace period. Lookup and rotation run
        in a single transaction with row locking so concurrent refreshes can't
        race each other into evicting a still-valid token from the grace slot.

        Returns same format as exchange_code_for_tokens.
        """
        now = datetime.now(timezone.utc)
        access_token_expires = now + timedelta(hours=ACCESS_TOKEN_EXPIRES_HOURS)
        refresh_token_expires = now + timedelta(days=REFRESH_TOKEN_EXPIRES_DAYS)

        new_jti = secrets.token_urlsafe(32)
        new_refresh_token = secrets.token_urlsafe(32)

        token_record = await mcp_oauth_dao.lookup_and_rotate_refresh_token(
            refresh_token=refresh_token,
            new_access_token_jti=new_jti,
            new_refresh_token=new_refresh_token,
            new_access_token_expires_at=access_token_expires,
            new_refresh_token_expires_at=refresh_token_expires,
            grace_period_seconds=REFRESH_TOKEN_GRACE_PERIOD_SECONDS,
            expected_client_id=client_id,
        )

        if not token_record:
            # Diagnostic logging — distinguishes the failure modes (no row,
            # client mismatch, revoked, expired) without exposing the token.
            # WARNING so it's queryable separately from successful refreshes.
            diagnosis = await mcp_oauth_dao.diagnose_refresh_token(refresh_token)
            app_logger.warning(
                f"OAuth refresh rejected: client_id={client_id} "
                f"user_id={diagnosis.get('user_id')} "
                f"reason={diagnosis['reason']} matched={diagnosis['matched']} "
                f"row_client_id={diagnosis.get('client_id')}"
            )
            raise ValidationException("Invalid or expired refresh token")

        # Build the new access token JWT now that we know the rotation succeeded
        access_token = self._create_access_token_jwt(
            user_id=token_record["user_id"],
            client_id=client_id,
            scope=token_record["scope"],
            resource=token_record["resource"],
            jti=new_jti,
            expires_at=access_token_expires,
        )

        app_logger.info(
            f"Refreshed OAuth token for user {token_record['user_id']}, "
            f"client {client_id}"
        )

        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": int(ACCESS_TOKEN_EXPIRES_HOURS * 3600),
            "refresh_token": new_refresh_token,
            "scope": token_record["scope"],
        }

    async def _issue_tokens(
        self,
        client_id: str,
        user_id: str,
        scope: Optional[str],
        resource: Optional[str],
    ) -> Dict[str, Any]:
        """Issue new access and refresh tokens."""
        # Revoke any existing tokens for this user+client before issuing new ones
        await mcp_oauth_dao.revoke_tokens_for_client(user_id, client_id)

        now = datetime.now(timezone.utc)
        access_token_expires = now + timedelta(hours=ACCESS_TOKEN_EXPIRES_HOURS)
        refresh_token_expires = now + timedelta(days=REFRESH_TOKEN_EXPIRES_DAYS)

        jti = secrets.token_urlsafe(32)
        refresh_token = secrets.token_urlsafe(32)

        # Create access token JWT
        access_token = self._create_access_token_jwt(
            user_id=user_id,
            client_id=client_id,
            scope=scope,
            resource=resource,
            jti=jti,
            expires_at=access_token_expires,
        )

        # Store token record for revocation tracking
        await mcp_oauth_dao.create_token(
            client_id=client_id,
            user_id=user_id,
            access_token_jti=jti,
            refresh_token=refresh_token,
            scope=scope,
            resource=resource,
            access_token_expires_at=access_token_expires,
            refresh_token_expires_at=refresh_token_expires,
        )

        app_logger.info(
            f"Issued OAuth tokens for user {user_id}, client {client_id}, "
            f"scope: {scope}"
        )

        return {
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": int(ACCESS_TOKEN_EXPIRES_HOURS * 3600),
            "refresh_token": refresh_token,
            "scope": scope or "",
        }

    def _get_api_base_url(self) -> str:
        """Get the main API base URL for JWT issuer claim."""
        if "BASE_URL" in os.environ:
            return os.environ["BASE_URL"]
        if "SERVER_PORT" in os.environ:
            return f"http://localhost:{os.environ['SERVER_PORT']}"
        return "http://localhost:8000"

    def _create_access_token_jwt(
        self,
        user_id: str,
        client_id: str,
        scope: Optional[str],
        resource: Optional[str],
        jti: str,
        expires_at: datetime,
    ) -> str:
        """Create JWT access token."""
        now = datetime.now(timezone.utc)

        payload = {
            "sub": user_id,
            "client_id": client_id,
            "scope": scope or "",
            "jti": jti,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "token_type": "mcp_oauth",  # Distinguish from session JWTs
            "iss": self._get_api_base_url(),
            "aud": "melting",
        }

        return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

    # =========================================================================
    # TOKEN VALIDATION
    # =========================================================================

    def validate_access_token(self, token: str) -> Dict[str, Any]:
        """
        Validate OAuth access token (JWT signature only).

        Does NOT check revocation - caller should check revocation cache
        for critical revocations.
        """
        try:
            payload = jwt.decode(
                token,
                get_jwt_secret(),
                algorithms=[JWT_ALGORITHM],
            )

            # Verify this is an MCP OAuth token
            if payload.get("token_type") != "mcp_oauth":
                raise ValidationException("Invalid token type")

            return payload

        except jwt.ExpiredSignatureError:
            raise ValidationException("Token expired")
        except jwt.InvalidTokenError as e:
            raise ValidationException(f"Invalid token: {e}")

    def is_token_revoked(self, jti: str) -> bool:
        """
        Check in-memory revocation cache.

        For performance, we only check the in-memory cache.
        Tokens not in cache are assumed not revoked.
        """
        self._cleanup_expired_revocations()
        return jti in self._revoked_jtis

    def add_to_revocation_cache(self, jti: str):
        """Add JTI to revocation cache (for critical revocations)."""
        self._revoked_jtis[jti] = time.time()
        self._cleanup_expired_revocations()

    def _cleanup_expired_revocations(self):
        """Remove expired entries from revocation cache."""
        cutoff = time.time() - (ACCESS_TOKEN_EXPIRES_HOURS * 3600)
        expired = [jti for jti, ts in self._revoked_jtis.items() if ts < cutoff]
        for jti in expired:
            del self._revoked_jtis[jti]

    # =========================================================================
    # CONSENT MANAGEMENT
    # =========================================================================

    async def check_existing_consent(
        self,
        user_id: str,
        client_id: str,
        scopes: List[str],
    ) -> bool:
        """Check if user has existing valid consent for client+scopes."""
        consent = await mcp_oauth_dao.get_consent(user_id, client_id, scopes)
        return consent is not None

    async def record_consent(
        self,
        user_id: str,
        client_id: str,
        scopes: List[str],
    ) -> Dict[str, Any]:
        """Record user consent for client+scopes."""
        return await mcp_oauth_dao.create_consent(user_id, client_id, scopes)

    async def get_user_consents(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all active consents for a user."""
        return await mcp_oauth_dao.get_user_consents(user_id)

    async def get_client(self, client_id: str) -> Optional[Dict[str, Any]]:
        """Get OAuth client by client_id."""
        return await mcp_oauth_dao.get_client(client_id)

    async def revoke_consent(self, user_id: str, client_id: str) -> bool:
        """
        Revoke consent and all tokens for a client.

        Also adds active token JTIs to revocation cache for immediate effect.
        """
        # Revoke tokens and get count
        revoked_count = await mcp_oauth_dao.revoke_tokens_for_client(user_id, client_id)

        # Revoke consent
        consent_revoked = await mcp_oauth_dao.revoke_consent(user_id, client_id)

        app_logger.info(
            f"Revoked consent for user {user_id}, client {client_id}. "
            f"Revoked {revoked_count} tokens."
        )

        return consent_revoked

    # =========================================================================
    # CLIENT REGISTRATION
    # =========================================================================

    async def register_client(
        self,
        client_name: str,
        redirect_uris: List[str],
        grant_types: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Register a new OAuth client (Dynamic Client Registration)."""
        # Validate redirect_uris
        for uri in redirect_uris:
            parsed = urlparse(uri)
            if not parsed.scheme or not parsed.netloc:
                raise ValidationException(f"Invalid redirect_uri: {uri}")

            # Require HTTPS except for localhost
            is_localhost = parsed.netloc.startswith("localhost") or parsed.netloc.startswith("127.0.0.1")
            if parsed.scheme != "https" and not is_localhost:
                raise ValidationException(f"redirect_uri must use HTTPS: {uri}")

        # Validate grant_types
        if grant_types is None:
            grant_types = ["authorization_code", "refresh_token"]

        if "authorization_code" not in grant_types:
            raise ValidationException("grant_types must include authorization_code")

        # Return existing client if one with the same name was already registered
        existing = await mcp_oauth_dao.get_dynamic_client_by_name(client_name)
        if existing:
            app_logger.info(
                f"Returning existing OAuth client: {existing['client_id']} ({client_name})"
            )

            return {
                "client_id": existing["client_id"],
                "client_name": existing["client_name"],
                "redirect_uris": existing["redirect_uris"],
                "grant_types": existing["grant_types"],
                "token_endpoint_auth_method": "none",
                "client_id_issued_at": int(existing["created_at"].timestamp()),
            }

        # Generate client_id for new client
        client_id = f"mcp_cid_{secrets.token_hex(12)}"

        client = await mcp_oauth_dao.create_client(
            client_id=client_id,
            client_name=client_name,
            redirect_uris=redirect_uris,
            grant_types=grant_types,
        )

        app_logger.info(f"Registered new OAuth client: {client_id} ({client_name})")

        return {
            "client_id": client_id,
            "client_name": client_name,
            "redirect_uris": redirect_uris,
            "grant_types": grant_types,
            "token_endpoint_auth_method": "none",
            "client_id_issued_at": int(client["created_at"].timestamp()),
        }

    # =========================================================================
    # TOKEN REVOCATION
    # =========================================================================

    async def revoke_token(
        self,
        token: str,
        token_type_hint: Optional[str] = None,
    ) -> bool:
        """
        Revoke a token (RFC 7009).

        Handles both access tokens (by JTI) and refresh tokens.
        Uses token_type_hint to determine which type to try.
        """
        if token_type_hint == "access_token":  # noqa: S105
            return await self._revoke_access_token(token)

        if token_type_hint == "refresh_token":  # noqa: S105
            return await self._revoke_refresh_token(token)

        # No hint provided - determine token type by format
        # JWTs have 3 base64 segments separated by dots
        if self._looks_like_jwt(token):
            return await self._revoke_access_token(token)
        else:
            return await self._revoke_refresh_token(token)

    def _looks_like_jwt(self, token: str) -> bool:
        """Check if token appears to be a JWT (3 dot-separated base64 segments)."""
        parts = token.split(".")
        return len(parts) == 3

    async def _revoke_access_token(self, token: str) -> bool:
        """Revoke an access token by decoding and extracting JTI."""
        payload = self.validate_access_token(token)
        jti = payload["jti"]
        revoked = await mcp_oauth_dao.revoke_token_by_jti(jti)
        if revoked:
            self.add_to_revocation_cache(jti)
        return True  # Per RFC 7009, always return success

    async def _revoke_refresh_token(self, token: str) -> bool:
        """Revoke a refresh token."""
        token_record = await mcp_oauth_dao.get_token_by_refresh_hash(token)
        if token_record:
            # Add access token JTI to revocation cache
            self.add_to_revocation_cache(token_record["access_token_jti"])
            await mcp_oauth_dao.revoke_token(token_record["id"])
        # Per RFC 7009, return success even if token not found
        return True


mcp_oauth_manager = McpOAuthManager()
