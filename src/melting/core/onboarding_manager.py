"""
Onboarding Manager - Business logic for user onboarding flow.

Handles:
- Application submission (public)
- Application review (admin)
- User creation with temp password (approve flow)
- Invite email sending
- Resend invite flow
- Profile completion
"""

import re
import secrets
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from melting.core.dao.applications_dao import applications_dao
from melting.core.dao.notifications_dao import notifications_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import (
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting.core.infrastructure.logging import app_logger

# Constants
TEMP_PASSWORD_LENGTH = 16
TEMP_PASSWORD_EXPIRY_DAYS = 7
MAX_TEXT_FIELD_LENGTH = 2000
LINKEDIN_URL_PATTERN = re.compile(
    r'^https?://(www\.)?linkedin\.com/in/[\w\-]+/?$',
    re.IGNORECASE
)
EMAIL_PATTERN = re.compile(
    r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
)

# Valid options for multiple choice fields
VALID_JOB_SEARCH_STAGES = {'actively_interviewing', 'casually_looking', 'starting_soon', 'just_exploring'}
VALID_URGENCIES = {'asap', 'within_3_months', 'just_exploring'}
VALID_CURRENT_STATUSES = {'employed', 'unemployed', 'freelancing', 'student'}



class OnboardingManager:
    """Business logic for user onboarding - waitlist, approval, invites, and profile setup."""

    # ============================================
    # PUBLIC SUBMISSION
    # ============================================

    async def submit_application(
        self,
        email: str,
        name: str,
        job_search_stage: str,
        urgency: str,
        current_status: str,
        linkedin_url: Optional[str] = None,
        referral_source: Optional[str] = None,
        additional_info: Optional[str] = None,
        ip_address: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Submit a new application (public endpoint).

        Args:
            email: Applicant email
            name: Applicant name
            job_search_stage: Job search stage (actively_interviewing, casually_looking, starting_soon, just_exploring)
            urgency: Job search urgency (asap, within_3_months, just_exploring)
            current_status: Current employment status (employed, unemployed, freelancing, student)
            linkedin_url: Optional LinkedIn profile URL
            referral_source: Optional - how they heard about us
            additional_info: Optional - anything else they want to share
            ip_address: Optional IP address for fraud detection

        Returns:
            {"application_id": UUID}

        Raises:
            ValidationException: If validation fails or duplicate email
        """
        # Validate email
        self._validate_email(email)

        # Validate name
        if not name or not name.strip():
            raise ValidationException("Name is required")

        # Validate LinkedIn URL if provided
        if linkedin_url:
            self._validate_linkedin_url(linkedin_url)

        # Validate multiple choice fields
        self._validate_mc_field("job_search_stage", job_search_stage, VALID_JOB_SEARCH_STAGES)
        self._validate_mc_field("urgency", urgency, VALID_URGENCIES)
        self._validate_mc_field("current_status", current_status, VALID_CURRENT_STATUSES)

        # Validate optional text field lengths
        if referral_source and len(referral_source) > MAX_TEXT_FIELD_LENGTH:
            raise ValidationException(f"referral_source must be {MAX_TEXT_FIELD_LENGTH} characters or less")
        if additional_info and len(additional_info) > MAX_TEXT_FIELD_LENGTH:
            raise ValidationException(f"additional_info must be {MAX_TEXT_FIELD_LENGTH} characters or less")

        # Check for duplicate email
        if await applications_dao.exists_by_email(email):
            raise ValidationException("An application with this email already exists")

        # Also check if user already exists with this email
        existing_user = await users_dao.get_by_email(email)
        if existing_user:
            raise ValidationException("An account with this email already exists")

        # Create application
        application = await applications_dao.create(
            email=email.strip().lower(),
            name=name.strip(),
            job_search_stage=job_search_stage,
            urgency=urgency,
            current_status=current_status,
            linkedin_url=linkedin_url.strip() if linkedin_url else None,
            referral_source=referral_source.strip() if referral_source else None,
            additional_info=additional_info.strip() if additional_info else None,
            ip_address=ip_address
        )

        app_logger.info(f"New application submitted: {application['id']} ({email})")

        return {"application_id": str(application["id"])}

    # ============================================
    # ADMIN: LIST AND VIEW
    # ============================================

    async def get_applications(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Get all applications (admin only).

        Args:
            status: Optional filter by status (pending, approved, waitlisted)
            limit: Max results
            offset: Pagination offset

        Returns:
            {"applications": [...], "total": int}
        """
        if status and status not in ("pending", "approved", "waitlisted"):
            raise ValidationException("Invalid status filter")

        applications = await applications_dao.get_all(
            status=status,
            limit=limit,
            offset=offset
        )
        total = await applications_dao.get_count(status=status)

        return {
            "applications": applications,
            "total": total
        }

    async def get_application(self, application_id: str) -> Dict[str, Any]:
        """Get a single application by ID (admin only)."""
        application = await applications_dao.get_by_id(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")
        return application

    # ============================================
    # ADMIN: UPDATE
    # ============================================

    async def update_application(
        self,
        application_id: str,
        admin_notes: Optional[str] = None,
        status: Optional[str] = None,
        reviewed_by: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update application fields (admin only).

        Args:
            application_id: Application UUID
            admin_notes: Optional admin notes to update
            status: Optional status to update
            reviewed_by: Admin user ID (required if status changes)

        Returns:
            Updated application

        Raises:
            ResourceNotFoundException: If not found
            ValidationException: If invalid status
        """
        # Verify application exists
        existing = await applications_dao.get_by_id(application_id)
        if not existing:
            raise ResourceNotFoundException("Application not found")

        # Validate status if provided
        if status and status not in ("pending", "approved", "waitlisted"):
            raise ValidationException("Invalid status")

        # Update application
        updated = await applications_dao.update(
            application_id=application_id,
            admin_notes=admin_notes,
            status=status,
            reviewed_by=reviewed_by
        )

        app_logger.info(f"Application {application_id} updated by admin {reviewed_by}")
        return updated

    # ============================================
    # ADMIN: APPROVE FLOW
    # ============================================

    async def approve_application(
        self,
        application_id: str,
        admin_user_id: str
    ) -> Dict[str, Any]:
        """
        Approve application: create user with temp password, send invite email.

        Args:
            application_id: Application UUID
            admin_user_id: Admin user ID doing the approval

        Returns:
            {"user_id": UUID, "temp_password": str}

        Raises:
            ResourceNotFoundException: If application not found
            ValidationException: If application already processed
            SystemOperationException: If email sending fails
        """
        from melting.core.auth.auth_utils import generate_password_hash

        # Get application
        application = await applications_dao.get_by_id(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")

        if application["status"] != "pending" and application["status"] != "waitlisted":
            raise ValidationException(
                f"Application already processed (status: {application['status']})"
            )

        # Check if user already exists with this email
        existing_user = await users_dao.get_by_email(application["email"])
        if existing_user:
            raise ValidationException("User with this email already exists")

        # Generate temp password
        temp_password = self._generate_temp_password()
        password_hash = generate_password_hash(temp_password)
        expires_at = datetime.now() + timedelta(days=TEMP_PASSWORD_EXPIRY_DAYS)

        # Create user with temp password
        user = await users_dao.create_with_temp_password(
            username=application["email"],  # Use email as username
            email=application["email"],
            password_hash=password_hash,
            temp_password_expires_at=expires_at
        )

        # Update application status
        await applications_dao.update_status(
            application_id=application_id,
            status="approved",
            reviewed_by=admin_user_id
        )

        # Send invite email
        try:
            await self._send_invite_email(
                admin_user_id=admin_user_id,
                to_email=application["email"],
                to_name=application["name"],
                temp_password=temp_password
            )
        except Exception as e:
            # Rollback: delete user and reset application status
            app_logger.error(f"Failed to send invite email, rolling back: {e}")
            await users_dao.delete(user.id)
            await applications_dao.update_status(
                application_id=application_id,
                status="pending",
                reviewed_by=admin_user_id
            )
            raise SystemOperationException("Failed to send invite email", e)

        app_logger.info(
            f"Application {application_id} approved by {admin_user_id}, "
            f"user {user.id} created"
        )

        return {
            "user_id": user.id,
            "temp_password": temp_password
        }

    # ============================================
    # ADMIN: WAITLIST FLOW
    # ============================================

    async def waitlist_application(
        self,
        application_id: str,
        admin_user_id: str
    ) -> Dict[str, Any]:
        """
        Waitlist application: update status, send waitlist email.

        Args:
            application_id: Application UUID
            admin_user_id: Admin user ID doing the review

        Returns:
            Updated application

        Raises:
            ResourceNotFoundException: If application not found
            ValidationException: If application already approved
            SystemOperationException: If email sending fails
        """
        # Get application
        application = await applications_dao.get_by_id(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")

        if application["status"] == "approved":
            raise ValidationException("Cannot waitlist an approved application")

        # Send waitlist email first (so we can fail before updating status)
        try:
            await self._send_waitlist_email(
                admin_user_id=admin_user_id,
                to_email=application["email"],
                to_name=application["name"]
            )
        except Exception as e:
            raise SystemOperationException("Failed to send waitlist email", e)

        # Update application status
        updated = await applications_dao.update_status(
            application_id=application_id,
            status="waitlisted",
            reviewed_by=admin_user_id
        )

        app_logger.info(f"Application {application_id} waitlisted by {admin_user_id}")

        return updated

    # ============================================
    # ADMIN: RESEND INVITE
    # ============================================

    async def resend_invite(
        self,
        application_id: str,
        admin_user_id: str
    ) -> Dict[str, Any]:
        """
        Resend invite for an approved application (generates new temp password).

        Args:
            application_id: Application UUID
            admin_user_id: Admin user ID

        Returns:
            {"success": True}

        Raises:
            ResourceNotFoundException: If application not found
            ValidationException: If application not approved
            SystemOperationException: If email sending fails
        """
        from melting.core.auth.auth_utils import generate_password_hash

        # Get application
        application = await applications_dao.get_by_id(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")

        if application["status"] != "approved":
            raise ValidationException("Can only resend invite for approved applications")

        # Find the user
        user = await users_dao.get_by_email(application["email"])
        if not user:
            raise ResourceNotFoundException("User not found for this application")

        # Generate new temp password
        temp_password = self._generate_temp_password()
        password_hash = generate_password_hash(temp_password)
        expires_at = datetime.now() + timedelta(days=TEMP_PASSWORD_EXPIRY_DAYS)

        # Update user's temp password
        await users_dao.update_temp_password(
            user_id=user.id,
            password_hash=password_hash,
            temp_password_expires_at=expires_at
        )

        # Send invite email
        try:
            await self._send_invite_email(
                admin_user_id=admin_user_id,
                to_email=application["email"],
                to_name=application["name"],
                temp_password=temp_password
            )
        except Exception as e:
            raise SystemOperationException("Failed to send invite email", e)

        app_logger.info(
            f"Invite resent for application {application_id} by {admin_user_id}"
        )

        return {"success": True}

    # ============================================
    # ADMIN NOTIFICATIONS
    # ============================================

    async def notify_admins_new_application(
        self,
        application_id: str,
        applicant_name: str,
        applicant_email: str
    ) -> None:
        """
        Create notification for all admins about new application."""
        admin_users = await users_dao.get_admin_users()

        for admin in admin_users:
            await notifications_dao.create(
                user_id=admin.id,
                notification_type="new_application",
                title="New Application",
                message=f"New application from {applicant_name} ({applicant_email})",
                metadata={"application_id": application_id}
            )

        app_logger.info(
            f"Notified {len(admin_users)} admins about new application {application_id}"
        )

    # ============================================
    # PROFILE COMPLETION
    # ============================================

    async def complete_profile(
        self,
        user_id: str,
        new_password: str,
        phone_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Complete user profile after first login with temp password.

        Args:
            user_id: User UUID
            new_password: User's chosen permanent password
            phone_number: Optional phone number

        Returns:
            {"status": "success"}

        Raises:
            ValidationException: If password doesn't meet requirements
            ResourceNotFoundException: If user not found
        """
        from melting.core.auth.auth_utils import (
            generate_password_hash,
            validate_password_strength,
        )

        # Validate password strength
        is_valid, error_message = validate_password_strength(new_password)
        if not is_valid:
            raise ValidationException(error_message)

        # Get user
        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException("User not found")

        # Update password and clear temp_password_expires_at
        password_hash = generate_password_hash(new_password)
        await users_dao.update_password_and_clear_temp(user_id, password_hash)

        # Update user info if provided (phone_number is now a top-level column)
        if phone_number:
            await users_dao.update_user_info(user_id, phone_number=phone_number)

        app_logger.info(f"Profile completed for user {user_id}")

        return {"status": "success"}

    # ============================================
    # EMAIL SENDING (PRIVATE)
    # ============================================

    async def _send_invite_email(
        self,
        admin_user_id: str,
        to_email: str,
        to_name: str,
        temp_password: str
    ) -> None:
        """Send invite email via admin's Gmail."""
        from melting.connectors.gmail_client import gmail_client
        from melting.core.users.user_manager import user_manager

        subject = "You're in! Complete your Melting account"
        body = f"""Hi {to_name},

Great news! Your application to Melting has been approved.

Here are your temporary login credentials:

Email: {to_email}
Temporary Password: {temp_password}

Please log in and complete your profile setup. You'll be prompted to set a new password on your first login.

Important: This temporary password expires in 7 days.

Login here: https://melting.live

Welcome to Melting!

Best regards,
The Melting Team
"""

        # Get admin's Gmail credentials
        access_token, from_email = await user_manager.get_valid_gmail_credentials(admin_user_id)

        await gmail_client.send_email(
            access_token=access_token,
            from_email=from_email,
            to_email=to_email,
            subject=subject,
            body=body
        )

        app_logger.info(f"Sent invite email to {to_email}")

    async def _send_waitlist_email(
        self,
        admin_user_id: str,
        to_email: str,
        to_name: str
    ) -> None:
        """Send waitlist email via admin's Gmail."""
        from melting.connectors.gmail_client import gmail_client
        from melting.core.users.user_manager import user_manager

        subject = "Your Melting application status"
        body = f"""Hi {to_name},

Thank you for your interest in Melting!

We've received your application and reviewed it carefully. At this time, we've placed you on our waitlist as we're managing capacity for our current user base.

We'll reach out as soon as a spot opens up. In the meantime, thank you for your patience and interest in our platform.

Best regards,
The Melting Team
"""

        # Get admin's Gmail credentials
        access_token, from_email = await user_manager.get_valid_gmail_credentials(admin_user_id)

        await gmail_client.send_email(
            access_token=access_token,
            from_email=from_email,
            to_email=to_email,
            subject=subject,
            body=body
        )

        app_logger.info(f"Sent waitlist email to {to_email}")

    # ============================================
    # VALIDATION (PRIVATE)
    # ============================================

    def _validate_email(self, email: str) -> None:
        """Validate email format."""
        if not email or not email.strip():
            raise ValidationException("Email is required")
        if not EMAIL_PATTERN.match(email.strip()):
            raise ValidationException("Invalid email format")

    def _validate_linkedin_url(self, url: str) -> None:
        """Validate LinkedIn URL format."""
        if not LINKEDIN_URL_PATTERN.match(url.strip()):
            raise ValidationException(
                "LinkedIn URL must be in format: https://linkedin.com/in/username"
            )

    def _validate_mc_field(self, field_name: str, value: str, valid_options: set) -> None:
        """Validate multiple choice field value."""
        if not value:
            raise ValidationException(f"{field_name} is required")
        if value not in valid_options:
            raise ValidationException(
                f"Invalid {field_name}. Must be one of: {', '.join(sorted(valid_options))}"
            )


    def _generate_temp_password(self) -> str:
        """Generate a random temporary password."""
        # Generate alphanumeric password
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        return ''.join(secrets.choice(alphabet) for _ in range(TEMP_PASSWORD_LENGTH))


# Singleton instance
onboarding_manager = OnboardingManager()
