"""E2E tests for admin authentication"""
import os
import pytest
import httpx
from .test_helpers import unique_name, unique_email


@pytest.fixture
async def non_admin_user_credentials(http_client):
    """
    Create a non-admin user via HTTP API for testing admin access denial.
    Returns credentials (not the user object from database).
    """
    username = unique_name("nonadmin")
    email = unique_email("nonadmin")
    password = "NonAdminPass123!"

    # Register via HTTP API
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


@pytest.fixture
async def non_admin_client(non_admin_user_credentials, http_client):
    """
    Authenticated HTTP client for a non-admin user.
    """
    base_url = os.getenv("TEST_BASE_URL", "http://localhost:8001")

    response = await http_client.post(
        "/api/auth/login",
        json={
            "username": non_admin_user_credentials["username"],
            "password": non_admin_user_credentials["password"]
        }
    )
    assert response.status_code == 200, f"Login failed: {response.json()}"
    token = response.json()["data"]["token"]

    async with httpx.AsyncClient(
        base_url=base_url,
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx.Timeout(30.0)
    ) as client:
        yield client


async def test_admin_route_requires_authentication(http_client):
    """Test that admin routes require authentication"""
    response = await http_client.get("/api/admin/users")
    assert response.status_code == 401


async def test_admin_route_requires_admin_role(non_admin_client):
    """Test that admin routes require admin role (not just authentication)"""
    response = await non_admin_client.get("/api/admin/users")
    assert response.status_code == 403
    data = response.json()
    assert "Admin access required" in data["detail"]


async def test_me_endpoint_includes_is_admin_field(non_admin_client):
    """Test that /api/auth/me includes is_admin field"""
    response = await non_admin_client.get("/api/auth/me")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    # is_admin should be present in response (False for non-admin user)
    assert "is_admin" in data["data"]
    assert data["data"]["is_admin"] is False


async def test_non_admin_cannot_access_user_details(non_admin_client, non_admin_user_credentials):
    """Test that non-admin cannot access user details endpoint"""
    # Use a valid UUID format
    response = await non_admin_client.get(f"/api/admin/users/{non_admin_user_credentials['id']}")
    assert response.status_code == 403


async def test_non_admin_cannot_update_users(non_admin_client, non_admin_user_credentials):
    """Test that non-admin cannot update users"""
    response = await non_admin_client.put(
        f"/api/admin/users/{non_admin_user_credentials['id']}",
        json={"is_active": False}
    )
    assert response.status_code == 403


async def test_non_admin_cannot_delete_users(non_admin_client, non_admin_user_credentials):
    """Test that non-admin cannot delete users"""
    response = await non_admin_client.delete(f"/api/admin/users/{non_admin_user_credentials['id']}")
    assert response.status_code == 403


async def test_non_admin_cannot_reset_passwords(non_admin_client, non_admin_user_credentials):
    """Test that non-admin cannot reset passwords"""
    response = await non_admin_client.post(
        f"/api/admin/users/{non_admin_user_credentials['id']}/reset-password"
    )
    assert response.status_code == 403
