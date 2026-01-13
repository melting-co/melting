"""
Tests for admin_manager.py - V2

Tests cover:
- Application management (create, list, get, update status, approve, reject)
- User management (list, get details, update, reset password, delete)
- Platform stats

V2 Changes:
- Email-only auth (no username)
"""

import pytest
from unittest.mock import AsyncMock, patch

from melting_v2.core.exceptions import ResourceNotFoundException, ValidationException


# =============================================================================
# APPLICATION MANAGEMENT TESTS
# =============================================================================


class TestApplicationCreate:
    """Tests for creating applications."""

    @pytest.mark.asyncio
    async def test_create_application(self, clean_database):
        """Create new onboarding application."""
        from melting_v2.core.admin_manager import admin_manager

        result = await admin_manager.create_application(
            email="applicant@example.com",
            name="John Applicant",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="unemployed",
            linkedin_url="https://linkedin.com/in/johnapplicant",
            referral_source="friend",
        )

        assert result["email"] == "applicant@example.com"
        assert result["name"] == "John Applicant"
        assert result["status"] == "pending"

    @pytest.mark.asyncio
    async def test_create_application_duplicate_email(self, clean_database):
        """Create application with existing email raises ValidationException."""
        from melting_v2.core.admin_manager import admin_manager

        # Create first application
        await admin_manager.create_application(
            email="duplicate@example.com",
            name="First Applicant",
            job_search_stage="actively_interviewing",
            urgency="within_3_months",
            current_status="employed",
        )

        # Try to create second with same email
        with pytest.raises(ValidationException) as exc_info:
            await admin_manager.create_application(
                email="duplicate@example.com",
                name="Second Applicant",
                job_search_stage="casually_looking",
                urgency="just_exploring",
                current_status="employed",
            )

        assert "already exists" in str(exc_info.value).lower()


class TestApplicationGet:
    """Tests for getting applications."""

    @pytest.mark.asyncio
    async def test_get_application(self, clean_database):
        """Get application by ID."""
        from melting_v2.core.admin_manager import admin_manager

        created = await admin_manager.create_application(
            email="get@example.com",
            name="Get Test",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="unemployed",
        )

        result = await admin_manager.get_application(created["id"])

        assert result["id"] == created["id"]
        assert result["email"] == "get@example.com"

    @pytest.mark.asyncio
    async def test_get_application_not_found(self, clean_database):
        """Get non-existent application raises ResourceNotFoundException."""
        from melting_v2.core.admin_manager import admin_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await admin_manager.get_application(str(uuid.uuid4()))


class TestApplicationList:
    """Tests for listing applications."""

    @pytest.mark.asyncio
    async def test_list_applications(self, clean_database):
        """List all applications."""
        from melting_v2.core.admin_manager import admin_manager

        # Create some applications
        await admin_manager.create_application(
            email="list1@example.com",
            name="List Test 1",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="unemployed",
        )
        await admin_manager.create_application(
            email="list2@example.com",
            name="List Test 2",
            job_search_stage="casually_looking",
            urgency="within_3_months",
            current_status="employed",
        )

        results = await admin_manager.list_applications()

        assert len(results) >= 2

    @pytest.mark.asyncio
    async def test_list_applications_by_status(self, clean_database):
        """List applications filtered by status."""
        from melting_v2.core.admin_manager import admin_manager

        await admin_manager.create_application(
            email="pending@example.com",
            name="Pending App",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="unemployed",
        )

        results = await admin_manager.list_applications(status="pending")

        assert len(results) >= 1
        assert all(a["status"] == "pending" for a in results)


class TestApplicationUpdate:
    """Tests for updating applications."""

    @pytest.mark.asyncio
    async def test_update_application_status(self, clean_database, test_user):
        """Update application status."""
        from melting_v2.core.admin_manager import admin_manager

        created = await admin_manager.create_application(
            email="update@example.com",
            name="Update Test",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="unemployed",
        )

        result = await admin_manager.update_application(
            application_id=created["id"],
            admin_user_id=test_user.id,
            status="approved",
            admin_notes="Looks good!",
        )

        assert result["status"] == "approved"
        assert result["admin_notes"] == "Looks good!"
        assert result["reviewed_by"] == test_user.id

    @pytest.mark.asyncio
    async def test_approve_application(self, clean_database, test_user):
        """Approve application and create user account."""
        from melting_v2.core.admin_manager import admin_manager

        created = await admin_manager.create_application(
            email="approve@example.com",
            name="Approve Test",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="unemployed",
        )

        result = await admin_manager.approve_application(
            application_id=created["id"],
            admin_user_id=test_user.id,
        )

        assert result["status"] == "approved"
        assert "temporary_password" in result
        assert result["user_created"] is True

    @pytest.mark.asyncio
    async def test_reject_application(self, clean_database, test_user):
        """Reject application."""
        from melting_v2.core.admin_manager import admin_manager

        created = await admin_manager.create_application(
            email="reject@example.com",
            name="Reject Test",
            job_search_stage="actively_interviewing",
            urgency="asap",
            current_status="unemployed",
        )

        result = await admin_manager.reject_application(
            application_id=created["id"],
            admin_user_id=test_user.id,
            reason="Not a good fit",
        )

        assert result["status"] == "rejected"
        assert "Not a good fit" in result["admin_notes"]


