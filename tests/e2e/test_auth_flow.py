"""E2E tests for authentication - NO decorators needed"""


async def test_health_endpoint(http_client):
    """Test health endpoint"""
    response = await http_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "melting-io"


async def test_registration_flow(http_client, clean_database):
    """Test user registration"""
    response = await http_client.post(
        "/api/auth/register",
        json={
            "username": "newuser",
            "email": "new@example.com",
            "password": "testpass123"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["username"] == "newuser"


async def test_login_flow(http_client, test_user):
    """Test user login"""
    response = await http_client.post(
        "/api/auth/login",
        json={
            "username": "testuser",
            "password": "testpass123"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "token" in data["data"]


async def test_protected_endpoint(authenticated_client):
    """Test protected endpoint access"""
    response = await authenticated_client.get("/api/auth/me")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["username"] == "testuser"


async def test_protected_endpoint_without_token(http_client):
    """Test accessing protected endpoint without token fails"""
    response = await http_client.get("/api/auth/me")
    assert response.status_code == 401
