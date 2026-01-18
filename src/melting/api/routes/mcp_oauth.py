"""
MCP OAuth 2.1 Routes

Provides OAuth 2.1 authentication endpoints for MCP server:
- Well-known metadata endpoints (RFC 8414, RFC 9728)
- Authorization endpoint with PKCE
- Token endpoint (exchange + refresh)
- Dynamic client registration (RFC 7591)
- Token revocation (RFC 7009)
"""

import os
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlencode

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel

from melting.api.response_handler import handle_exceptions
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.core.exceptions import ValidationException
from melting.core.mcp_oauth_manager import mcp_oauth_manager

# Two routers: one for /.well-known, one for /api/mcp
well_known_router = APIRouter()
oauth_router = APIRouter()


def _get_base_url() -> str:
    """Get the base URL for the API. Required in production."""
    base_url = os.environ.get("BASE_URL")
    if base_url:
        return base_url

    # Dev-only fallback
    if os.environ.get("ENVIRONMENT") in ("production", "prod"):
        raise ValidationException("BASE_URL environment variable is required in production")

    return "http://localhost:8000"


def _get_frontend_url() -> str:
    """Get the frontend URL for redirects. In prod, same as BASE_URL."""
    # Check for explicit frontend URL (useful if frontend is on different domain)
    frontend_url = os.environ.get("FRONTEND_URL")
    if frontend_url:
        return frontend_url

    # In production, frontend is served from same origin
    if os.environ.get("ENVIRONMENT") in ("production", "prod"):
        return _get_base_url()

    # Dev: frontend runs on port 5174
    return "http://localhost:5174"


# =============================================================================
# WELL-KNOWN METADATA ENDPOINTS
# =============================================================================


@well_known_router.get("/oauth-authorization-server")
async def oauth_authorization_server_metadata() -> JSONResponse:
    """
    OAuth 2.0 Authorization Server Metadata (RFC 8414).

    Returns metadata about the OAuth authorization server endpoints.
    """
    base_url = _get_base_url()

    metadata = {
        "issuer": base_url,
        "authorization_endpoint": f"{base_url}/api/mcp/authorize",
        "token_endpoint": f"{base_url}/api/mcp/token",
        "registration_endpoint": f"{base_url}/api/mcp/register",
        "revocation_endpoint": f"{base_url}/api/mcp/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "scopes_supported": ["mcp:read", "mcp:write"],
    }

    return JSONResponse(
        content=metadata,
        headers={
            "Content-Type": "application/json",
            "Cache-Control": "max-age=3600",
        },
    )


@well_known_router.get("/oauth-protected-resource")
async def oauth_protected_resource_metadata() -> JSONResponse:
    """
    OAuth 2.0 Protected Resource Metadata (RFC 9728).

    Returns metadata about the MCP server as a protected resource.
    """
    base_url = _get_base_url()

    metadata = {
        "resource": f"{base_url}/mcp",
        "authorization_servers": [base_url],
        "scopes_supported": ["mcp:read", "mcp:write"],
    }

    return JSONResponse(
        content=metadata,
        headers={
            "Content-Type": "application/json",
            "Cache-Control": "max-age=3600",
        },
    )


# =============================================================================
# REQUEST/RESPONSE MODELS
# =============================================================================


class TokenRequest(BaseModel):
    """Token endpoint request."""

    grant_type: str
    code: Optional[str] = None
    redirect_uri: Optional[str] = None
    client_id: str
    code_verifier: Optional[str] = None
    refresh_token: Optional[str] = None


class TokenResponse(BaseModel):
    """Token endpoint response."""

    access_token: str
    token_type: str = "Bearer"  # noqa: S105
    expires_in: int
    refresh_token: Optional[str] = None
    scope: Optional[str] = None


class ClientRegistrationRequest(BaseModel):
    """Dynamic client registration request (RFC 7591)."""

    model_config = {"extra": "ignore"}  # Allow extra fields from clients

    client_name: str
    redirect_uris: List[str]
    grant_types: Optional[List[str]] = None
    token_endpoint_auth_method: Optional[str] = "none"  # noqa: S105
    # Optional RFC 7591 fields that clients may send
    scope: Optional[str] = None
    software_id: Optional[str] = None
    software_version: Optional[str] = None


class ClientRegistrationResponse(BaseModel):
    """Dynamic client registration response."""

    client_id: str
    client_name: str
    redirect_uris: List[str]
    grant_types: List[str]
    token_endpoint_auth_method: str
    client_id_issued_at: int


class RevokeRequest(BaseModel):
    """Token revocation request (RFC 7009)."""

    token: str
    token_type_hint: Optional[str] = None


class ConsentApprovalRequest(BaseModel):
    """Consent approval from frontend."""

    consent_request_id: str
    approved: bool


class OAuthErrorResponse(BaseModel):
    """OAuth error response format (RFC 6749 §5.2)."""

    error: str
    error_description: Optional[str] = None


# =============================================================================
# AUTHORIZATION ENDPOINT
# =============================================================================


