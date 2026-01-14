"""
AdminManager - V2

Business logic for admin operations.

V2 Design:
- Email-only auth (no username)
- Uses admin_dao for applications
- Uses users_dao for user management
- Platform stats computed on-demand
- Uses system Gmail for invite emails (like password reset)
"""

import os
from typing import Any, Dict, List, Optional

from melting_v2.core.auth.auth_utils import (
    generate_password_hash,
    generate_temporary_password,
)
from melting_v2.core.dao.admin_dao import admin_dao
from melting_v2.core.dao.users_dao import users_dao
from melting_v2.core.exceptions import (
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting_v2.infra.logging import app_logger


class AdminManager:
    """
    Manages admin operations.

    Responsibilities:
    - Application management (onboarding waitlist)
    - User management (list, update, delete, reset password)
    - Platform statistics
    """

    # =========================================================================
    # APPLICATION MANAGEMENT
    # =========================================================================

    async def create_application(
        self,
        email: str,
        name: str,
        job_search_stage: str,
        urgency: str,
        current_status: str,
        linkedin_url: Optional[str] = None,
        referral_source: Optional[str] = None,
        additional_info: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create new onboarding application.

        Raises:
            ValidationException: If email already exists
        """
        # Check if application already exists
        exists = await admin_dao.exists_by_email(email)
        if exists:
            raise ValidationException(f"Application with email {email} already exists")

        application = await admin_dao.create_application(
            email=email,
            name=name,
            job_search_stage=job_search_stage,
            urgency=urgency,
            current_status=current_status,
            linkedin_url=linkedin_url,
            referral_source=referral_source,
            additional_info=additional_info,
            ip_address=ip_address,
        )

        app_logger.info(f"Application created: {application.id} for {email}")

        return self._application_to_dict(application)

    async def get_application(self, application_id: str) -> Dict[str, Any]:
        """
        Get application by ID.

        Raises:
            ResourceNotFoundException: If application not found
        """
        application = await admin_dao.get_application(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")

        return self._application_to_dict(application)

    async def list_applications(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """List applications with optional status filter."""
        applications = await admin_dao.get_applications(
            status=status,
            limit=limit,
            offset=offset,
        )

        return [self._application_to_dict(a) for a in applications]

    async def update_application(
        self,
        application_id: str,
        admin_user_id: str,
        status: Optional[str] = None,
        admin_notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update application status and notes.

        Raises:
            ResourceNotFoundException: If application not found
        """
        application = await admin_dao.update_application(
            application_id=application_id,
            status=status,
            admin_notes=admin_notes,
            reviewed_by=admin_user_id if status else None,
        )

        if not application:
            raise ResourceNotFoundException("Application not found")

        app_logger.info(f"Application {application_id} updated by {admin_user_id}")

        return self._application_to_dict(application)

    async def approve_application(
        self,
        application_id: str,
        admin_user_id: str,
    ) -> Dict[str, Any]:
        """
        Approve application and create user account.

        Returns:
            Dict with application status and temporary password
        """
        application = await admin_dao.get_application(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")

        # Generate temporary password
        temp_password = generate_temporary_password()
        password_hash = generate_password_hash(temp_password)

        # Create user account
        user = await users_dao.create(
            email=application.email,
            password_hash=password_hash,
        )

        # Update user info from application
        await users_dao.update_user_info(
            user_id=user.id,
            first_name=application.name.split()[0] if application.name else None,
            last_name=" ".join(application.name.split()[1:]) if application.name and len(application.name.split()) > 1 else None,
        )

        # Set must_change_password flag
        await users_dao.update(user.id, {"must_change_password": True})

        # Update application status
        await admin_dao.update_application(
            application_id=application_id,
            status="approved",
            admin_notes=f"User account created: {user.id}",
            reviewed_by=admin_user_id,
        )

        # Send invite email
        email_sent = False
        email_error = None
        try:
            await self._send_invite_email(
                to_email=application.email,
                to_name=application.name,
                temp_password=temp_password,
            )
            email_sent = True
        except Exception as e:
            # Log error but don't fail approval - user was created successfully
            # Admin can use "Reset Password" to send new credentials if needed
            email_error = str(e)
            app_logger.error(f"Failed to send invite email to {application.email}: {e}")

        app_logger.info(f"Application {application_id} approved, user {user.id} created, email_sent={email_sent}")

        return {
            "status": "approved",
            "user_id": user.id,
            "user_created": True,
            "temporary_password": temp_password,
            "email_sent": email_sent,
            "email_error": email_error,
        }

    async def reject_application(
        self,
        application_id: str,
        admin_user_id: str,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Reject application.

        Raises:
            ResourceNotFoundException: If application not found
        """
        application = await admin_dao.update_application(
            application_id=application_id,
            status="rejected",
            admin_notes=f"Rejected: {reason}" if reason else "Rejected",
            reviewed_by=admin_user_id,
        )

        if not application:
            raise ResourceNotFoundException("Application not found")

        app_logger.info(f"Application {application_id} rejected by {admin_user_id}")

        return self._application_to_dict(application)

    # =========================================================================
    # USER MANAGEMENT
    # =========================================================================

    async def get_all_users(self) -> List[Dict[str, Any]]:
        """Get all users with summary info."""
        users = await users_dao.get_all_users()

        return [
            {
                "id": user.id,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "is_active": user.is_active,
                "is_admin": user.is_admin,
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "last_login": user.last_login.isoformat() if user.last_login else None,
            }
            for user in users
        ]

    async def get_user_details(self, user_id: str) -> Dict[str, Any]:
        """
        Get detailed user info.

        Raises:
            ResourceNotFoundException: If user not found
        """
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        return {
            "id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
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
        data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Update user fields.

        Raises:
            ValidationException: If trying to demote self or invalid fields
            ResourceNotFoundException: If user not found
        """
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        # Prevent admin from demoting themselves
        if user_id == admin_user_id and data.get("is_admin") is False:
            raise ValidationException("Cannot remove your own admin access")

        # Only allow safe fields
        allowed_fields = {"is_active", "is_admin"}
        update_data = {k: v for k, v in data.items() if k in allowed_fields}

        if not update_data:
            raise ValidationException("No valid fields to update")

        # Handle is_admin separately
        is_admin_value = update_data.pop("is_admin", None)

        # Update other fields
        if update_data:
            await users_dao.update(user_id, update_data)

        # Update admin status via dedicated method
        if is_admin_value is not None:
            await users_dao.set_admin_status(user_id, is_admin_value)

        app_logger.info(f"Admin {admin_user_id} updated user {user_id}: {data}")

        return await self.get_user_details(user_id)

    async def reset_user_password(
        self,
        user_id: str,
        admin_user_id: str,
    ) -> Dict[str, str]:
        """
        Reset user password to temporary password.

        Raises:
            ResourceNotFoundException: If user not found
        """
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        # Generate temporary password
        temp_password = generate_temporary_password()
        password_hash = generate_password_hash(temp_password)

        # Update password and set must_change_password
        await users_dao.update(user_id, {
            "password_hash": password_hash,
            "must_change_password": True,
        })

        # Reset failed login attempts
        await users_dao.reset_failed_login(user_id)

        app_logger.info(f"Admin {admin_user_id} reset password for user {user_id}")

        return {
            "temporary_password": temp_password,
            "message": "Password reset. User must change password on next login.",
        }

    async def delete_user(
        self,
        user_id: str,
        admin_user_id: str,
    ) -> Dict[str, str]:
        """
        Delete user.

        Raises:
            ValidationException: If trying to delete self
            ResourceNotFoundException: If user not found
        """
        if user_id == admin_user_id:
            raise ValidationException("Cannot delete your own account")

        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        email = user.email

        deleted = await users_dao.delete(user_id)
        if not deleted:
            raise ResourceNotFoundException("User not found or already deleted")

        app_logger.info(f"Admin {admin_user_id} deleted user {user_id} ({email})")

        return {"message": f"User '{email}' deleted successfully"}

    # =========================================================================
    # PLATFORM STATS
    # =========================================================================

    async def get_platform_stats(self) -> Dict[str, Any]:
        """Get platform-wide statistics."""
        return await admin_dao.get_platform_stats()

    async def get_sourcing_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get sourcing pipeline metrics over a period."""
        return await admin_dao.get_sourcing_stats(days=days)

    # =========================================================================
    # EMAIL SENDING
    # =========================================================================

    async def _send_invite_email(
        self,
        to_email: str,
        to_name: str,
        temp_password: str,
    ) -> None:
        """
        Send invite email with temporary credentials using system Gmail account.

        Args:
            to_email: Recipient email address
            to_name: Recipient name
            temp_password: Temporary password for first login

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
                "Invite email cannot be sent: system email not configured"
            )

        # Decrypt the refresh token and get access token
        encrypted_bytes = encrypted_refresh_token.encode('utf-8')
        refresh_token = decrypt_token(encrypted_bytes)
        token_response = await gmail_client.refresh_access_token(refresh_token)
        access_token = token_response["access_token"]

        # Build login link
        frontend_url = os.getenv("FRONTEND_URL", "https://melting.live")
        login_link = f"{frontend_url}/login"

        # Compose the email
        subject = "You're in! Complete your Melting account"
        body = f"""Hi {to_name},

Great news! Your application to Melting has been approved.

Here are your temporary login credentials:

Email: {to_email}
Temporary Password: {temp_password}

Please log in and complete your profile setup. You'll be prompted to set a new password on your first login.

Important: This temporary password expires in 7 days.

Login here: {login_link}

Welcome to Melting!

Best regards,
The Melting Team
"""

        # Send the email
        await gmail_client.send_email(
            access_token=access_token,
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=system_email,
        )

        app_logger.info(f"Sent invite email to {to_email}")

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _application_to_dict(self, application) -> Dict[str, Any]:
        """Convert application model to dict."""
        return {
            "id": application.id,
            "email": application.email,
            "name": application.name,
            "linkedin_url": application.linkedin_url,
            "job_search_stage": application.job_search_stage,
            "urgency": application.urgency,
            "current_status": application.current_status,
            "referral_source": application.referral_source,
            "additional_info": application.additional_info,
            "ip_address": application.ip_address,
            "status": application.status,
            "admin_notes": application.admin_notes,
            "reviewed_at": application.reviewed_at.isoformat() if application.reviewed_at else None,
            "reviewed_by": application.reviewed_by,
            "created_at": application.created_at.isoformat() if application.created_at else None,
        }


# Singleton instance
admin_manager = AdminManager()
