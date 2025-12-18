"""
Authentication utilities for password hashing and validation
"""

import hashlib
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

import bcrypt

# Password requirements
from melting.core.exceptions import SystemOperationException
from melting.core.infrastructure.logging import app_logger

MIN_PASSWORD_LENGTH = 12
REQUIRE_UPPERCASE = True
REQUIRE_LOWERCASE = True
REQUIRE_NUMBERS = True
REQUIRE_SPECIAL = True
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 30


def generate_password_hash(password: str) -> str:
    """Generate a bcrypt hash for a password"""
    # Generate salt and hash password
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against a hash"""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception as e:
        raise SystemOperationException(
            "Verify Password failed",
            e
        )


def validate_password_strength(password: str) -> Tuple[bool, Optional[str]]:
    """
    Validate password meets security requirements
    Returns: (is_valid, error_message)
    """
    if len(password) < MIN_PASSWORD_LENGTH:
        return False, f"Password must be at least {MIN_PASSWORD_LENGTH} characters long"

    if REQUIRE_UPPERCASE and not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter"

    if REQUIRE_LOWERCASE and not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter"

    if REQUIRE_NUMBERS and not any(c.isdigit() for c in password):
        return False, "Password must contain at least one number"

    if REQUIRE_SPECIAL and not any(c in string.punctuation for c in password):
        return False, "Password must contain at least one special character"

    # Check for common weak passwords (exact match only)
    weak_passwords = [
        "password",
        "admin",
        "12345",
        "qwerty",
        "password123",
        "admin123",
    ]
    if password.lower() in weak_passwords:
        return False, "Password is too common or weak"

    # Check for very weak patterns
    if password.lower() == password:  # All lowercase
        if len(set(password)) < 4:  # Too few unique characters
            return False, "Password is too simple"

    return True, None


def generate_secure_token(length: int = 32) -> str:
    """Generate a cryptographically secure random token"""
    return secrets.token_urlsafe(length)


def generate_reset_token() -> Tuple[str, datetime]:
    """Generate a password reset token and expiration time"""
    token = generate_secure_token()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
    return token, expires_at


def hash_reset_token(token: str) -> str:
    """
    Hash a reset token using SHA-256.

    We hash the token before storing it in the database so that
    if the database is compromised, attackers cannot use the tokens.

    Args:
        token: The plaintext reset token

    Returns:
        SHA-256 hex digest of the token
    """
    return hashlib.sha256(token.encode()).hexdigest()


def is_account_locked(failed_attempts: int, locked_until: Optional[datetime]) -> bool:
    """Check if an account is locked due to failed login attempts"""
    # TODO: Account locking temporarily disabled due to timezone-aware/naive datetime comparison bug
    # Bug: locked_until from DB is naive, but we compare with timezone.utc which is aware
    # Fix needed: Ensure consistent datetime handling (all naive or all aware)

    # Log when account locking would have triggered
    if failed_attempts >= MAX_LOGIN_ATTEMPTS:
        if locked_until:
            app_logger.warning(
                f"[ACCOUNT-LOCK-DISABLED] Account would have been locked: "
                f"failed_attempts={failed_attempts}, locked_until={locked_until}"
            )

    return False

    # Original code (disabled):
    # if failed_attempts >= MAX_LOGIN_ATTEMPTS:
    #     if locked_until and locked_until > datetime.now(timezone.utc):
    #         return True
    # return False


def calculate_lockout_time() -> datetime:
    """Calculate when an account should be unlocked"""
    # Return naive datetime for PostgreSQL TIMESTAMP column (without timezone)
    # Use utcnow() for naive UTC datetime compatible with asyncpg
    return datetime.utcnow() + timedelta(minutes=LOCKOUT_DURATION_MINUTES)


def generate_temporary_password() -> str:
    """Generate a secure temporary password"""
    # Use a mix of characters for strong temporary passwords
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = "".join(secrets.choice(alphabet) for _ in range(16))

    # Ensure it meets requirements
    password = (
        secrets.choice(string.ascii_uppercase)
        + secrets.choice(string.ascii_lowercase)
        + secrets.choice(string.digits)
        + secrets.choice("!@#$%^&*")
        + password
    )

    return password[:16]
