"""Tests for Contact Tracking API routes."""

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


class TestTrackContact:

    @pytest.mark.asyncio
    async def test_track_contact(self, client, test_user, test_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/tracking/contacts",
            json={
                "contact_id": test_contact.id,
                "notes": "Met at conference",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["contact_id"] == test_contact.id

    @pytest.mark.asyncio
    async def test_track_contact_without_notes(self, client, test_user, test_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/tracking/contacts",
            json={"contact_id": test_contact.id},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_track_contact_requires_auth(self, client, test_contact):
        response = await client.post(
            "/api/tracking/contacts",
            json={"contact_id": test_contact.id},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_track_contact_invalid_contact_id(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/tracking/contacts",
            json={"contact_id": "00000000-0000-0000-0000-000000000000"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404


class TestUntrackContact:

    @pytest.mark.asyncio
    async def test_untrack_contact(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            f"/api/tracking/contacts/{tracked_contact.contact_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_untrack_requires_auth(self, client, test_contact):
        response = await client.delete(f"/api/tracking/contacts/{test_contact.id}")
        assert response.status_code == 401


class TestGetTrackedContacts:

    @pytest.mark.asyncio
    async def test_get_tracked_contacts(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/contacts",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "contacts" in data["data"]
        assert len(data["data"]["contacts"]) >= 1

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_with_temperature_filter(
        self, client, test_user, tracked_contact
    ):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/contacts?temperature=cold",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_tracked_contacts_requires_auth(self, client):
        response = await client.get("/api/tracking/contacts")
        assert response.status_code == 401


class TestGetTrackedContact:

    @pytest.mark.asyncio
    async def test_get_tracked_contact(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/tracking/contacts/{tracked_contact.contact_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        # Model uses "id" not "contact_id"
        assert data["data"]["id"] == tracked_contact.contact_id

    @pytest.mark.asyncio
    async def test_get_tracked_contact_not_found(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/contacts/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_tracked_contact_requires_auth(self, client, tracked_contact):
        response = await client.get(
            f"/api/tracking/contacts/{tracked_contact.contact_id}"
        )
        assert response.status_code == 401


class TestUpdateTracking:

    @pytest.mark.asyncio
    async def test_update_tracking_notes(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/tracking/contacts/{tracked_contact.contact_id}",
            json={"notes": "Updated notes"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_update_tracking_starred(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/tracking/contacts/{tracked_contact.contact_id}",
            json={"is_starred": True},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_update_tracking_requires_auth(self, client, tracked_contact):
        response = await client.patch(
            f"/api/tracking/contacts/{tracked_contact.contact_id}",
            json={"notes": "Some notes"},
        )
        assert response.status_code == 401


class TestSetTemperature:

    @pytest.mark.asyncio
    async def test_set_temperature(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/temperature",
            json={"temperature": "warm"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_set_temperature_invalid(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/temperature",
            json={"temperature": "invalid_temp"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_set_temperature_requires_auth(self, client, tracked_contact):
        response = await client.post(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/temperature",
            json={"temperature": "warm"},
        )
        assert response.status_code == 401


class TestGetTimeline:

    @pytest.mark.asyncio
    async def test_get_timeline(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/timeline",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_timeline_requires_auth(self, client, tracked_contact):
        response = await client.get(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/timeline"
        )
        assert response.status_code == 401


class TestLogActivity:

    @pytest.mark.asyncio
    async def test_log_activity(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/activity",
            json={
                "activity_type": "note",
                "title": "Had a call",
                "notes": "Discussed opportunities",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_log_activity_requires_auth(self, client, tracked_contact):
        response = await client.post(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/activity",
            json={"activity_type": "note", "title": "Test"},
        )
        assert response.status_code == 401


class TestMarkResponded:

    @pytest.mark.asyncio
    async def test_mark_responded(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/responded",
            json={"temperature": "warm"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_mark_responded_requires_auth(self, client, tracked_contact):
        response = await client.post(
            f"/api/tracking/contacts/{tracked_contact.contact_id}/responded",
            json={"temperature": "warm"},
        )
        assert response.status_code == 401


class TestGetPendingDrafts:

    @pytest.mark.asyncio
    async def test_get_pending_drafts(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/contacts/drafts",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_pending_drafts_requires_auth(self, client):
        response = await client.get("/api/tracking/contacts/drafts")
        assert response.status_code == 401


class TestGetRecentActivities:

    @pytest.mark.asyncio
    async def test_get_recent_activities(self, client, test_user, tracked_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/contacts/activities",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_recent_activities_requires_auth(self, client):
        response = await client.get("/api/tracking/contacts/activities")
        assert response.status_code == 401
