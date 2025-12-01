"""E2E tests for companies API endpoints"""
from .test_helpers import unique_name


async def test_get_nonexistent_company(authenticated_client):
    """Test getting non-existent company returns 404"""
    response = await authenticated_client.get(
        "/api/companies/00000000-0000-0000-0000-000000000000"
    )
    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"