@oauth_router.get("/authorize")
@handle_exceptions
async def authorize_get(
    request: Request,
    client_id: str = Query(...),
    redirect_uri: str = Query(...),
    response_type: str = Query(...),
    code_challenge: str = Query(...),
    code_challenge_method: str = Query(default="S256"),
    scope: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    resource: Optional[str] = Query(default=None),
    current_user: Optional[RequestContext] = Depends(get_current_user),
) -> RedirectResponse:
    """
    OAuth 2.0 Authorization Endpoint (GET).

    Validates request, checks consent, and either:
    - Redirects to login if not authenticated
    - Redirects to consent page if no prior consent
    - Issues authorization code if consent exists
    """
    # Validate response_type
    if response_type != "code":
        return _redirect_error(redirect_uri, "unsupported_response_type", state)

    # Validate code_challenge_method
    if code_challenge_method != "S256":
        return _redirect_error(redirect_uri, "invalid_request", state, "Only S256 is supported")

    # Validate client and redirect_uri
    is_valid, client_data, error = await mcp_oauth_manager.validate_client(client_id, redirect_uri)
    if not is_valid:
        # Can't redirect if redirect_uri is invalid
        if error == "invalid_redirect_uri":
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_request", "error_description": "Invalid redirect_uri"},
            )
        return _redirect_error(redirect_uri, error, state)

    # Validate scopes
    is_valid_scope, parsed_scopes, scope_error = mcp_oauth_manager.validate_scopes(scope)
    if not is_valid_scope:
        return _redirect_error(redirect_uri, "invalid_scope", state, scope_error)

    # Check if user is logged in
    user_id = current_user.user_id if current_user else None
    if not user_id:
        # Build the full URL respecting X-Forwarded-Proto (for reverse proxies)
        forwarded_proto = request.headers.get("x-forwarded-proto", request.url.scheme)  # noqa: ignore principle linter - HTTP headers are optional
        full_url = str(request.url.replace(scheme=forwarded_proto))
        # URL-encode the next parameter to preserve query string params
        login_url = f"/login?next={quote(full_url, safe='')}"
        return RedirectResponse(url=login_url, status_code=302)

    # Check for existing consent
    has_consent = await mcp_oauth_manager.check_existing_consent(user_id, client_id, parsed_scopes)

    if has_consent:
        # Skip consent page, issue code directly
        code = await mcp_oauth_manager.create_authorization_code(
            client_id=client_id,
            user_id=user_id,
            redirect_uri=redirect_uri,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
            scope=scope,
            resource=resource,
        )

        params = {"code": code}
        if state:
            params["state"] = state

        return RedirectResponse(url=f"{redirect_uri}?{urlencode(params)}", status_code=302)

    # Create consent request and redirect to consent page
    consent_request_id = mcp_oauth_manager.create_consent_request(
        user_id=user_id,
        client_id=client_id,
        redirect_uri=redirect_uri,
        code_challenge=code_challenge,
        code_challenge_method=code_challenge_method,
        scope=scope or "mcp:read",
        state=state,
        resource=resource,
    )

    frontend_url = _get_frontend_url()
    consent_url = f"{frontend_url}/oauth/consent?consent_request_id={consent_request_id}"
    return RedirectResponse(url=consent_url, status_code=302)