# =============================================================================
# USER MANAGEMENT TESTS
# =============================================================================


class TestUserList:
    """Tests for listing users."""

    @pytest.mark.asyncio
    async def test_get_all_users(self, test_user):
        """Get all users."""
        from melting_v2.core.admin_manager import admin_manager

        results = await admin_manager.get_all_users()

        assert len(results) >= 1
        assert any(u["id"] == test_user.id for u in results)


class TestUserDetails:
    """Tests for getting user details."""

    @pytest.mark.asyncio
    async def test_get_user_details(self, test_user):
        """Get detailed user info."""
        from melting_v2.core.admin_manager import admin_manager

        result = await admin_manager.get_user_details(test_user.id)

        assert result["id"] == test_user.id
        assert result["email"] == test_user.email
        assert "is_active" in result
        assert "is_admin" in result
        assert "created_at" in result

    @pytest.mark.asyncio
    async def test_get_user_details_not_found(self, clean_database):
        """Get non-existent user raises ResourceNotFoundException."""
        from melting_v2.core.admin_manager import admin_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await admin_manager.get_user_details(str(uuid.uuid4()))


class TestUserUpdate:
    """Tests for updating users."""

    @pytest.mark.asyncio
    async def test_update_user_active_status(self, test_user, second_user):
        """Update user active status."""
        from melting_v2.core.admin_manager import admin_manager

        result = await admin_manager.update_user(
            user_id=second_user.id,
            admin_user_id=test_user.id,
            data={"is_active": False},
        )

        assert result["is_active"] is False

    @pytest.mark.asyncio
    async def test_update_user_cannot_demote_self(self, test_user):
        """Admin cannot remove their own admin access."""
        from melting_v2.core.admin_manager import admin_manager

        with pytest.raises(ValidationException) as exc_info:
            await admin_manager.update_user(
                user_id=test_user.id,
                admin_user_id=test_user.id,
                data={"is_admin": False},
            )

        assert "own admin access" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_update_user_not_found(self, test_user, clean_database):
        """Update non-existent user raises ResourceNotFoundException."""
        from melting_v2.core.admin_manager import admin_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await admin_manager.update_user(
                user_id=str(uuid.uuid4()),
                admin_user_id=test_user.id,
                data={"is_active": False},
            )


class TestPasswordReset:
    """Tests for password reset."""

    @pytest.mark.asyncio
    async def test_reset_user_password(self, test_user, second_user):
        """Reset user password."""
        from melting_v2.core.admin_manager import admin_manager

        result = await admin_manager.reset_user_password(
            user_id=second_user.id,
            admin_user_id=test_user.id,
        )

        assert "temporary_password" in result
        assert len(result["temporary_password"]) >= 12

    @pytest.mark.asyncio
    async def test_reset_password_not_found(self, test_user, clean_database):
        """Reset password for non-existent user raises ResourceNotFoundException."""
        from melting_v2.core.admin_manager import admin_manager
        import uuid

        with pytest.raises(ResourceNotFoundException):
            await admin_manager.reset_user_password(
                user_id=str(uuid.uuid4()),
                admin_user_id=test_user.id,
            )


class TestUserDelete:
    """Tests for deleting users."""

    @pytest.mark.asyncio
    async def test_delete_user(self, test_user, second_user):
        """Delete user."""
        from melting_v2.core.admin_manager import admin_manager

        result = await admin_manager.delete_user(
            user_id=second_user.id,
            admin_user_id=test_user.id,
        )

        assert "deleted" in result["message"].lower()

    @pytest.mark.asyncio
    async def test_delete_self_not_allowed(self, test_user):
        """Cannot delete own account."""
        from melting_v2.core.admin_manager import admin_manager

        with pytest.raises(ValidationException) as exc_info:
            await admin_manager.delete_user(
                user_id=test_user.id,
                admin_user_id=test_user.id,
            )

        assert "own account" in str(exc_info.value).lower()


# =============================================================================
# PLATFORM STATS TESTS
# =============================================================================


class TestPlatformStats:
    """Tests for platform statistics."""

    @pytest.mark.asyncio
    async def test_get_platform_stats(self, test_user, test_company, test_job):
        """Get platform-wide statistics."""
        from melting_v2.core.admin_manager import admin_manager

        result = await admin_manager.get_platform_stats()

        assert "total_users" in result
        assert "total_companies" in result
        assert "total_active_jobs" in result
        assert result["total_users"] >= 1
        assert result["total_companies"] >= 1

    @pytest.mark.asyncio
    async def test_get_sourcing_stats(self, test_company, test_job, test_contact):
        """Get sourcing pipeline metrics."""
        from melting_v2.core.admin_manager import admin_manager

        result = await admin_manager.get_sourcing_stats(days=30)

        assert "companies_discovered" in result
        assert "jobs_discovered" in result
        assert "contacts_discovered" in result
