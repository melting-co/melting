"""
Tests for GET /api/admin/credits/apollo endpoint.

Tests cover:
- Admin user gets 200 with correct response shape
- Non-admin user gets 403
- Unauthenticated request gets 401
"""

import os
import jwt
import pytest
from datetime import datetime, timezone, timedelta

from melting.core.auth.auth_config import get_jwt_secret


@pytest.fixture(autouse=True)
def set_apollo_credits_env():
    prev = os.environ.get("APOLLO_MONTHLY_CREDITS")
    os.environ["APOLLO_MONTHLY_CREDITS"] = "5040"
    yield
    if prev is None:
        del os.environ["APOLLO_MONTHLY_CREDITS"]
    else:
        os.environ["APOLLO_MONTHLY_CREDITS"] = prev


def _make_jwt(user_id: str, email: str, is_admin: bool) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "is_admin": is_admin,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm="HS256")


class TestGetApolloCreditsRoute:

    @pytest.mark.asyncio
    async def test_admin_gets_200(self, client, test_user):
        """Admin user receives credit stats."""
        token = _make_jwt(test_user.id, test_user.email, is_admin=True)
        response = await client.get(
            "/api/admin/credits/apollo",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "credits_used" in data["data"]
        assert "credits_limit" in data["data"]
        assert "credits_remaining" in data["data"]
        assert "percent_used" in data["data"]
        assert "period" in data["data"]
        assert "by_operation" in data["data"]
        assert "by_user" in data["data"]

    @pytest.mark.asyncio
    async def test_non_admin_gets_403(self, client, second_user):
        """Non-admin user is rejected."""
        token = _make_jwt(second_user.id, second_user.email, is_admin=False)
        response = await client.get(
            "/api/admin/credits/apollo",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_unauthenticated_gets_401(self, client):
        """Request without auth token is rejected."""
        response = await client.get("/api/admin/credits/apollo")

        assert response.status_code == 401