@oauth_router.post("/authorize")
@handle_exceptions
async def authorize_post(
    request: ConsentApprovalRequest,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Handle consent approval/denial from frontend.

    Returns JSON with redirect_uri for frontend to handle.
    """
    user_id = current_user.user_id
    # Get and consume consent request (single use)
    consent_data = mcp_oauth_manager.consume_consent_request(request.consent_request_id, user_id)
    if not consent_data:
        raise ValidationException("Invalid or expired consent request")

    redirect_uri = consent_data["redirect_uri"]
    state = consent_data["state"]

    if not request.approved:
        # Build error redirect URL
        params = {"error": "access_denied", "error_description": "User denied the request"}
        if state:
            params["state"] = state
        return {"redirect_uri": f"{redirect_uri}?{urlencode(params)}"}

    # Parse scopes
    scope_string = consent_data["scope"]
    _, parsed_scopes, _ = mcp_oauth_manager.validate_scopes(scope_string)

    # Record consent
    await mcp_oauth_manager.record_consent(user_id, consent_data["client_id"], parsed_scopes)

    # Issue authorization code
    code = await mcp_oauth_manager.create_authorization_code(
        client_id=consent_data["client_id"],
        user_id=user_id,
        redirect_uri=redirect_uri,
        code_challenge=consent_data["code_challenge"],
        code_challenge_method=consent_data["code_challenge_method"],
        scope=scope_string,
        resource=consent_data["resource"],
    )

    params = {"code": code}
    if state:
        params["state"] = state

    return {"redirect_uri": f"{redirect_uri}?{urlencode(params)}"}


@oauth_router.get("/consent-request/{consent_request_id}")
@handle_exceptions
async def get_consent_request(
    consent_request_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Get consent request details for frontend display.

    Returns client info and requested scopes.
    """
    consent_data = mcp_oauth_manager.get_consent_request(consent_request_id, current_user.user_id)
    if not consent_data:
        raise ValidationException("Invalid or expired consent request")

    # Get client info via manager
    client = await mcp_oauth_manager.get_client(consent_data["client_id"])
    client_name = client["client_name"] if client else "Unknown Client"

    # Parse scopes for display
    scope_string = consent_data["scope"]
    _, parsed_scopes, _ = mcp_oauth_manager.validate_scopes(scope_string)

    scope_descriptions = {
        "mcp:read": "Read-only access to your data (search, view)",
        "mcp:write": "Full access to your data (create, update, delete)",
    }

    return {
        "client_id": consent_data["client_id"],
        "client_name": client_name,
        "scopes": parsed_scopes,
        "scope_descriptions": [scope_descriptions[s] for s in parsed_scopes if s in scope_descriptions],
    }


# =============================================================================
# TOKEN ENDPOINT
# =============================================================================


@oauth_router.post("/token")
@handle_exceptions
async def token_endpoint(
    grant_type: str = Form(...),
    client_id: str = Form(...),
    code: Optional[str] = Form(None),
    redirect_uri: Optional[str] = Form(None),
    code_verifier: Optional[str] = Form(None),
    refresh_token: Optional[str] = Form(None),
) -> TokenResponse:
    """
    OAuth 2.0 Token Endpoint.

    Accepts form-encoded data (application/x-www-form-urlencoded) per OAuth spec.

    Supports:
    - authorization_code grant (with PKCE)
    - refresh_token grant
    """
    if grant_type == "authorization_code":
        if not code:
            raise ValidationException("code is required for authorization_code grant")
        if not redirect_uri:
            raise ValidationException("redirect_uri is required for authorization_code grant")
        if not code_verifier:
            raise ValidationException("code_verifier is required (PKCE)")

        tokens = await mcp_oauth_manager.exchange_code_for_tokens(
            code=code,
            client_id=client_id,
            redirect_uri=redirect_uri,
            code_verifier=code_verifier,
        )

        return TokenResponse(**tokens)

    elif grant_type == "refresh_token":
        if not refresh_token:
            raise ValidationException("refresh_token is required for refresh_token grant")

        tokens = await mcp_oauth_manager.refresh_access_token(
            refresh_token=refresh_token,
            client_id=client_id,
        )

        return TokenResponse(**tokens)

    else:
        raise ValidationException(f"Unsupported grant_type: {grant_type}")


# =============================================================================
# CLIENT REGISTRATION ENDPOINT
# =============================================================================


@oauth_router.post("/register", status_code=201)
@handle_exceptions
async def register_client(
    request: Request,
) -> ClientRegistrationResponse:
    """
    Dynamic Client Registration (RFC 7591).

    Registers a new OAuth client. Public endpoint (no auth required)
    per RFC 7591 - clients need to register before they can authenticate.
    """
    from melting.infra.logging import app_logger

    # Log raw request body for debugging
    body = await request.json()
    app_logger.info(f"OAuth client registration request: {body}")

    # Parse into model (allows extra fields via model_config)
    reg_request = ClientRegistrationRequest(**body)

    # Note: We treat all clients as public clients (no client authentication)
    # Accept any token_endpoint_auth_method but ignore it - MCP uses public clients

    result = await mcp_oauth_manager.register_client(
        client_name=reg_request.client_name,
        redirect_uris=reg_request.redirect_uris,
        grant_types=reg_request.grant_types,
    )

    return ClientRegistrationResponse(**result)


# =============================================================================
# TOKEN REVOCATION ENDPOINT
# =============================================================================


@oauth_router.post("/revoke")
@handle_exceptions
async def revoke_token(request: RevokeRequest) -> JSONResponse:
    """
    Token Revocation (RFC 7009).

    Revokes an access or refresh token.
    """
    await mcp_oauth_manager.revoke_token(
        token=request.token,
        token_type_hint=request.token_type_hint,
    )

    # Per RFC 7009, always return 200 OK (even if token not found)
    return JSONResponse(content={}, status_code=200)


# =============================================================================
# CONSENT MANAGEMENT (for Settings page)
# =============================================================================


@oauth_router.get("/consents")
@handle_exceptions
async def list_consents(
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """List all active OAuth consents for the current user."""
    consents = await mcp_oauth_manager.get_user_consents(current_user.user_id)
    return {"consents": consents}


@oauth_router.delete("/consents/{client_id}")
@handle_exceptions
async def revoke_consent(
    client_id: str,
    current_user: RequestContext = Depends(get_current_user),
) -> Dict[str, Any]:
    """Revoke consent for a specific client (also revokes all tokens)."""
    revoked = await mcp_oauth_manager.revoke_consent(current_user.user_id, client_id)
    return {"revoked": revoked}


# =============================================================================
# HELPERS
# =============================================================================


def _redirect_error(
    redirect_uri: str,
    error: str,
    state: Optional[str] = None,
    error_description: Optional[str] = None,
) -> RedirectResponse:
    """Build OAuth error redirect."""
    params = {"error": error}
    if error_description:
        params["error_description"] = error_description
    if state:
        params["state"] = state

    return RedirectResponse(url=f"{redirect_uri}?{urlencode(params)}", status_code=302)
