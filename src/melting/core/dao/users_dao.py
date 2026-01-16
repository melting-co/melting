"""
Users Data Access Object - V2 Schema

V2 Schema Changes from V1:
- Dropped `username` - use email as the sole identifier
- `resume` JSONB consolidates: text, gcs_key, gcs_bucket, file_name, size_bytes, uploaded_at
- `profile` JSONB merges: old preferences + ai_profile into single field
- `gmail` JSONB consolidates: email, access_token_encrypted, refresh_token_encrypted, token_expires_at, connected_at
- Dropped `jobs_enriched` (compute from api_usage if needed)
- Dropped `notification_prefs` (add back when needed)
"""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from melting.core.dao.base_dao import BaseDAO
from melting.core.exceptions import ValidationException
from melting.core.models.users import User


class UsersDAO(BaseDAO):
    """Data access object for users table (V2 schema)."""

    # =========================================================================
    # CORE CRUD
    # =========================================================================

    async def get_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID."""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch user")

    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email (primary identifier in V2)."""
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM users WHERE email = $1", email)
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch user by email")

    async def get_all_users(self) -> List[User]:
        """Get all users - for admin user management."""
        async def query(conn):
            rows = await conn.fetch(
                """SELECT * FROM users ORDER BY created_at DESC"""
            )
            return [User(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch all users")

    async def get_admin_users(self) -> List[User]:
        """Get all admin users (for sending notifications)."""
        async def query(conn):
            rows = await conn.fetch(
                """SELECT * FROM users WHERE is_admin = TRUE AND is_active = TRUE"""
            )
            return [User(**dict(row)) for row in rows]

        return await self._execute_query(query, "Failed to fetch admin users")

    async def create(self, email: str, password_hash: str) -> User:
        """
        Create new user with email as identifier.

        Note: V2 drops username - email is the sole identifier.
        """
        async def query(conn):
            row = await conn.fetchrow(
                """INSERT INTO users (email, password_hash)
                   VALUES ($1, $2)
                   RETURNING *""",
                email,
                password_hash
            )
            return User(**dict(row))

        return await self._execute_query(query, "Failed to create user")

    async def delete(self, user_id: str) -> bool:
        """Delete user by ID - cascades to junction tables."""
        async def query(conn):
            result = await conn.execute(
                "DELETE FROM users WHERE id = $1",
                user_id
            )
            return result == "DELETE 1"

        return await self._execute_query(query, "Failed to delete user")

    # =========================================================================
    # USER INFO (top-level columns)
    # =========================================================================

    async def update_user_info(
        self,
        user_id: str,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        github_username: Optional[str] = None,
        phone_number: Optional[str] = None,
    ) -> None:
        """Update user's basic info columns. Only updates non-None values."""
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

            # Build query with parameterized placeholders (field names are hardcoded, not user input)
            set_clause = ", ".join(update_fields)
            query_sql = "UPDATE users SET " + set_clause + " WHERE id = $" + str(param_count)
            await conn.execute(query_sql, *params)

        await self._execute_query(query, "Failed to update user info")

    async def update(self, user_id: str, updates: Dict[str, Any]) -> Optional[User]:
        """
        Generic update for allowed user fields.

        Allowed fields: is_active, password_hash, must_change_password
        """
        async def query(conn):
            allowed_fields = {"is_active", "password_hash", "must_change_password"}

            update_fields = []
            values = [user_id]
            param_num = 2

            for field, value in updates.items():
                if field not in allowed_fields:
                    continue
                update_fields.append(f"{field} = ${param_num}")
                values.append(value)
                param_num += 1

            if not update_fields:
                row = await conn.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
                return User(**dict(row)) if row else None

            query_str = f"""
                UPDATE users
                SET {', '.join(update_fields)}, updated_at = NOW()
                WHERE id = $1
                RETURNING *
            """
            row = await conn.fetchrow(query_str, *values)
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to update user")

    # =========================================================================
    # AUTHENTICATION & PASSWORD
    # =========================================================================

    async def update_last_login(self, user_id: str) -> None:
        """Set last_login to current time after successful authentication."""
        async def query(conn):
            await conn.execute(
                "UPDATE users SET last_login = NOW() WHERE id = $1",
                user_id
            )

        await self._execute_query(query, "Failed to update last login timestamp")

    async def update_failed_login(
        self, user_id: str, failed_attempts: int, locked_until: Optional[datetime]
    ) -> None:
        """Update failed login attempts and lockout time."""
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

    async def reset_failed_login(self, user_id: str) -> None:
        """Clear failed_login_attempts counter and locked_until after successful login."""
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET failed_login_attempts = 0,
                       locked_until = NULL
                   WHERE id = $1""",
                user_id
            )

        await self._execute_query(query, "Failed to reset failed login attempts")

    async def update_password(self, user_id: str, password_hash: str) -> None:
        """Update user password and clear must_change_password flag."""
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

    async def set_admin_status(self, user_id: str, is_admin: bool) -> None:
        """Set user's admin status."""
        async def query(conn):
            await conn.execute(
                """UPDATE users
                   SET is_admin = $1, updated_at = NOW()
                   WHERE id = $2""",
                is_admin,
                user_id
            )

        await self._execute_query(query, "Failed to set admin status")

    # =========================================================================
    # TEMP PASSWORD (Invite Flow)
    # =========================================================================

    async def create_with_temp_password(
        self,
        email: str,
        password_hash: str,
        temp_password_expires_at: datetime
    ) -> User:
        """
        Create new user with temporary password (for invite flow).
        V2: No username, email is the identifier.
        """
        async def query(conn):
            row = await conn.fetchrow(
                """INSERT INTO users (email, password_hash, temp_password_expires_at)
                   VALUES ($1, $2, $3)
                   RETURNING *""",
                email,
                password_hash,
                temp_password_expires_at
            )
            return User(**dict(row))

        return await self._execute_query(query, "Failed to create user with temp password")

    async def update_password_and_clear_temp(self, user_id: str, password_hash: str) -> None:
        """Update user password and clear temp_password_expires_at (profile completion)."""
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
        temp_password_expires_at: datetime
    ) -> None:
        """Update temp password (for resend invite flow)."""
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

    # =========================================================================
    # PASSWORD RESET TOKEN
    # =========================================================================

    async def store_password_reset_token(
        self,
        user_id: str,
        token_hash: str,
        expires_at: datetime
    ) -> None:
        """Store a password reset token hash for a user."""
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
        """Look up a user by their password reset token hash."""
        async def query(conn):
            row = await conn.fetchrow(
                """SELECT * FROM users
                   WHERE password_reset_token_hash = $1""",
                token_hash
            )
            return User(**dict(row)) if row else None

        return await self._execute_query(query, "Failed to fetch user by reset token")

    async def clear_password_reset_token(self, user_id: str) -> None:
        """Clear the password reset token after it has been used."""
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

    # =========================================================================
    # RESUME (V2: JSONB field)
    # =========================================================================

    async def update_resume(
        self,
        user_id: str,
        gcs_key: str,
        gcs_bucket: str,
        file_name: str,
        size_bytes: int,
        text: str,
    ) -> None:
        """
        Update user's resume (V2: stores as JSONB).

        JSONB structure:
        {
            "text": "Extracted text content...",
            "gcs_key": "users/{user_id}/resume_{uuid}.pdf",
            "gcs_bucket": "melting-io-user-data",
            "file_name": "John_Doe_Resume.pdf",
            "size_bytes": 125000,
            "uploaded_at": "2025-01-08T12:00:00Z"
        }
        """
        resume_data = {
            "text": text,
            "gcs_key": gcs_key,
            "gcs_bucket": gcs_bucket,
            "file_name": file_name,
            "size_bytes": size_bytes,
            "uploaded_at": datetime.utcnow().isoformat() + "Z",
        }

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET resume = $1, updated_at = NOW()
                WHERE id = $2
                """,
                json.dumps(resume_data),
                user_id,
            )

        await self._execute_query(query, "Failed to update resume")

    async def get_resume(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user's resume JSONB."""
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT resume FROM users WHERE id = $1",
                user_id,
            )
            if not row or not row["resume"]:
                return None
            resume = row["resume"]
            if isinstance(resume, str):
                return json.loads(resume)
            return resume

        return await self._execute_query(query, "Failed to get resume")

    async def delete_resume(self, user_id: str) -> None:
        """Delete user's resume (set to NULL)."""
        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET resume = NULL, updated_at = NOW()
                WHERE id = $1
                """,
                user_id,
            )

        await self._execute_query(query, "Failed to delete resume")

    # =========================================================================
    # PROFILE (V2: JSONB field - merged preferences + ai_profile)
    # =========================================================================

    async def get_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user's profile JSONB.

        V2 profile consolidates:
        - User preferences (target_titles, min_salary, remote_preference, etc.)
        - AI-generated profile (summary, function, skills, goals, passions, values)
        """
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT profile FROM users WHERE id = $1",
                user_id,
            )
            if not row or not row["profile"]:
                return None
            profile = row["profile"]
            if isinstance(profile, str):
                return json.loads(profile)
            return profile

        return await self._execute_query(query, "Failed to get profile")

    async def update_profile(
        self,
        user_id: str,
        profile_updates: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Update user profile (deep merge with existing).

        Args:
            user_id: User UUID
            profile_updates: Profile dict (will be merged with existing)

        Returns:
            Updated profile dict
        """
        async def query(conn):
            current_json = await conn.fetchval(
                "SELECT profile FROM users WHERE id = $1",
                user_id,
            )
            current = json.loads(current_json) if current_json else {}

            merged = self._deep_merge(current, profile_updates)
            merged["last_edited_at"] = datetime.utcnow().isoformat() + "Z"

            await conn.execute(
                """
                UPDATE users
                SET profile = $1, updated_at = NOW()
                WHERE id = $2
                """,
                json.dumps(merged),
                user_id,
            )

            return merged

        return await self._execute_query(query, "Failed to update profile")

    async def replace_profile(self, user_id: str, profile: Dict[str, Any]) -> None:
        """
        Replace entire profile (for AI-generated profile updates).

        Use update_profile() for partial updates; this replaces the entire profile.
        """
        profile["last_edited_at"] = datetime.utcnow().isoformat() + "Z"

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET profile = $1, updated_at = NOW()
                WHERE id = $2
                """,
                json.dumps(profile),
                user_id,
            )

        await self._execute_query(query, "Failed to replace profile")

    # =========================================================================
    # GMAIL OAUTH (V2: JSONB field)
    # =========================================================================

    async def update_gmail_credentials(
        self,
        user_id: str,
        access_token_encrypted: bytes,
        refresh_token_encrypted: bytes,
        expires_at: datetime,
        gmail_email: str,
    ) -> None:
        """
        Store Gmail OAuth credentials (V2: stores as JSONB).

        JSONB structure:
        {
            "email": "user@gmail.com",
            "access_token_encrypted": "base64...",
            "refresh_token_encrypted": "base64...",
            "token_expires_at": "2025-01-08T13:00:00Z",
            "connected_at": "2025-01-01T10:00:00Z"
        }
        """
        import base64

        gmail_data = {
            "email": gmail_email,
            "access_token_encrypted": base64.b64encode(access_token_encrypted).decode("utf-8"),
            "refresh_token_encrypted": base64.b64encode(refresh_token_encrypted).decode("utf-8"),
            "token_expires_at": expires_at.isoformat() if expires_at else None,
            "connected_at": datetime.utcnow().isoformat() + "Z",
        }

        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET gmail = $1, updated_at = NOW()
                WHERE id = $2
                """,
                json.dumps(gmail_data),
                user_id,
            )

        await self._execute_query(query, "Failed to store Gmail credentials")

    async def update_gmail_access_token(
        self,
        user_id: str,
        access_token_encrypted: bytes,
        expires_at: datetime,
    ) -> None:
        """Update Gmail access token after refresh (partial update)."""
        import base64

        async def query(conn):
            # Get current gmail data
            current_json = await conn.fetchval(
                "SELECT gmail FROM users WHERE id = $1",
                user_id,
            )
            if not current_json:
                raise ValidationException("Gmail not connected")

            current = json.loads(current_json) if isinstance(current_json, str) else current_json
            current["access_token_encrypted"] = base64.b64encode(access_token_encrypted).decode("utf-8")
            current["token_expires_at"] = expires_at.isoformat() if expires_at else None

            await conn.execute(
                """
                UPDATE users
                SET gmail = $1, updated_at = NOW()
                WHERE id = $2
                """,
                json.dumps(current),
                user_id,
            )

        await self._execute_query(query, "Failed to update Gmail access token")

    async def get_gmail_credentials(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get Gmail credentials for API calls.

        Returns dict with decoded bytes for tokens, or None if not connected.
        """
        import base64
        from datetime import datetime as dt

        async def query(conn):
            row = await conn.fetchrow(
                "SELECT gmail FROM users WHERE id = $1",
                user_id,
            )
            if not row or not row["gmail"]:
                return None

            gmail = row["gmail"]
            if isinstance(gmail, str):
                gmail = json.loads(gmail)

            # Decode tokens from base64 back to bytes
            return {
                "access_token_encrypted": base64.b64decode(gmail["access_token_encrypted"]),
                "refresh_token_encrypted": base64.b64decode(gmail["refresh_token_encrypted"]),
                "expires_at": dt.fromisoformat(gmail["token_expires_at"].rstrip("Z")) if gmail.get("token_expires_at") else None,
                "gmail_email": gmail["email"],
                "connected_at": dt.fromisoformat(gmail["connected_at"].rstrip("Z")) if gmail.get("connected_at") else None,
            }

        return await self._execute_query(query, "Failed to get Gmail credentials")

    async def clear_gmail_credentials(self, user_id: str) -> None:
        """Clear Gmail credentials (disconnect Gmail)."""
        async def query(conn):
            await conn.execute(
                """
                UPDATE users
                SET gmail = NULL, updated_at = NOW()
                WHERE id = $1
                """,
                user_id,
            )

        await self._execute_query(query, "Failed to clear Gmail credentials")

    async def get_users_with_gmail_connected(self) -> List[Dict[str, Any]]:
        """
        Get all users who have Gmail connected.

        Used by inbox monitoring to scan inboxes for responses.
        """
        import base64
        from datetime import datetime as dt

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT id, email, gmail
                FROM users
                WHERE gmail IS NOT NULL
                """
            )
            results = []
            for row in rows:
                gmail = row["gmail"]
                if isinstance(gmail, str):
                    gmail = json.loads(gmail)

                results.append({
                    "id": str(row["id"]),
                    "email": row["email"],
                    "gmail_email": gmail["email"],
                    "gmail_access_token_encrypted": base64.b64decode(gmail["access_token_encrypted"]),
                    "gmail_refresh_token_encrypted": base64.b64decode(gmail["refresh_token_encrypted"]),
                    "gmail_token_expires_at": dt.fromisoformat(gmail["token_expires_at"].rstrip("Z")) if gmail.get("token_expires_at") else None,
                })
            return results

        return await self._execute_query(query, "Failed to get users with Gmail connected")

    # =========================================================================
    # MCP API KEYS
    # =========================================================================

    async def create_mcp_api_key(self, user_id: str, name: str) -> Dict[str, Any]:
        """
        Create a new MCP API key for a user.

        Returns the full key (only shown once!) along with metadata.
        Key format: mk_<32 random hex chars>
        """
        import hashlib
        import secrets

        full_key = f"mk_{secrets.token_hex(16)}"  # mk_ + 32 hex chars
        key_prefix = full_key[:8]  # "mk_abc12"
        key_hash = hashlib.sha256(full_key.encode()).hexdigest()

        async def query(conn):
            row = await conn.fetchrow(
                """
                INSERT INTO mcp_api_keys (user_id, key_prefix, key_hash, name)
                VALUES ($1, $2, $3, $4)
                RETURNING id, created_at
                """,
                user_id,
                key_prefix,
                key_hash,
                name,
            )
            return {
                "id": str(row["id"]),
                "key": full_key,  # Only time the full key is returned!
                "key_prefix": key_prefix,
                "name": name,
                "created_at": row["created_at"],
            }

        return await self._execute_query(query, "Failed to create API key")

    async def get_user_id_for_mcp_key(self, key: str) -> Optional[str]:
        """
        Validate an MCP API key and return the user_id if valid.

        Returns None if key is invalid or revoked.
        """
        import hashlib

        key_hash = hashlib.sha256(key.encode()).hexdigest()

        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT user_id FROM mcp_api_keys
                WHERE key_hash = $1 AND revoked_at IS NULL
                """,
                key_hash,
            )
            return str(row["user_id"]) if row else None

        return await self._execute_query(query, "Failed to validate API key")

    async def get_mcp_api_keys(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all MCP API keys for a user.

        Returns list of keys (no hashes exposed, just metadata).
        """

        async def query(conn):
            rows = await conn.fetch(
                """
                SELECT id, key_prefix, name, last_used_at, times_used,
                       revoked_at, created_at
                FROM mcp_api_keys
                WHERE user_id = $1
                ORDER BY created_at DESC
                """,
                user_id,
            )
            return [
                {
                    "id": str(row["id"]),
                    "key_prefix": row["key_prefix"],
                    "name": row["name"],
                    "last_used_at": row["last_used_at"],
                    "times_used": row["times_used"],
                    "is_active": row["revoked_at"] is None,
                    "created_at": row["created_at"],
                }
                for row in rows
            ]

        return await self._execute_query(query, "Failed to fetch API keys")

    async def revoke_mcp_api_key(self, key_id: str, user_id: str) -> bool:
        """
        Revoke an MCP API key (soft delete).

        Only revokes if the key belongs to the specified user.
        Returns True if revoked, False if not found or already revoked.
        """

        async def query(conn):
            result = await conn.execute(
                """
                UPDATE mcp_api_keys
                SET revoked_at = NOW()
                WHERE id = $1 AND user_id = $2 AND revoked_at IS NULL
                """,
                key_id,
                user_id,
            )
            return result == "UPDATE 1"

        return await self._execute_query(query, "Failed to revoke API key")

    # =========================================================================
    # USER CONTEXT (for AI features)
    # =========================================================================

    async def get_user_context(self, user_id: str) -> Dict[str, Any]:
        """
        Get full user context for AI features.

        Returns dict with user info, profile, and resume.
        V2: profile contains both preferences and ai_profile merged.
        """
        async def query(conn):
            row = await conn.fetchrow(
                """
                SELECT first_name, last_name, linkedin_url, github_username,
                       resume, profile, gmail
                FROM users
                WHERE id = $1
                """,
                user_id,
            )
            if not row:
                raise ValidationException("User not found")

            # Parse JSONB fields
            resume = row["resume"]
            if isinstance(resume, str):
                resume = json.loads(resume)

            profile = row["profile"]
            if isinstance(profile, str):
                profile = json.loads(profile)

            gmail = row["gmail"]
            if isinstance(gmail, str):
                gmail = json.loads(gmail)

            return {
                "first_name": row["first_name"],
                "last_name": row["last_name"],
                "linkedin_url": row["linkedin_url"],
                "github_username": row["github_username"],
                "gmail_email": gmail["email"] if gmail else None,
                "resume_text": resume["text"] if resume else None,
                "profile": profile,
            }

        return await self._execute_query(query, "Failed to get user context")

    # =========================================================================
    # HELPERS
    # =========================================================================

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


# Global singleton instance
users_dao = UsersDAO()
