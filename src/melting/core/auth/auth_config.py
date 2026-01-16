"""
Authentication configuration and security settings
"""

import os

from melting.core.exceptions import SystemOperationException, ValidationException

AUTH_MODE = os.environ.get("AUTH_MODE", "password")  # Options: password, sso, ldap

# Password authentication settings
PASSWORD_AUTH_ENABLED = AUTH_MODE in ["password", "hybrid"]
ALLOW_USER_REGISTRATION = (
    os.environ.get("ALLOW_USER_REGISTRATION", "false").lower() == "true"
)
REQUIRE_EMAIL_VERIFICATION = (
    os.environ.get("REQUIRE_EMAIL_VERIFICATION", "true").lower() == "true"
)

# SSO settings (future)
SSO_ENABLED = AUTH_MODE in ["sso", "hybrid"]
SSO_PROVIDER = os.environ.get("SSO_PROVIDER", "saml")  # Options: saml, oauth2, oidc
SSO_METADATA_URL = os.environ.get("SSO_METADATA_URL")

# Session settings
SESSION_TIMEOUT_MINUTES = int(
    os.environ.get("SESSION_TIMEOUT_MINUTES", "1440")
)  # 24 hours
SESSION_IDLE_TIMEOUT_MINUTES = int(
    os.environ.get("SESSION_IDLE_TIMEOUT_MINUTES", "60")
)  # 1 hour
REMEMBER_ME_DAYS = int(os.environ.get("REMEMBER_ME_DAYS", "30"))

# Security settings
IP_WHITELIST = (
    os.environ.get("IP_WHITELIST", "").split(",")
    if os.environ.get("IP_WHITELIST")
    else []
)
# CORS origins - no default wildcard for security
# Set explicitly via CORS_ORIGINS env var (comma-separated list)
_cors_origins_raw = os.environ.get("CORS_ORIGINS", "")
CORS_ORIGINS = [o.strip() for o in _cors_origins_raw.split(",") if o.strip()]

# Rate limiting
RATE_LIMIT_ENABLED = os.environ.get("RATE_LIMIT_ENABLED", "true").lower() == "true"
LOGIN_RATE_LIMIT = os.environ.get("LOGIN_RATE_LIMIT", "5/minute")
API_RATE_LIMIT = os.environ.get("API_RATE_LIMIT", "100/minute")
LLM_RATE_LIMIT = os.environ.get("LLM_RATE_LIMIT", "10/minute")


# Security headers
SECURITY_HEADERS = {
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline';",
}


def get_jwt_secret() -> str:
    """Get JWT secret key with validation"""
    secret = os.environ.get("JWT_SECRET_KEY")

    if not secret or secret == "your-secret-key-change-in-production":
        if os.environ.get("ENVIRONMENT") == "production":
            raise ValidationException(
                "JWT_SECRET_KEY must be set to a secure value in production. "
                "Generate with: openssl rand -base64 32"
            )
        else:
            # Use a development secret
            return "dev-secret-do-not-use-in-production"

    if len(secret) < 32:
        raise ValidationException("JWT_SECRET_KEY must be at least 32 characters long")

    return secret


def validate_auth_config():
    """Validate authentication configuration on startup"""
    errors = []

    # Check JWT secret
    try:
        get_jwt_secret()
    except ValueError as e:
        raise SystemOperationException(
            "Validate Auth Config failed: Invalid value",
            e
        )

    # Check SSO configuration if enabled
    if SSO_ENABLED and not SSO_METADATA_URL:
        errors.append("SSO_METADATA_URL must be set when SSO is enabled")

    # Validate rate limits
    for limit in [LOGIN_RATE_LIMIT, API_RATE_LIMIT, LLM_RATE_LIMIT]:
        if "/" not in limit:
            errors.append(f"Invalid rate limit format: {limit}. Use format: '5/minute'")

    if errors:
        raise ValidationException(
            "Authentication configuration errors: " + "; ".join(errors)
        )


# Validate on import
if os.environ.get("VALIDATE_CONFIG", "true").lower() == "true":
    validate_auth_config()
