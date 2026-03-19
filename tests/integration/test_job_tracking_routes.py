"""Tests for Job Tracking API routes."""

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


class TestTrackJob:

    @pytest.mark.asyncio
    async def test_track_job(self, client, test_user, test_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/tracking/jobs",
            json={
                "job_id": test_job.id,
                "notes": "Looks like a great opportunity",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["job_id"] == test_job.id
        assert data["data"]["status"] == "saved"

    @pytest.mark.asyncio
    async def test_track_job_without_notes(self, client, test_user, test_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/tracking/jobs",
            json={"job_id": test_job.id},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_track_job_requires_auth(self, client, test_job):
        response = await client.post(
            "/api/tracking/jobs",
            json={"job_id": test_job.id},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_track_job_invalid_job_id(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/tracking/jobs",
            json={"job_id": "00000000-0000-0000-0000-000000000000"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404


class TestUntrackJob:

    @pytest.mark.asyncio
    async def test_untrack_job(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            f"/api/tracking/jobs/{tracked_job.job_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_untrack_requires_auth(self, client, test_job):
        response = await client.delete(f"/api/tracking/jobs/{test_job.id}")
        assert response.status_code == 401


class TestGetTrackedJobs:

    @pytest.mark.asyncio
    async def test_get_tracked_jobs(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/jobs",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "jobs" in data["data"]
        assert len(data["data"]["jobs"]) >= 1

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_with_status_filter(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/jobs?status=saved",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        for job in data["data"]["jobs"]:
            assert job["status"] == "saved"

    @pytest.mark.asyncio
    async def test_get_tracked_jobs_requires_auth(self, client):
        response = await client.get("/api/tracking/jobs")
        assert response.status_code == 401


class TestUpdateStatus:

    @pytest.mark.asyncio
    async def test_update_status_to_applied(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/tracking/jobs/{tracked_job.job_id}/status",
            json={"status": "applied"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["status"] == "applied"

    @pytest.mark.asyncio
    async def test_update_status_invalid(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/tracking/jobs/{tracked_job.job_id}/status",
            json={"status": "invalid_status"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_update_status_not_found(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            "/api/tracking/jobs/00000000-0000-0000-0000-000000000000/status",
            json={"status": "applied"},
            headers={"Authorization": f"Bearer {token}"},
        )

        # Manager raises ValidationException for untracked job
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_update_status_requires_auth(self, client, tracked_job):
        response = await client.patch(
            f"/api/tracking/jobs/{tracked_job.job_id}/status",
            json={"status": "applied"},
        )
        assert response.status_code == 401


class TestGetTrackedJob:

    @pytest.mark.asyncio
    async def test_get_tracked_job(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/tracking/jobs/{tracked_job.job_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        # Model uses "id" not "job_id"
        assert data["data"]["id"] == tracked_job.job_id

    @pytest.mark.asyncio
    async def test_get_tracked_job_not_found(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/tracking/jobs/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        # Manager returns None for untracked job, which serializes to null
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"] is None

    @pytest.mark.asyncio
    async def test_get_tracked_job_requires_auth(self, client, tracked_job):
        response = await client.get(f"/api/tracking/jobs/{tracked_job.job_id}")
        assert response.status_code == 401


class TestUpdateNotes:

    @pytest.mark.asyncio
    async def test_update_notes(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/tracking/jobs/{tracked_job.job_id}/notes",
            json={"notes": "Updated notes for this job"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_update_notes_requires_auth(self, client, tracked_job):
        response = await client.patch(
            f"/api/tracking/jobs/{tracked_job.job_id}/notes",
            json={"notes": "Some notes"},
        )
        assert response.status_code == 401


class TestGetTimeline:

    @pytest.mark.asyncio
    async def test_get_timeline(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/tracking/jobs/{tracked_job.job_id}/timeline",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_timeline_requires_auth(self, client, tracked_job):
        response = await client.get(f"/api/tracking/jobs/{tracked_job.job_id}/timeline")
        assert response.status_code == 401


class TestRecordOffer:

    @pytest.mark.asyncio
    async def test_record_offer(self, client, test_user, tracked_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/tracking/jobs/{tracked_job.job_id}/offer",
            json={
                "salary": 150000,
                "equity": "0.5%",
                "bonus": 20000,
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_record_offer_requires_auth(self, client, tracked_job):
        response = await client.post(
            f"/api/tracking/jobs/{tracked_job.job_id}/offer",
            json={"salary": 100000},
        )
        assert response.status_code == 401
