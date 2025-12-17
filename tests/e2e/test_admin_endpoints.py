"""E2E tests for admin endpoints

These tests require the testuser to have is_admin=true in the test database.
The setup_test_database.sh script creates this user automatically.
"""
import os
import pytest
import httpx
from .test_helpers import unique_name, unique_email


@pytest.fixture
async def target_user_credentials(http_client):
    """
    Create a target user for admin operations (not an admin) via HTTP API.
    """
    username = unique_name("targetuser")
    email = unique_email("target")
    password = "TargetPass123!"

    response = await http_client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": password
        }
    )
    assert response.status_code == 200, f"Registration failed: {response.json()}"
    user_data = response.json()["data"]

    return {
        "id": user_data["user_id"],
        "username": username,
        "email": email,
        "password": password
    }


# ============================================
# LIST USERS TESTS
# ============================================


async def test_admin_can_list_users(authenticated_client, test_user):
    """Test that admin can list all users.

    Uses authenticated_client which logs in as testuser.
    testuser must have is_admin=true in the test database.
    """
    response = await authenticated_client.get("/api/admin/users")
    assert response.status_code == 200, f"Failed with: {response.json()}"
    data = response.json()
    assert data["status"] == "success"
    assert "users" in data["data"]
    assert "total" in data["data"]
    assert isinstance(data["data"]["users"], list)
    assert data["data"]["total"] >= 1  # At least the admin user


async def test_list_users_returns_safe_fields(authenticated_client, test_user):
    """Test that user list doesn't include sensitive fields"""
    response = await authenticated_client.get("/api/admin/users")
    assert response.status_code == 200, f"Failed with: {response.json()}"
    data = response.json()

    for user in data["data"]["users"]:
        # Should have these fields
        assert "id" in user
        assert "username" in user
        assert "email" in user
        assert "is_admin" in user
        assert "is_active" in user
        # Should NOT have password hash
        assert "password_hash" not in user


# ============================================
# GET USER DETAILS TESTS
# ============================================


async def test_admin_can_get_user_details(authenticated_client, test_user, target_user_credentials):
    """Test that admin can get detailed user info"""
    response = await authenticated_client.get(f"/api/admin/users/{target_user_credentials['id']}")
    assert response.status_code == 200, f"Failed with: {response.json()}"
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["id"] == target_user_credentials["id"]
    assert data["data"]["username"] == target_user_credentials["username"]
    assert data["data"]["email"] == target_user_credentials["email"]


async def test_get_user_details_not_found(authenticated_client, test_user):
    """Test getting details for non-existent user"""
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    response = await authenticated_client.get(f"/api/admin/users/{fake_uuid}")
    assert response.status_code == 404


# ============================================
# UPDATE USER TESTS
# ============================================


async def test_admin_can_deactivate_user(authenticated_client, test_user, target_user_credentials):
    """Test that admin can deactivate a user"""
    response = await authenticated_client.put(
        f"/api/admin/users/{target_user_credentials['id']}",
        json={"is_active": False}
    )
    assert response.status_code == 200, f"Failed with: {response.json()}"
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["is_active"] is False


async def test_admin_can_promote_user_to_admin(authenticated_client, test_user, target_user_credentials):
    """Test that admin can promote another user to admin"""
    response = await authenticated_client.put(
        f"/api/admin/users/{target_user_credentials['id']}",
        json={"is_admin": True}
    )
    assert response.status_code == 200, f"Failed with: {response.json()}"
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["is_admin"] is True


async def test_admin_cannot_demote_self(authenticated_client, test_user):
    """Test that admin cannot remove their own admin access"""
    # test_user.id is a string (UUID converted to string by the model)
    user_id = str(test_user.id)
    response = await authenticated_client.put(
        f"/api/admin/users/{user_id}",
        json={"is_admin": False}
    )
    data = response.json()
    assert response.status_code == 400, f"Expected 400, got {response.status_code}: {data}"
    # @handle_exceptions returns {"status": "failed", "error": "...", "message": "..."}
    assert data["status"] == "failed"
    assert "Cannot remove your own admin access" in data["message"]


async def test_update_user_not_found(authenticated_client, test_user):
    """Test updating non-existent user"""
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    response = await authenticated_client.put(
        f"/api/admin/users/{fake_uuid}",
        json={"is_active": False}
    )
    assert response.status_code == 404


# ============================================
# DELETE USER TESTS
# ============================================


async def test_admin_can_delete_user(authenticated_client, test_user, http_client):
    """Test that admin can delete a user"""
    # Create a user specifically to delete via HTTP API
    username = unique_name("deleteuser")
    email = unique_email("delete")

    response = await http_client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "DeletePass123!"
        }
    )
    assert response.status_code == 200, f"Failed to create user to delete: {response.json()}"
    user_id = response.json()["data"]["user_id"]

    # Delete the user
    response = await authenticated_client.delete(f"/api/admin/users/{user_id}")
    assert response.status_code == 200, f"Failed with: {response.json()}"
    data = response.json()
    assert data["status"] == "success"
    assert username in data["message"]


async def test_admin_cannot_delete_self(authenticated_client, test_user):
    """Test that admin cannot delete themselves"""
    user_id = str(test_user.id)
    response = await authenticated_client.delete(f"/api/admin/users/{user_id}")
    assert response.status_code == 400
    data = response.json()
    # @handle_exceptions returns {"status": "failed", "error": "...", "message": "..."}
    assert data["status"] == "failed"
    assert "Cannot delete your own account" in data["message"]


async def test_delete_user_not_found(authenticated_client, test_user):
    """Test deleting non-existent user"""
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    response = await authenticated_client.delete(f"/api/admin/users/{fake_uuid}")
    assert response.status_code == 404


# ============================================
# RESET PASSWORD TESTS
# ============================================


async def test_admin_can_reset_user_password(authenticated_client, test_user, target_user_credentials, http_client):
    """Test that admin can reset a user's password"""
    response = await authenticated_client.post(
        f"/api/admin/users/{target_user_credentials['id']}/reset-password"
    )
    assert response.status_code == 200, f"Failed with: {response.json()}"
    data = response.json()
    assert data["status"] == "success"
    assert "temporary_password" in data["data"]
    temp_password = data["data"]["temporary_password"]

    # Verify the new password works
    login_response = await http_client.post(
        "/api/auth/login",
        json={
            "username": target_user_credentials["username"],
            "password": temp_password
        }
    )
    assert login_response.status_code == 200


async def test_reset_password_user_not_found(authenticated_client, test_user):
    """Test resetting password for non-existent user"""
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    response = await authenticated_client.post(
        f"/api/admin/users/{fake_uuid}/reset-password"
    )
    assert response.status_code == 404
