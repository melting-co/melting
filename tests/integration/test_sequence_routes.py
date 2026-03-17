"""Tests for Sequence API routes."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest

from melting.core.auth.auth_config import get_jwt_secret


def _make_jwt(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "is_admin": False,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm="HS256")


class TestGetSequenceForCompany:

    @pytest.mark.asyncio
    async def test_get_sequence_for_company(self, client, test_user, test_sequence):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/sequences/company/{test_sequence.company_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == test_sequence.id

    @pytest.mark.asyncio
    async def test_get_sequence_for_company_not_found(
        self, client, test_user, test_company
    ):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/sequences/company/{test_company.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"] is None

    @pytest.mark.asyncio
    async def test_get_sequence_for_company_requires_auth(self, client, test_sequence):
        response = await client.get(
            f"/api/sequences/company/{test_sequence.company_id}"
        )
        assert response.status_code == 401


class TestCreateSequenceForCompany:

    @pytest.mark.asyncio
    async def test_create_sequence_for_company(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/sequences/company/{test_company.id}",
            json={
                "name": "New Outreach Sequence",
                "steps": [
                    {"step_number": 1, "delay_days": 0, "description": "Initial"},
                    {"step_number": 2, "delay_days": 3, "description": "Follow-up"},
                ],
                "status": "draft",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["name"] == "New Outreach Sequence"
        assert len(data["data"]["steps"]) == 2

    @pytest.mark.asyncio
    async def test_create_sequence_requires_auth(self, client, test_company):
        response = await client.post(
            f"/api/sequences/company/{test_company.id}",
            json={
                "name": "Test",
                "steps": [{"step_number": 1, "delay_days": 0}],
            },
        )
        assert response.status_code == 401


class TestGetSequenceById:

    @pytest.mark.asyncio
    async def test_get_sequence_by_id(self, client, test_user, test_sequence):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/sequences/{test_sequence.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == test_sequence.id

    @pytest.mark.asyncio
    async def test_get_sequence_by_id_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/sequences/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        # Sequence endpoint returns 200 with None data when not found
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"] is None

    @pytest.mark.asyncio
    async def test_get_sequence_by_id_requires_auth(self, client, test_sequence):
        response = await client.get(f"/api/sequences/{test_sequence.id}")
        assert response.status_code == 401


class TestUpdateSequence:

    @pytest.mark.asyncio
    async def test_update_sequence_name(self, client, test_user, test_sequence):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/sequences/{test_sequence.id}",
            json={"name": "Updated Sequence Name"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["name"] == "Updated Sequence Name"

    @pytest.mark.asyncio
    async def test_update_sequence_status(self, client, test_user, test_sequence):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/sequences/{test_sequence.id}",
            json={"status": "active"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["status"] == "active"

    @pytest.mark.asyncio
    async def test_update_sequence_steps(self, client, test_user, test_sequence):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/sequences/{test_sequence.id}",
            json={
                "steps": [
                    {"step_number": 1, "delay_days": 0, "description": "New step 1"},
                    {"step_number": 2, "delay_days": 5, "description": "New step 2"},
                ]
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert len(data["data"]["steps"]) == 2

    @pytest.mark.asyncio
    async def test_update_sequence_requires_auth(self, client, test_sequence):
        response = await client.patch(
            f"/api/sequences/{test_sequence.id}",
            json={"name": "Updated"},
        )
        assert response.status_code == 401


class TestDeleteSequence:

    @pytest.mark.asyncio
    async def test_delete_sequence(self, client, test_user, test_sequence):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            f"/api/sequences/{test_sequence.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_delete_sequence_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            "/api/sequences/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "not found" in data["message"].lower()

    @pytest.mark.asyncio
    async def test_delete_sequence_requires_auth(self, client, test_sequence):
        response = await client.delete(f"/api/sequences/{test_sequence.id}")
        assert response.status_code == 401


class TestResetStepTemplate:

    @pytest.mark.asyncio
    async def test_reset_step_template(
        self, client, test_user, test_sequence_with_template
    ):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            f"/api/sequences/{test_sequence_with_template.id}/steps/1/template",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_reset_step_template_requires_auth(
        self, client, test_sequence_with_template
    ):
        response = await client.delete(
            f"/api/sequences/{test_sequence_with_template.id}/steps/1/template"
        )
        assert response.status_code == 401


class TestGetEnrolledContacts:

    @pytest.mark.asyncio
    async def test_get_enrolled_contacts(self, client, test_user, test_sequence):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/sequences/{test_sequence.id}/enrollments",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_get_enrolled_contacts_requires_auth(self, client, test_sequence):
        response = await client.get(f"/api/sequences/{test_sequence.id}/enrollments")
        assert response.status_code == 401
