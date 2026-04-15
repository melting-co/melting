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

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from melting.core.auth.auth_utils import (
    generate_password_hash,
    generate_temporary_password,
)
from melting.core.dao.admin_dao import admin_dao
from melting.core.dao.api_usage_dao import api_usage_dao
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import (
    ResourceNotFoundException,
    SystemOperationException,
    ValidationException,
)
from melting.core.models.schemas import ApplicationResponse
from melting.infra.logging import app_logger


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
    ) -> ApplicationResponse:
        """Create new onboarding application."""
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

        return ApplicationResponse.from_application(application)

    async def get_application(self, application_id: str) -> ApplicationResponse:
        """Get application by ID."""
        application = await admin_dao.get_application(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")

        return ApplicationResponse.from_application(application)

    async def list_applications(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[ApplicationResponse]:
        """List applications with optional status filter."""
        applications = await admin_dao.get_applications(
            status=status,
            limit=limit,
            offset=offset,
        )

        return [ApplicationResponse.from_application(a) for a in applications]

    async def update_application(
        self,
        application_id: str,
        admin_user_id: str,
        status: Optional[str] = None,
        admin_notes: Optional[str] = None,
    ) -> ApplicationResponse:
        """Update application status and notes."""
        application = await admin_dao.update_application(
            application_id=application_id,
            status=status,
            admin_notes=admin_notes,
            reviewed_by=admin_user_id if status else None,
        )

        if not application:
            raise ResourceNotFoundException("Application not found")

        app_logger.info(f"Application {application_id} updated by {admin_user_id}")

        return ApplicationResponse.from_application(application)

    async def approve_application(
        self,
        application_id: str,
        admin_user_id: str,
    ) -> Dict[str, Any]:
        """Approve application and create user account."""
        application = await admin_dao.get_application(application_id)
        if not application:
            raise ResourceNotFoundException("Application not found")

        temp_password = generate_temporary_password()
        password_hash = generate_password_hash(temp_password)

        user = await users_dao.create(
            email=application.email,
            password_hash=password_hash,
        )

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
    ) -> ApplicationResponse:
        """Reject application."""
        application = await admin_dao.update_application(
            application_id=application_id,
            status="rejected",
            admin_notes=f"Rejected: {reason}" if reason else "Rejected",
            reviewed_by=admin_user_id,
        )

        if not application:
            raise ResourceNotFoundException("Application not found")

        app_logger.info(f"Application {application_id} rejected by {admin_user_id}")

        return ApplicationResponse.from_application(application)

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
        """Get detailed user info."""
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
        """Update user fields."""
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
        """Reset user password to temporary password."""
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
        """Delete user."""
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

    async def get_apollo_credit_stats(self) -> Dict[str, Any]:
        """Get Apollo credit usage stats for the current month."""
        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")
        period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        if now.month == 12:
            period_end = period_start.replace(year=now.year + 1, month=1)
        else:
            period_end = period_start.replace(month=now.month + 1)

        monthly_usage = await api_usage_dao.get_monthly_usage("apollo", current_month)
        by_operation = await api_usage_dao.get_usage_breakdown_by_operation(
            "apollo", period_start, period_end
        )
        by_user = await api_usage_dao.get_usage_breakdown_by_user(
            "apollo", period_start, period_end
        )

        credits_limit = int(os.environ["APOLLO_MONTHLY_CREDITS"])
        credits_used = monthly_usage["units_used"]
        credits_remaining = credits_limit - credits_used
        percent_used = round(credits_used / credits_limit * 100, 1) if credits_limit > 0 else 0.0

        return {
            "credits_used": credits_used,
            "credits_limit": credits_limit,
            "credits_remaining": credits_remaining,
            "percent_used": percent_used,
            "period": current_month,
            "by_operation": by_operation,
            "by_user": by_user,
        }

    async def get_openai_usage_stats(self) -> Dict[str, Any]:
        """Get OpenAI token usage and cost stats for the current month."""
        now = datetime.now(timezone.utc)
        current_month = now.strftime("%Y-%m")
        period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        if now.month == 12:
            period_end = period_start.replace(year=now.year + 1, month=1)
        else:
            period_end = period_start.replace(month=now.month + 1)

        monthly_usage = await api_usage_dao.get_monthly_usage("openai", current_month)
        monthly_cost = await api_usage_dao.get_monthly_cost("openai", current_month)
        by_operation = await api_usage_dao.get_cost_breakdown_by_operation(
            "openai", period_start, period_end
        )
        by_user = await api_usage_dao.get_cost_breakdown_by_user(
            "openai", period_start, period_end
        )

        budget_cents = int(os.environ["OPENAI_MONTHLY_BUDGET_CENTS"])
        cost_cents = monthly_cost["total_cost_cents"]
        budget_remaining_cents = budget_cents - cost_cents
        percent_used = round(cost_cents / budget_cents * 100, 1) if budget_cents > 0 else 0.0

        return {
            "tokens_used": monthly_usage["units_used"],
            "cost_cents": cost_cents,
            "budget_cents": budget_cents,
            "budget_remaining_cents": budget_remaining_cents,
            "percent_used": percent_used,
            "period": current_month,
            "by_operation": by_operation,
            "by_user": by_user,
        }

    async def record_scraper_llm_usage(self, llm_usage: Dict[str, Any]) -> None:
        """Record LLM usage reported by the scraper service via webhook."""
        admins = await users_dao.get_admin_users()
        if not admins:
            app_logger.warning("No admin user found for scraper LLM usage tracking")
            return

        await api_usage_dao.record_usage({
            "user_id": admins[0].id,
            "service_type": "openai",
            "operation_type": "career_scrape",
            "units_used": llm_usage["total_tokens"],
            "resource_type": "llm_call",
            "request_metadata": {
                "model": llm_usage["model"],
                "prompt_tokens": llm_usage["prompt_tokens"],
                "completion_tokens": llm_usage["completion_tokens"],
                "cost_cents": llm_usage["cost_cents"],
                "context_label": "CAREER_SCRAPE",
                "system_operation": True,
            },
        })

        app_logger.info(
            f"Recorded scraper LLM usage: {llm_usage['total_tokens']} tokens, "
            f"${llm_usage['cost_cents'] / 100:.4f}"
        )

    async def set_extension_status(self, is_active: bool, version: str | None) -> dict:
        """Write extension review status to public GCS bucket."""
        if is_active and not version:
            raise ValidationException("Version is required when activating extension review status")

        from google.cloud import storage as gcs

        status = {"is_active": is_active, "version": version}

        try:
            client = gcs.Client()
            bucket = client.bucket("melting-io-content")
            blob = bucket.blob("extension/status.json")
            blob.upload_from_string(
                json.dumps(status),
                content_type="application/json",
            )
        except Exception as e:
            raise SystemOperationException("Failed to write extension status to GCS", e)

        app_logger.info(f"Extension status updated: is_active={is_active}, version={version}")
        return status

    async def _send_invite_email(
        self,
        to_email: str,
        to_name: str,
        temp_password: str,
    ) -> None:
        """
        Send invite email with temporary credentials using service account.

        Uses Google Workspace service account with domain-wide delegation.
        """
        from melting.connectors.gmail_client import gmail_client

        # Service account paths - Cloud Run mounts secret at this path
        service_account_path = os.getenv(
            "GMAIL_SERVICE_ACCOUNT_PATH",
            "/secrets/gmail/service-account.json"
        )
        # Email to send from (must be in the Workspace domain)
        system_email = os.getenv("SYSTEM_GMAIL_EMAIL", "davis@melting.live")

        # Get access token via service account
        access_token = await gmail_client.get_service_account_token(
            service_account_path=service_account_path,
            impersonate_email=system_email,
        )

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

        await gmail_client.send_email(
            access_token=access_token,
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=system_email,
        )

        app_logger.info(f"Sent invite email to {to_email}")

    async def list_pending_gmail_requests(self) -> List[Dict[str, Any]]:
        """List pending Gmail test user requests for admin panel."""
        requests = await users_dao.get_pending_gmail_test_requests()
        return [
            {
                "id": str(row["id"]),
                "user_id": str(row["user_id"]),
                "user_email": row["user_email"],
                "requested_at": row["requested_at"].isoformat() if row["requested_at"] else None,
                "signup_date": row["signup_date"].isoformat() if row["signup_date"] else None,
            }
            for row in requests
        ]

    async def resolve_gmail_request(
        self, request_id: str, admin_user_id: str
    ) -> Dict[str, Any]:
        """Resolve a Gmail test request and send approval email."""
        resolved = await users_dao.resolve_gmail_test_request(request_id, admin_user_id)

        user = await users_dao.get_by_id(str(resolved["user_id"]))

        email_sent = False
        try:
            await self._send_gmail_approval_email(user.email)
            email_sent = True
        except Exception as e:
            app_logger.error(f"Failed to send Gmail approval email to {user.email}: {e}")

        return {
            "request_id": str(resolved["id"]),
            "status": resolved["status"],
            "resolved_at": resolved["resolved_at"].isoformat() if resolved["resolved_at"] else None,
            "email_sent": email_sent,
        }

    async def _send_gmail_approval_email(self, to_email: str) -> None:
        """Send Gmail access approval notification email."""
        from melting.connectors.gmail_client import gmail_client

        service_account_path = os.getenv(
            "GMAIL_SERVICE_ACCOUNT_PATH",
            "/secrets/gmail/service-account.json",
        )
        system_email = os.getenv("SYSTEM_GMAIL_EMAIL", "davis@melting.live")

        access_token = await gmail_client.get_service_account_token(
            service_account_path=service_account_path,
            impersonate_email=system_email,
        )

        frontend_url = os.getenv("FRONTEND_URL", "https://melting.live")

        subject = "Your Gmail access has been approved"
        body = f"""Hi,

Your request for Gmail access in Melting has been approved.

You can now connect your Gmail account:
1. Go to Settings in Melting ({frontend_url}/settings)
2. Click "Connect Gmail" under Connectors
3. Complete the Google sign-in

Questions? Reply to this email.

— Davis
"""

        await gmail_client.send_email(
            access_token=access_token,
            to_email=to_email,
            subject=subject,
            body=body,
            from_email=system_email,
        )

        app_logger.info(f"Sent Gmail approval email to {to_email}")

    async def get_global_credits(self) -> dict:
        """Get global platform credit balance and spend info."""

        from melting.core.dao.platform_credits_dao import platform_credits_dao

        credits = await platform_credits_dao.get_balance()
        initial = credits["initial_balance_cents"]
        balance = credits["balance_cents"]
        spent = initial - balance if initial > 0 else 0
        percent_used = round(spent / initial * 100, 1) if initial > 0 else 0.0

        return {
            "balance_cents": balance,
            "initial_balance_cents": initial,
            "spent_cents": spent,
            "percent_used": percent_used,
            "updated_at": credits["updated_at"].isoformat() if credits["updated_at"] else None,
        }

    async def set_global_credits(self, balance_cents: int) -> dict:
        """Set global platform credit balance (admin top-up)."""
        from melting.core.dao.platform_credits_dao import platform_credits_dao

        result = await platform_credits_dao.set_balance(balance_cents)
        app_logger.info(f"Global platform credits set to {balance_cents} cents")
        return {
            "balance_cents": result["balance_cents"],
            "initial_balance_cents": result["initial_balance_cents"],
            "updated_at": result["updated_at"].isoformat() if result["updated_at"] else None,
        }

    async def get_agent_spend_summary(self) -> list:
        """Get per-user agent spend summary."""
        return await admin_dao.get_agent_spend_summary()

    async def get_user_agent_spend(self, user_id: str) -> dict:
        """Get per-day and per-run breakdown for a single user."""
        from melting.core.dao.agent_runs_dao import agent_runs_dao

        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException(f"User {user_id} not found")

        spend = await agent_runs_dao.get_spend_for_user(user_id)
        spend["email"] = user.email
        spend["credit_balance_cents"] = user.credit_balance_cents
        return spend

    async def set_user_credit_balance(self, user_id: str, balance_cents: int, admin_user_id: str) -> dict:
        """Set a user's credit balance to a specific amount."""
        if user_id == admin_user_id:
            raise ValidationException("Cannot adjust your own credits")

        user = await users_dao.get_by_id(user_id)
        if not user:
            raise ResourceNotFoundException(f"User {user_id} not found")

        new_balance = await users_dao.set_credit_balance(user_id, balance_cents)
        app_logger.info(
            f"Admin {admin_user_id} set credits for {user_id} to {balance_cents} cents "
            f"(was {user.credit_balance_cents})"
        )
        return {"user_id": user_id, "credit_balance_cents": new_balance}


admin_manager = AdminManager()
