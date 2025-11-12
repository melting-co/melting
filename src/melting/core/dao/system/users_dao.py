"""Users Data Access Object"""

from typing import Dict, Any, Optional
from melting.core.common.database import acquire_connection, release_connection
from melting.core.common.logging import app_logger
from melting.core.dao.models import User


class UsersDAO:
    """Data access object for users table"""

    async def get_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID - returns User model with UUID auto-converted to string"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM users WHERE id = $1",
                    user_id
                )
                return User(**dict(row)) if row else None
        finally:
            await release_connection(managed_conn)

    async def get_by_username(self, username: str) -> Optional[User]:
        """Get user by username - returns User model with UUID auto-converted to string"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM users WHERE username = $1",
                    username
                )
                return User(**dict(row)) if row else None
        finally:
            await release_connection(managed_conn)

    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email - returns User model with UUID auto-converted to string"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM users WHERE email = $1",
                    email
                )
                return User(**dict(row)) if row else None
        finally:
            await release_connection(managed_conn)

    async def create(self, data: Dict[str, Any]) -> User:
        """Create new user - returns User model with UUID auto-converted to string"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(
                    """INSERT INTO users (username, email, password_hash)
                       VALUES ($1, $2, $3)
                       RETURNING *""",
                    data["username"],
                    data.get("email"),
                    data["password_hash"]
                )
                return User(**dict(row))
        finally:
            await release_connection(managed_conn)

    async def update(self, user_id: str, data: Dict[str, Any]) -> Optional[User]:
        """Update user - returns User model with UUID auto-converted to string"""
        # Build dynamic UPDATE query based on provided fields
        update_fields = []
        params = []
        param_count = 1

        allowed_fields = ["username", "email", "password_hash", "must_change_password"]
        for field in allowed_fields:
            if field in data:
                update_fields.append(f"{field} = ${param_count}")
                params.append(data[field])
                param_count += 1

        if not update_fields:
            # No fields to update, just return current user
            return await self.get_by_id(user_id)

        # Add updated_at timestamp
        update_fields.append(f"updated_at = NOW()")

        # Add user_id as final parameter
        params.append(user_id)

        query = f"""
            UPDATE users
            SET {', '.join(update_fields)}
            WHERE id = ${param_count}
            RETURNING *
        """

        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                row = await conn.fetchrow(query, *params)
                return User(**dict(row)) if row else None
        finally:
            await release_connection(managed_conn)

    async def increment_failed_login(self, user_id: str) -> None:
        """Increment failed login attempts"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.execute(
                    """UPDATE users
                       SET failed_login_attempts = failed_login_attempts + 1,
                           last_failed_login = NOW()
                       WHERE id = $1""",
                    user_id
                )
        finally:
            await release_connection(managed_conn)

    async def reset_failed_login(self, user_id: str) -> None:
        """Reset failed login attempts"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.execute(
                    """UPDATE users
                       SET failed_login_attempts = 0,
                           last_failed_login = NULL
                       WHERE id = $1""",
                    user_id
                )
        finally:
            await release_connection(managed_conn)

    async def update_last_login(self, user_id: str) -> None:
        """Update last login timestamp"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.execute(
                    "UPDATE users SET last_login = NOW() WHERE id = $1",
                    user_id
                )
        finally:
            await release_connection(managed_conn)

    async def update_failed_login(self, user_id: str, failed_attempts: int, locked_until) -> None:
        """Update failed login attempts and lockout time"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.execute(
                    """UPDATE users
                       SET failed_login_attempts = $1,
                           locked_until = $2
                       WHERE id = $3""",
                    failed_attempts,
                    locked_until,
                    user_id
                )
        finally:
            await release_connection(managed_conn)

    async def update_password(self, user_id: str, password_hash: str) -> None:
        """Update user password and clear must_change_password flag"""
        managed_conn = await acquire_connection()
        try:
            async with managed_conn as conn:
                await conn.execute(
                    """UPDATE users
                       SET password_hash = $1,
                           must_change_password = FALSE,
                           updated_at = NOW()
                       WHERE id = $2""",
                    password_hash,
                    user_id
                )
        finally:
            await release_connection(managed_conn)


# Global singleton instance
users_dao = UsersDAO()
