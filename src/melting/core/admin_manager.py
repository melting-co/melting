"""
Admin Manager

Business logic for admin operations. Only Melting developers should have admin access.
"""

from typing import Any, Dict, List

from melting.core.auth.auth_utils import (
    generate_password_hash,
    generate_temporary_password,
)
from melting.core.auth.request_context_cache import get_request_context_cache
from melting.core.common.logging import app_logger
from melting.core.dao import users_dao
from melting.core.exceptions import ResourceNotFoundException, ValidationException


class AdminManager:
    """
    Manages admin operations for user management.

    Note: Admin functionality is for internal Melting developers only.
    """

    async def get_all_users(self) -> List[Dict[str, Any]]:
        """
        Get all users with summary info for admin listing.

        Returns:
            List of user dictionaries with safe fields (no password hashes)
        """
        users = await users_dao.get_all_users()

        return [
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "is_active": user.is_active,
                "is_admin": user.is_admin,
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "last_login": user.last_login.isoformat() if user.last_login else None,
            }
            for user in users
        ]

    async def get_user_details(self, user_id: str) -> Dict[str, Any]:
        """
        Get detailed user info for admin view.

        Args:
            user_id: User UUID

        Returns:
            User details dictionary

        Raises:
            ResourceNotFoundException: If user not found
        """
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        return {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "is_active": user.is_active,
            "is_admin": user.is_admin,
            "must_change_password": user.must_change_password,
            "failed_login_attempts": user.failed_login_attempts,
            "locked_until": user.locked_until.isoformat() if user.locked_until else None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            "last_login": user.last_login.isoformat() if user.last_login else None,
        }

    async def update_user(
        self,
        user_id: str,
        admin_user_id: str,
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update user fields (admin only).

        Args:
            user_id: User to update
            admin_user_id: Admin performing the action (for safety checks)
            data: Fields to update (is_active, is_admin)

        Returns:
            Updated user details

        Raises:
            ResourceNotFoundException: If user not found
            ValidationException: If trying to demote self
        """
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        # Prevent admin from demoting themselves
        if user_id == admin_user_id and data.get("is_admin") is False:
            raise ValidationException("Cannot remove your own admin access")

        # Only allow safe fields to be updated
        allowed_fields = {"is_active", "is_admin"}
        update_data = {k: v for k, v in data.items() if k in allowed_fields}

        if not update_data:
            raise ValidationException("No valid fields to update")

        # Extract is_admin if present (handle via dedicated method)
        is_admin_value = update_data.pop("is_admin", None)

        # Update other fields if any remain
        if update_data:
            await users_dao.update(user_id, update_data)

        # Update admin status separately via dedicated method
        if is_admin_value is not None:
            await users_dao.set_admin_status(user_id, is_admin_value)
            # Invalidate cache to force re-fetch from database on next request
            # This prevents stale is_admin value from being used after demotion
            cache = get_request_context_cache()
            cache.invalidate(user_id)
            app_logger.info(f"Invalidated cache for user {user_id} after admin status change")

        # Log all changes (reconstruct for logging)
        logged_changes = dict(update_data)
        if is_admin_value is not None:
            logged_changes["is_admin"] = is_admin_value
        app_logger.info(
            f"Admin {admin_user_id} updated user {user_id}: {logged_changes}"
        )

        return await self.get_user_details(user_id)

    async def reset_user_password(
        self,
        user_id: str,
        admin_user_id: str
    ) -> Dict[str, str]:
        """
        Reset a user's password to a temporary password.

        Args:
            user_id: User whose password to reset
            admin_user_id: Admin performing the action

        Returns:
            Dict with temporary password

        Raises:
            ResourceNotFoundException: If user not found
        """
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        # Generate temporary password
        temp_password = generate_temporary_password()
        password_hash = generate_password_hash(temp_password)

        # Update password and set must_change_password flag
        await users_dao.update(user_id, {
            "password_hash": password_hash,
            "must_change_password": True,
        })

        # Reset failed login attempts
        await users_dao.reset_failed_login(user_id)

        app_logger.info(
            f"Admin {admin_user_id} reset password for user {user_id}"
        )

        return {
            "temporary_password": temp_password,
            "message": "Password reset. User must change password on next login."
        }

    async def delete_user(
        self,
        user_id: str,
        admin_user_id: str
    ) -> Dict[str, str]:
        """
        Delete a user (hard delete, cascades to junction tables).

        Args:
            user_id: User to delete
            admin_user_id: Admin performing the action

        Returns:
            Success message

        Raises:
            ResourceNotFoundException: If user not found
            ValidationException: If trying to delete self
        """
        if user_id == admin_user_id:
            raise ValidationException("Cannot delete your own account")

        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        username = user.username

        deleted = await users_dao.delete(user_id)
        if not deleted:
            raise ResourceNotFoundException("User not found or already deleted")

        app_logger.info(
            f"Admin {admin_user_id} deleted user {user_id} ({username})"
        )

        return {"message": f"User '{username}' deleted successfully"}


# Global singleton instance
admin_manager = AdminManager()


def get_admin_manager() -> AdminManager:
    """Get the global admin manager instance"""
    return admin_manager
