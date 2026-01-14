"""Users Data Access Object"""

import json
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.dao.models import User
from melting.core.exceptions import ValidationException


class UsersDAO(BaseDAO):
    """Data access object for users table"""

    async def get_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID - returns User model with UUID auto-converted to string"""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch user")

    async def get_by_username(self, username: str) -> Optional[User]:
        """Get user by username - returns User model with UUID auto-converted to string"""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM users WHERE username = $1", username)
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch user by username")

    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email - returns User model with UUID auto-converted to string"""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM users WHERE email = $1", email)
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch user by email")

    async def get_all_users(self) -> List[User]:
        """Get all users - for admin user management"""
        async def query(conn):
            rows = await conn.fetch(
                """SELECT * FROM users ORDER BY created_at DESC"""
            )
            return [User(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch all users")

    async def delete(self, user_id: str) -> bool:
        """Delete user by ID - cascades to junction tables"""
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM users WHERE id = $1",
                user_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete user")

    async def create(self, data: Dict[str, Any]) -> User:
        """Create new user - returns User model with UUID auto-converted to string"""
        async def query(conn):
            row = await conn.fetchrow(
                """INSERT INTO users (username, email, password_hash)
                   VALUES ($1, $2, $3)
                   RETURNING *""",
                data["username"],
                data.get("email"),
                data["password_hash"]
            )
            return User(**dict(row))

        return await self._execute_query(query, "Failed to create user")

    async def update(self, user_id: str, data: Dict[str, Any]) -> Optional[User]:
        """Update user - returns User model with UUID auto-converted to string"""
        async def query(conn):
            # Build dynamic UPDATE query based on provided fields
            update_fields = []
            params = []
            param_count = 1

            allowed_fields = ["username", "email", "password_hash", "must_change_password", "is_active"]
            for field in allowed_fields:
                if field in data:
                    update_fields.append(f"{field} = ${param_count}")
                    params.append(data[field])
                    param_count += 1

            if not update_fields:
                # No fields to update, just return current user
                return await self.get_by_id(user_id)

            # Add updated_at timestamp
            update_fields.append("updated_at = NOW()")

            # Add user_id as final parameter
            params.append(user_id)

            query_str = f"""
                UPDATE users
                SET {', '.join(update_fields)}
                WHERE id = ${param_count}
                RETURNING *
            """

            row = await conn.fetchrow(query_str, *params)
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update user")


    async def set_admin_status(self, user_id: str, is_admin: bool) -> None:
        """
        Set user's admin status.

        This is a dedicated method for privilege changes to make them
        explicit and auditable. Should only be called by AdminManager.
        """
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET is_admin = $1, updated_at = NOW()
                   WHERE id = $2""",
                is_admin,
                user_id
            )

        await self._execute_query(query, "Failed to set admin status")

    async def reset_failed_login(self, user_id: str) -> None:
        """Reset failed login attempts"""
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET failed_login_attempts = 0,
                       locked_until = NULL
                   WHERE id = $1""",
                user_id
            )

        await self._execute_query(query, "Failed to reset failed login attempts")

    async def update_last_login(self, user_id: str) -> None:
        """Update last login timestamp"""
        async def query(conn):
            await conn.execute(
                "UPDATE users SET last_login = NOW() WHERE id = $1",
                user_id
            )

        await self._execute_query(query, "Failed to update last login timestamp")

    async def update_failed_login(self, user_id: str, failed_attempts: int, locked_until) -> None:
        """Update failed login attempts and lockout time"""
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET failed_login_attempts = $1,
                       locked_until = $2
                   WHERE id = $3""",
                failed_attempts,
                locked_until,
                user_id
            )

        await self._execute_query(query, "Failed to update failed login attempts")

    async def update_password(self, user_id: str, password_hash: str) -> None:
        """Update user password and clear must_change_password flag"""
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET password_hash = $1,
                       must_change_password = FALSE,
                       updated_at = NOW()
                   WHERE id = $2""",
                password_hash,
                user_id
            )

        await self._execute_query(query, "Failed to update user password")

    # ============================================
    # TEMP PASSWORD METHODS (Application/Invite Flow)
    # ============================================

    async def create_with_temp_password(
        self,
        username: str,
        email: str,
        password_hash: str,
        temp_password_expires_at
    ) -> User:
        """
        Create new user with temporary password (for invite flow).

        Args:
            username: Username (typically email)
            email: Email address
            password_hash: Hashed temporary password
            temp_password_expires_at: When temp password expires (7 days)

        Returns:
            User model
        """
        async def query(conn):
            row = await conn.fetchrow(
                """INSERT INTO users (username, email, password_hash, temp_password_expires_at)
                   VALUES ($1, $2, $3, $4)
                   RETURNING *""",
                username,
                email,
                password_hash,
                temp_password_expires_at
            )
            return User(**dict(row))

        return await self._execute_query(query, "Failed to create user with temp password")

    async def update_password_and_clear_temp(self, user_id: str, password_hash: str) -> None:
        """
        Update user password and clear temp_password_expires_at (profile completion).

        This is used when a user with a temp password sets their permanent password.
        """
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET password_hash = $1,
                       temp_password_expires_at = NULL,
                       updated_at = NOW()
                   WHERE id = $2""",
                password_hash,
                user_id
            )

        await self._execute_query(query, "Failed to update password")

    async def update_temp_password(
        self,
        user_id: str,
        password_hash: str,
        temp_password_expires_at
    ) -> None:
        """
        Update temp password (for resend invite flow).

        Args:
            user_id: User UUID
            password_hash: New hashed temporary password
            temp_password_expires_at: New expiration time (7 days from now)
        """
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET password_hash = $1,
                       temp_password_expires_at = $2,
                       updated_at = NOW()
                   WHERE id = $3""",
                password_hash,
                temp_password_expires_at,
                user_id
            )

        await self._execute_query(query, "Failed to update temp password")

    async def get_admin_users(self) -> List[User]:
        """Get all admin users (for sending notifications)"""
        async def query(conn):
            rows = await conn.fetch(
                """SELECT * FROM users WHERE is_admin = TRUE AND is_active = TRUE"""
            )
            return [User(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch admin users")

    # ============================================
    # PASSWORD RESET TOKEN METHODS
    # ============================================

    async def store_password_reset_token(
        self,
        user_id: str,
        token_hash: str,
        expires_at
    ) -> None:
        """
        Store a password reset token hash for a user.

        Args:
            user_id: User UUID
            token_hash: SHA-256 hash of the reset token
            expires_at: Token expiration timestamp
        """
        # Convert timezone-aware datetime to naive UTC for asyncpg compatibility
        expires_at_naive = expires_at.replace(tzinfo=None) if expires_at.tzinfo else expires_at

        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET password_reset_token_hash = $1,
                       password_reset_token_expires_at = $2,
                       updated_at = NOW()
                   WHERE id = $3""",
                token_hash,
                expires_at_naive,
                user_id
            )

        await self._execute_query(query, "Failed to store password reset token")

    async def get_by_reset_token_hash(self, token_hash: str) -> Optional[User]:
        """
        Look up a user by their password reset token hash.

        Args:
            token_hash: SHA-256 hash of the reset token

        Returns:
            User model if found, None otherwise
        """
        async def query(conn):
            row = await conn.fetchrow(
                """SELECT * FROM users
                   WHERE password_reset_token_hash = $1""",
                token_hash
            )
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch user by reset token")

    async def clear_password_reset_token(self, user_id: str) -> None:
        """
        Clear the password reset token after it has been used.

        Args:
            user_id: User UUID
        """
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET password_reset_token_hash = NULL,
                       password_reset_token_expires_at = NULL,
                       updated_at = NOW()
                   WHERE id = $1""",
                user_id
            )

        await self._execute_query(query, "Failed to clear password reset token")

    # ============================================
    # RESUME METHODS
    # ============================================

    async def update_resume(
        self,
        user_id: str,
        resume_gcs_key: str,
        resume_gcs_bucket: str,
        resume_filename: str,
        resume_size_bytes: int,
        resume_text: str,
    ) -> None:
        """
        Update user's resume information.

        Args:
            user_id: User UUID
            resume_gcs_key: GCS object name
            resume_gcs_bucket: GCS bucket name
            resume_filename: Original filename
            resume_size_bytes: File size in bytes
            resume_text: Extracted text content
        """

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET resume_gcs_key = $1,
                    resume_gcs_bucket = $2,
                    resume_file_name = $3,
                    resume_size_bytes = $4,
                    resume_text = $5,
                    resume_uploaded_at = NOW(),
                    updated_at = NOW()
                WHERE id = $6
                """,
                resume_gcs_key,
                resume_gcs_bucket,
                resume_filename,
                resume_size_bytes,
                resume_text,
                user_id,
            )

        await self._execute_query(query, "Failed to update resume")

    async def get_resume_metadata(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user's resume metadata.

        Returns:
            Dict with resume info or None if no resume
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT resume_gcs_key, resume_gcs_bucket, resume_file_name,
                       resume_size_bytes, resume_uploaded_at
                FROM users
                WHERE id = $1
                """,
                user_id,
            )
            if not row or not row["resume_gcs_key"]:
                return None
            return {
                "resume_gcs_key": row["resume_gcs_key"],
                "resume_gcs_bucket": row["resume_gcs_bucket"],
                "resume_filename": row["resume_file_name"],
                "resume_size_bytes": row["resume_size_bytes"],
                "resume_uploaded_at": row["resume_uploaded_at"],
            }

        return await self._execute_query(query, "Failed to get resume metadata")

    async def delete_resume(self, user_id: str) -> None:
        """Delete user's resume (set all resume columns to NULL)."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET resume_gcs_key = NULL,
                    resume_gcs_bucket = NULL,
                    resume_file_name = NULL,
                    resume_size_bytes = NULL,
                    resume_text = NULL,
                    resume_uploaded_at = NULL,
                    updated_at = NOW()
                WHERE id = $1
                """,
                user_id,
            )

        await self._execute_query(query, "Failed to delete resume")

    # ============================================
    # USER INFO METHODS (top-level columns)
    # ============================================

    async def update_user_info(
        self,
        user_id: str,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        github_username: Optional[str] = None,
        phone_number: Optional[str] = None,
    ) -> None:
        """
        Update user's basic info columns.

        Only updates non-None values.
        """
        async def query(conn):
            update_fields = []
            params = []
            param_count = 1

            if first_name is not None:
                update_fields.append(f"first_name = ${param_count}")
                params.append(first_name)
                param_count += 1

            if last_name is not None:
                update_fields.append(f"last_name = ${param_count}")
                params.append(last_name)
                param_count += 1

            if linkedin_url is not None:
                update_fields.append(f"linkedin_url = ${param_count}")
                params.append(linkedin_url)
                param_count += 1

            if github_username is not None:
                update_fields.append(f"github_username = ${param_count}")
                params.append(github_username)
                param_count += 1

            if phone_number is not None:
                update_fields.append(f"phone_number = ${param_count}")
                params.append(phone_number)
                param_count += 1

            if not update_fields:
                return

            update_fields.append("updated_at = NOW()")
            params.append(user_id)

            await conn.execute(
                f"""
                UPDATE users
                SET {', '.join(update_fields)}
                WHERE id = ${param_count}
                """,
                *params,
            )

        await self._execute_query(query, "Failed to update user info")

    # ============================================
    # PREFERENCES METHODS
    # ============================================

    async def update_preferences(
        self,
        user_id: str,
        preferences: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Update user preferences (deep merge with existing).

        Args:
            user_id: User UUID
            preferences: Preferences dict (will be merged)
                Structure: { "job": {...}, "email": {...} }

        Returns:
            Updated preferences dict
        """

        async def query(conn):
            current_json = await conn.fetchval(
                "SELECT preferences FROM users WHERE id = $1",
                user_id,
            )
            current = json.loads(current_json) if current_json else {}

            merged = self._deep_merge(current, preferences)

            await conn.execute(
                """
                UPDATE users
                SET preferences = $1, updated_at = NOW()
                WHERE id = $2
                """,
                json.dumps(merged),
                user_id,
            )

            return merged

        return await self._execute_query(query, "Failed to update preferences")

    async def get_user_context(self, user_id: str) -> Dict[str, Any]:
        """
        Get full user context for AI features.

        Returns dict with user info, preferences, ai_profile, and resume.
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT first_name, last_name, linkedin_url, github_username,
                       resume_text, preferences, ai_profile, gmail_email
                FROM users
                WHERE id = $1
                """,
                user_id,
            )
            if not row:
                raise ValidationException("User not found")

            preferences = json.loads(row["preferences"]) if row["preferences"] else {}
            ai_profile = json.loads(row["ai_profile"]) if row["ai_profile"] else None

            return {
                "first_name": row["first_name"],
                "last_name": row["last_name"],
                "linkedin_url": row["linkedin_url"],
                "github_username": row["github_username"],
                "gmail_email": row["gmail_email"],
                "resume_text": row["resume_text"],
                "preferences": preferences,
                "ai_profile": ai_profile,
            }

        return await self._execute_query(query, "Failed to get user context")

    def _deep_merge(
        self, base: Dict[str, Any], update: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Deep merge two dicts (update takes precedence)."""
        result = base.copy()
        for key, value in update.items():
            if (
                key in result
                and isinstance(result[key], dict)
                and isinstance(value, dict)
            ):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    # ============================================
    # GMAIL OAUTH METHODS
    # ============================================

    async def update_gmail_credentials(
        self,
        user_id: str,
        access_token_encrypted: bytes,
        refresh_token_encrypted: bytes,
        expires_at,
        gmail_email: str,
    ) -> None:
        """
        Store Gmail OAuth credentials after initial OAuth flow.

        Args:
            user_id: User UUID
            access_token_encrypted: Fernet-encrypted access token
            refresh_token_encrypted: Fernet-encrypted refresh token
            expires_at: Token expiration timestamp
            gmail_email: Gmail email address
        """

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET gmail_access_token_encrypted = $1,
                    gmail_refresh_token_encrypted = $2,
                    gmail_token_expires_at = $3,
                    gmail_email = $4,
                    gmail_connected_at = NOW(),
                    updated_at = NOW()
                WHERE id = $5
                """,
                access_token_encrypted,
                refresh_token_encrypted,
                expires_at,
                gmail_email,
                user_id,
            )

        await self._execute_query(query, "Failed to store Gmail credentials")

    async def update_gmail_access_token(
        self,
        user_id: str,
        access_token_encrypted: bytes,
        expires_at,
    ) -> None:
        """
        Update Gmail access token after refresh.

        Args:
            user_id: User UUID
            access_token_encrypted: Fernet-encrypted new access token
            expires_at: New expiration timestamp
        """

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET gmail_access_token_encrypted = $1,
                    gmail_token_expires_at = $2,
                    updated_at = NOW()
                WHERE id = $3
                """,
                access_token_encrypted,
                expires_at,
                user_id,
            )

        await self._execute_query(query, "Failed to update Gmail access token")

    async def clear_gmail_credentials(self, user_id: str) -> None:
        """Clear Gmail credentials (disconnect Gmail)."""

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET gmail_access_token_encrypted = NULL,
                    gmail_refresh_token_encrypted = NULL,
                    gmail_token_expires_at = NULL,
                    gmail_email = NULL,
                    gmail_connected_at = NULL,
                    updated_at = NOW()
                WHERE id = $1
                """,
                user_id,
            )

        await self._execute_query(query, "Failed to clear Gmail credentials")

    async def get_gmail_credentials(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get Gmail credentials for API calls.

        Returns:
            Dict with encrypted tokens and metadata, or None if not connected
        """

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT gmail_access_token_encrypted, gmail_refresh_token_encrypted,
                       gmail_token_expires_at, gmail_email, gmail_connected_at
                FROM users
                WHERE id = $1
                """,
                user_id,
            )
            if not row or not row["gmail_access_token_encrypted"]:
                return None
            return {
                "access_token_encrypted": row["gmail_access_token_encrypted"],
                "refresh_token_encrypted": row["gmail_refresh_token_encrypted"],
                "expires_at": row["gmail_token_expires_at"],
                "gmail_email": row["gmail_email"],
                "connected_at": row["gmail_connected_at"],
            }

        return await self._execute_query(query, "Failed to get Gmail credentials")

    async def get_users_with_gmail_connected(self) -> List[Dict[str, Any]]:
        """
        Get all users who have Gmail connected.

        Used by inbox monitoring to scan inboxes for responses.

        Returns:
            List of user dicts with id and gmail credentials
        """
        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT id, email, gmail_email,
                       gmail_access_token_encrypted,
                       gmail_refresh_token_encrypted,
                       gmail_token_expires_at
                FROM users
                WHERE gmail_access_token_encrypted IS NOT NULL
                  AND gmail_email IS NOT NULL
                """
            )
            return [dict(row) for row in rows]

        return await self._execute_query(query, "Failed to get users with Gmail connected")


    # ============================================
    # JOB ENRICHMENT TRACKING
    # ============================================

    async def increment_jobs_enriched(self, user_id: str) -> int:
        """
        Increment the jobs_enriched counter for a user.

        Called when a job enrichment completes successfully.

        Args:
            user_id: User UUID

        Returns:
            New jobs_enriched count
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                UPDATE users
                SET jobs_enriched = jobs_enriched + 1,
                    updated_at = NOW()
                WHERE id = $1
                RETURNING jobs_enriched
                """,
                user_id
            )
            return row["jobs_enriched"] if row else 0

        return await self._execute_query(query, "Failed to increment jobs enriched count")

    # ============================================
    # AI PROFILE METHODS (LLM-generated, for contact matching)
    # ============================================

    async def get_ai_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user's AI-generated profile for contact matching.

        Args:
            user_id: User UUID

        Returns:
            AI profile dict or None if no profile exists
        """
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT ai_profile FROM users WHERE id = $1",
                user_id,
            )
            if not row or not row["ai_profile"]:
                return None
            return json.loads(row["ai_profile"]) if isinstance(row["ai_profile"], str) else row["ai_profile"]

        return await self._execute_query(query, "Failed to fetch user AI profile")

    async def update_ai_profile(self, user_id: str, ai_profile: Dict[str, Any]) -> None:
        """
        Update user's AI-generated profile.

        Args:
            user_id: User UUID
            ai_profile: AI profile dict (replaces existing)
        """
        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET ai_profile = $2, updated_at = NOW()
                WHERE id = $1
                """,
                user_id,
                json.dumps(ai_profile),
            )

        await self._execute_query(query, "Failed to update user AI profile")

    # ============================================
    # NOTIFICATION PREFERENCES (Pursuit Feature)
    # ============================================

    async def get_notification_prefs(self, user_id: str) -> Dict[str, Any]:
        """Get user's notification preferences for pursuit feature."""

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT notification_prefs FROM users WHERE id = $1",
                user_id,
            )
            if not row or not row["notification_prefs"]:
                return {"draft_digest": True}  # Default prefs
            prefs = row["notification_prefs"]
            if isinstance(prefs, str):
                return json.loads(prefs)
            return prefs

        return await self._execute_query(query, "Failed to get notification prefs")

    async def update_notification_prefs(
        self, user_id: str, prefs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Update user's notification preferences (merges with existing)."""

        async def query(conn):
            # Get current prefs
            current_json = await conn.fetchval(
                "SELECT notification_prefs FROM users WHERE id = $1",
                user_id,
            )
            current = json.loads(current_json) if current_json else {"draft_digest": True}

            # Merge (new prefs override)
            merged = {**current, **prefs}

            await conn.execute(
                """
                UPDATE users
                SET notification_prefs = $2, updated_at = NOW()
                WHERE id = $1
                """,
                user_id,
                json.dumps(merged),
            )
            return merged

        return await self._execute_query(query, "Failed to update notification prefs")


# Global singleton instance
users_dao = UsersDAO()
