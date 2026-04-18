"""Tests for Interview API routes."""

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


class TestScheduleInterview:

    @pytest.mark.asyncio
    async def test_schedule_interview(self, client, test_user, test_company, test_job):
        from melting.core.dao.job_tracking_dao import job_tracking_dao
        await job_tracking_dao.track_job(test_user.id, test_job.id, status="interviewing")

        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        response = await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "job_id": test_job.id,
                "scheduled_at": scheduled,
                "interview_type": "technical",
                "duration_minutes": 90,
                "location": "https://zoom.us/j/123",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["interview_type"] == "technical"
        assert data["data"]["duration_minutes"] == 90

    @pytest.mark.asyncio
    async def test_schedule_invalid_type(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        response = await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "scheduled_at": scheduled,
                "interview_type": "invalid",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.post(
            "/api/tracking/interviews",
            json={"company_id": "x", "scheduled_at": "2026-01-01T00:00:00Z", "interview_type": "technical"},
        )
        assert response.status_code == 401


class TestGetInterview:

    @pytest.mark.asyncio
    async def test_get_interview(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        create_resp = await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "scheduled_at": scheduled,
                "interview_type": "phone_screen",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        interview_id = create_resp.json()["data"]["id"]

        response = await client.get(
            f"/api/tracking/interviews/{interview_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["data"]["id"] == interview_id

    @pytest.mark.asyncio
    async def test_get_not_found(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        response = await client.get(
            "/api/tracking/interviews/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 404


class TestCompleteInterview:

    @pytest.mark.asyncio
    async def test_complete(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        create_resp = await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "scheduled_at": scheduled,
                "interview_type": "technical",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        interview_id = create_resp.json()["data"]["id"]

        response = await client.post(
            f"/api/tracking/interviews/{interview_id}/complete",
            json={"outcome": "passed", "notes": "Great discussion"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["data"]["status"] == "completed"
        assert response.json()["data"]["outcome"] == "passed"


class TestCancelInterview:

    @pytest.mark.asyncio
    async def test_cancel(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        create_resp = await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "scheduled_at": scheduled,
                "interview_type": "technical",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        interview_id = create_resp.json()["data"]["id"]

        response = await client.post(
            f"/api/tracking/interviews/{interview_id}/cancel",
            json={"reason": "Company cancelled"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["data"]["status"] == "cancelled"


class TestUpcomingInterviews:

    @pytest.mark.asyncio
    async def test_upcoming(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "scheduled_at": scheduled,
                "interview_type": "technical",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        response = await client.get(
            "/api/tracking/interviews/upcoming?days=7",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert len(data) >= 1


class TestUpdateInterview:

    @pytest.mark.asyncio
    async def test_update(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        create_resp = await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "scheduled_at": scheduled,
                "interview_type": "technical",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        interview_id = create_resp.json()["data"]["id"]

        new_time = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
        response = await client.patch(
            f"/api/tracking/interviews/{interview_id}",
            json={"scheduled_at": new_time, "prep_notes": "Review algorithms"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["data"]["prep_notes"] == "Review algorithms"


class TestUpdateNotes:

    @pytest.mark.asyncio
    async def test_update_notes(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)
        scheduled = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

        create_resp = await client.post(
            "/api/tracking/interviews",
            json={
                "company_id": test_company.id,
                "scheduled_at": scheduled,
                "interview_type": "technical",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        interview_id = create_resp.json()["data"]["id"]

        response = await client.patch(
            f"/api/tracking/interviews/{interview_id}/notes",
            json={"prep_notes": "Study system design", "notes": "Went well"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["prep_notes"] == "Study system design"
        assert data["notes"] == "Went well"
