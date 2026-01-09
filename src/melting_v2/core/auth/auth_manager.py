"""
JWT-based Authentication and Session Management

This module handles authentication including:
- User login with username and password
- JWT token generation and validation
- Session management
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from fastapi.security import HTTPBearer

from melting_v2.core.auth.auth_config import get_jwt_secret
from melting_v2.core.auth.request_context_cache import get_request_context_cache
from melting_v2.core.dao.models import User
from melting_v2.core.exceptions import (
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting_v2.core.infrastructure.logging import app_logger

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24


class AuthManager:
    """Manages JWT-based authentication and user sessions"""

    def __init__(self):
        self.security = HTTPBearer()

    async def register_user(
        self, username: str, email: str, password: str
    ):
        """
        Register new user

        Args:
            username: Username
            email: Email address
            password: User password

        Returns:
            User model (not dict) with UUID already converted to string
        """
        from melting_v2.core.auth.auth_utils import (
            generate_password_hash,
            validate_password_strength,
        )
        from melting_v2.core.dao import users_dao

        # Validate input
        if not username or not username.strip():
            raise ValidationException("Username is required")

        if not email or not email.strip():
            raise ValidationException("Email is required")

        if not password:
            raise ValidationException("Password is required")

        # Validate password strength
        is_valid, error_message = validate_password_strength(password)
        if not is_valid:
            raise ValidationException(error_message)



        # Check if username already exists
        existing_user = await users_dao.get_by_username(username.strip())
        if existing_user:
            raise ValidationException("Username already exists")

        # Check if email already exists
        existing_email = await users_dao.get_by_email(email.strip())
        if existing_email:
            raise ValidationException("Email already exists")

        # Hash password
        password_hash = generate_password_hash(password)

        # Create user (returns User model)
        user = await users_dao.create({
            "username": username.strip(),
            "email": email.strip(),
            "password_hash": password_hash,
        })

        app_logger.info(f"User registered: {username.strip()} (user_id: {user.id})")

        return user  # Returns User model

    async def login_user(
        self, username: str, password: str
    ) -> Optional[Dict[str, Any]]:
        """
        Log in a user with username/email and password

        Args:
            username: Username or email address
            password: User password

        Returns:
            Dict with JWT token and user info if successful, None if failed
        """
        try:
            from melting_v2.core.auth.auth_utils import (
                calculate_lockout_time,
                is_account_locked,
                verify_password,
            )

            # Get user with password info via DAO (returns User model)
            from melting_v2.core.dao import users_dao

            user = await users_dao.get_by_username(username)

            # If not found by username, try by email
            if not user:
                user = await users_dao.get_by_email(username.strip().lower())

            if not user:
                app_logger.warning(f"User '{username}' not found")
                return None

            # Check if account is active
            if not user.is_active:
                app_logger.warning(f"User '{username}' account is inactive")
                return None

            # Check if account is locked
            if is_account_locked(
                user.failed_login_attempts,
                user.locked_until,
            ):
                app_logger.warning(f"User '{username}' account is locked")
                return None

            # Check if user has a password hash
            if not user.password_hash:
                app_logger.warning(f"User '{username}' has no password set")
                return None

            # Verify password
            if not verify_password(password, user.password_hash):
                # Increment failed login attempts
                failed_attempts = user.failed_login_attempts + 1

                _ = """
                    UPDATE users
                    SET failed_login_attempts = $1,
                        locked_until = $2
                    WHERE id = $3
                """

                # Lock account after max attempts
                locked_until = None
                if failed_attempts >= 5:  # MAX_LOGIN_ATTEMPTS
                    locked_until = calculate_lockout_time()

                await users_dao.update_failed_login(
                    user.id, failed_attempts, locked_until
                )

                app_logger.warning(
                    f"Invalid password for user '{username}' (attempt {failed_attempts})"
                )
                return None

            # Reset failed login attempts on successful login
            if user.failed_login_attempts > 0:
                await users_dao.reset_failed_login(user.id)

            # Update last login
            await users_dao.update_last_login(user.id)

            # Create JWT token - user.id is already a string! ✅
            token = await self._create_jwt_token(user)

            app_logger.info(f"User '{username}' logged in (user_id: {user.id})")

            result = {
                "token": token,
                "user_id": user.id,
                "username": user.username,
                "email": user.email,
                "must_change_password": user.must_change_password,
            }

            if user.must_change_password:
                app_logger.info(
                    f"User '{username}' must change password on first login"
                )

            return result

        except Exception as e:
            raise SystemOperationException("Operation failed", e)

    def _create_jwt_token_from_dict(self, config: dict) -> str:
        """Create a JWT token from a dictionary (for dev auth bypass)"""
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=JWT_EXPIRATION_HOURS)

        payload = {
            "user_id": config["user_id"],
            "username": config.get("username"),
            "email": config.get("email"),
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
        }

        return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

    async def _create_jwt_token(self, user: User) -> str:
        """Create a JWT token for the user"""
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=JWT_EXPIRATION_HOURS)

        payload = {
            "user_id": user.id,
            "username": user.username,
            "email": user.email,
            "is_admin": user.is_admin,
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
        }

        return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)

    def logout_user(self, session_id: str) -> bool:
        """
        Logout a user by invalidating their session.

        Since we're using stateless JWT tokens, we clear the request context cache
        to ensure no workspace data leaks to the next user.

        Args:
            session_id: The JWT token (session_id)

        Returns:
            True if logout successful
        """
        # Clear the request context cache to prevent workspace data leakage
        # This is critical for security - ensures new users don't see old workspace data
        try:
            from melting_v2.core.auth.user_context import get_current_user

            # Get current user to clear their cache entry
            user = get_current_user()
            if user:
                cache = get_request_context_cache()
                cache.invalidate(user.user_id)
                app_logger.info(f"Cleared request context cache for user {user.username} on logout")
        # melting:allow-fallback - Logout must succeed even if cache clearing fails
        except Exception as e:
            # Log error but don't fail logout if cache clear fails
            app_logger.error(f"Failed to clear request context cache on logout: {e}")

        # With JWT tokens, logout is handled client-side by removing the token
        # We could implement a token blacklist here if needed in the future
        app_logger.info("User logged out successfully")
        return True

    def invalidate_user_cache(self, user_id: str) -> None:
        """
        Invalidate cached data for a user

        This should be called whenever user data changes to ensure the
        next request gets fresh data from the database.

        Args:
            user_id: User identifier
        """
        cache = get_request_context_cache()
        if cache.invalidate(user_id):
            app_logger.info(f"Invalidated cache for user {user_id}")

    async def invalidate_current_user_cache(self) -> None:
        """
        Invalidate cache for the current authenticated user

        This is a convenience method that gets the current user context
        and invalidates their cache entry.
        """
        try:
            from melting_v2.core.auth.user_context import get_current_user

            user = get_current_user()
            if user:
                app_logger.info(
                    f"Invalidating cache for user {user.user_id}"
                )
                self.invalidate_user_cache(user.user_id)
            else:
                app_logger.warning(
                    "No current user found when trying to invalidate cache"
                )
        except Exception as e:
            raise SystemOperationException(
                "Invalidate Current User Cache failed",
                e
            )

    async def change_user_password(
        self,
        user_id: str,
        current_password: str,
        new_password: str
    ) -> Dict[str, Any]:
        """Change a user's password"""
        from melting_v2.core.auth.auth_utils import (
            generate_password_hash,
            validate_password_strength,
            verify_password,
        )
        from melting_v2.core.dao import users_dao

        # Get current user (returns User model)

        user = await users_dao.get_by_id(user_id)

        if not user:
            raise ResourceNotFoundException("User not found")

        # Verify current password
        if not verify_password(current_password, user.password_hash):
            raise ValidationException("Current password is incorrect")

        # Validate new password strength
        is_valid, error_message = validate_password_strength(new_password)
        if not is_valid:
            raise ValidationException(error_message)

        # Generate new password hash
        new_password_hash = generate_password_hash(new_password)

        # Update password and clear must_change_password flag
        await users_dao.update_password(user_id, new_password_hash)

        return {"status": "success", "message": "Password changed successfully"}

    # Session Data Management (ephemeral request context cache)
    def set_session_data(self, key: str, value: Any) -> None:
        """Set ephemeral session data in request context cache.

        Args:
            key: Session data key
            value: Session data value
        """
        from melting_v2.core.auth.user_context import get_current_user

        user = get_current_user()
        if not user:
            raise ValidationException("No user context found")

        cache = get_request_context_cache()
        context_data = cache.get(user.user_id)

        if not context_data:
            raise ValidationException("No session context found")

        if "session_data" not in context_data:
            context_data["session_data"] = {}

        context_data["session_data"][key] = value
        cache.set(user.user_id, context_data)

    def get_session_data(self, key: str) -> Optional[Any]:
        """Get ephemeral session data from request context cache.

        Args:
            key: Session data key

        Returns:
            Session data value or None if not found
        """
        from melting_v2.core.auth.user_context import get_current_user

        user = get_current_user()
        if not user:
            return None

        cache = get_request_context_cache()
        context_data = cache.get(user.user_id)

        if not context_data:
            return None

        session_data = context_data.get("session_data", {})  # noqa: ignore principle linter  # session cache
        return session_data.get(key)

    def delete_session_data(self, key: str) -> bool:
        """Delete session data from request context cache.

        Args:
            key: Session data key

        Returns:
            True if deleted, False if key not found
        """
        from melting_v2.core.auth.user_context import get_current_user

        user = get_current_user()
        if not user:
            return False

        cache = get_request_context_cache()
        context_data = cache.get(user.user_id)

        if not context_data:
            return False

        session_data = context_data.get("session_data", {})  # noqa: ignore principle linter  # session cache
        if key in session_data:
            del session_data[key]
            cache.set(user.user_id, context_data)
            return True

        return False

    def clear_session_data(self) -> int:
        """Clear all session data from request context cache.

        Returns:
            Number of keys cleared
        """
        from melting_v2.core.auth.user_context import get_current_user

        user = get_current_user()
        if not user:
            return 0

        cache = get_request_context_cache()
        context_data = cache.get(user.user_id)

        if not context_data:
            return 0

        if "session_data" in context_data:
            keys_count = len(context_data["session_data"])
            context_data["session_data"] = {}
            cache.set(user.user_id, context_data)
            return keys_count

        return 0

    def get_all_session_data(self) -> Dict[str, Any]:
        """Get all session data from request context cache.

        Returns:
            Dictionary of all session data
        """
        from melting_v2.core.auth.user_context import get_current_user

        user = get_current_user()
        if not user:
            return {}

        cache = get_request_context_cache()
        context_data = cache.get(user.user_id)

        if not context_data:
            return {}

        return context_data.get("session_data", {})  # noqa: ignore principle linter  # session cache

    # Password Reset Methods
    async def _send_password_reset_email(
        self,
        to_email: str,
        to_name: str,
        reset_link: str
    ) -> None:
        """
        Send a password reset email using the system Gmail account.

        Args:
            to_email: Recipient email address
            to_name: Recipient name (or email if name unknown)
            reset_link: Full URL for the password reset page with token

        Raises:
            SystemOperationException: If system email is not configured or sending fails
        """
        from melting_v2.connectors.gmail_client import gmail_client
        from melting_v2.core.config import Config
        from melting_v2.core.utils.encryption import decrypt_token

        # Get system email credentials
        system_email = Config.get_system_gmail_email()
        encrypted_refresh_token = Config.get_system_gmail_refresh_token()

        if not system_email or not encrypted_refresh_token:
            raise SystemOperationException(
                "Password reset email cannot be sent: system email not configured"
            )

        # Decrypt the refresh token and get access token
        # Convert string from env to bytes for decryption
        encrypted_bytes = encrypted_refresh_token.encode('utf-8')
        refresh_token = decrypt_token(encrypted_bytes)
        token_response = await gmail_client.refresh_access_token(refresh_token)
        access_token = token_response["access_token"]

        # Compose the email
        subject = "Reset your Melting password"
        body = f"""Hi {to_name},

We received a request to reset your password for your Melting account.

Click the link below to reset your password:
{reset_link}

This link will expire in 1 hour.

If you didn't request this password reset, you can safely ignore this email. Your password will remain unchanged.

Best regards,
The Melting Team
"""

        # Send the email
        await gmail_client.send_email(
            access_token=access_token,
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=system_email
        )

        app_logger.info(f"Password reset email sent to {to_email}")

    async def request_password_reset(self, email: str) -> Dict[str, Any]:
        """
        Request a password reset for an email address.

        This method always returns success to prevent email enumeration attacks.

        Args:
            email: Email address to send reset link to

        Returns:
            {"status": "success", "message": "If an account exists..."}
        """
        import os

        from melting_v2.core.auth.auth_utils import generate_reset_token, hash_reset_token
        from melting_v2.core.dao import users_dao

        app_logger.info(f"Password reset requested for email: {email}")

        # Always return success message (don't reveal if email exists)
        success_response = {
            "status": "success",
            "message": "If an account exists with this email, you will receive a password reset link shortly."
        }

        # Look up user by email
        user = await users_dao.get_by_email(email.strip().lower())

        if not user:
            # User doesn't exist, but don't reveal this
            app_logger.info(f"Password reset requested for non-existent email: {email}")
            return success_response

        if not user.is_active:
            # User is inactive, don't allow reset
            app_logger.info(f"Password reset requested for inactive user: {email}")
            return success_response

        # Generate token and expiry
        token, expires_at = generate_reset_token()
        token_hash = hash_reset_token(token)

        # Store hashed token in database
        await users_dao.store_password_reset_token(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at
        )

        # Build reset link
        frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173")
        reset_link = f"{frontend_url}/reset-password?token={token}"

        # Send email (don't fail the request if email fails)
        try:
            user_name = user.username.split("@")[0] if "@" in user.username else user.username
            await self._send_password_reset_email(
                to_email=user.email,
                to_name=user_name,
                reset_link=reset_link
            )
        except Exception as e:
            # Log the error but still return success to prevent enumeration
            app_logger.error(f"Failed to send password reset email to {email}: {e}")

        return success_response

    async def reset_password(self, token: str, new_password: str) -> Dict[str, Any]:
        """
        Reset a user's password using a valid reset token.

        Args:
            token: The password reset token from the email link
            new_password: The new password to set

        Returns:
            {"status": "success", "message": "Password reset successfully"}

        Raises:
            ValidationException: If token is invalid/expired or password doesn't meet requirements
        """
        from datetime import datetime, timezone

        from melting_v2.core.auth.auth_utils import (
            generate_password_hash,
            hash_reset_token,
            validate_password_strength,
        )
        from melting_v2.core.dao import users_dao

        # Validate password strength first
        is_valid, error_message = validate_password_strength(new_password)
        if not is_valid:
            raise ValidationException(error_message)

        # Hash the provided token and look up user
        token_hash = hash_reset_token(token)
        user = await users_dao.get_by_reset_token_hash(token_hash)

        if not user:
            raise ValidationException("Invalid or expired password reset link")

        # Check if token has expired
        if user.password_reset_token_expires_at:
            # Handle both timezone-aware and naive datetimes
            expires_at = user.password_reset_token_expires_at
            now = datetime.now(timezone.utc)

            # If expires_at is naive, assume it's UTC
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)

            if now > expires_at:
                # Clear the expired token
                await users_dao.clear_password_reset_token(user.id)
                raise ValidationException("Password reset link has expired")

        # Update the password
        new_password_hash = generate_password_hash(new_password)
        await users_dao.update_password(user.id, new_password_hash)

        # Clear the reset token (single-use)
        await users_dao.clear_password_reset_token(user.id)

        app_logger.info(f"Password reset completed for user {user.id}")

        return {
            "status": "success",
            "message": "Password reset successfully. You can now log in with your new password."
        }


# Global auth manager instance
auth_manager = AuthManager()


def get_auth_manager() -> AuthManager:
    """Get the global auth manager"""
    return auth_manager

