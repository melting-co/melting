"""Tests for the Skills API routes."""

import io
import zipfile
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


class TestListSkills:
    """Tests for GET /api/skills."""

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.get("/api/skills")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_returns_skills_list(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        response = await client.get(
            "/api/skills",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

        skills = data["data"]["skills"]
        names = {s["name"] for s in skills}
        assert "melting-apply" in names
        assert "melting-outreach" in names
        assert "melting-discover" in names

    @pytest.mark.asyncio
    async def test_skills_have_required_fields(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        response = await client.get(
            "/api/skills",
            headers={"Authorization": f"Bearer {token}"},
        )
        skills = response.json()["data"]["skills"]

        for skill in skills:
            assert "name" in skill
            assert "description" in skill
            assert "has_references" in skill

    @pytest.mark.asyncio
    async def test_has_references_flag(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        response = await client.get(
            "/api/skills",
            headers={"Authorization": f"Bearer {token}"},
        )
        skills = response.json()["data"]["skills"]

        by_name = {s["name"]: s for s in skills}
        assert by_name["melting-apply"]["has_references"] is True
        assert by_name["melting-outreach"]["has_references"] is False


class TestDownloadSkills:
    """Tests for GET /api/skills/download."""

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.get("/api/skills/download")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_downloads_valid_zip(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        response = await client.get(
            "/api/skills/download",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.headers["content-type"] == "application/zip"
        assert "melting-skills.skill" in response.headers["content-disposition"]

        zf = zipfile.ZipFile(io.BytesIO(response.content))
        assert zf.testzip() is None

    @pytest.mark.asyncio
    async def test_zip_contains_all_skills(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        headers = {"Authorization": f"Bearer {token}"}

        list_resp = await client.get("/api/skills", headers=headers)
        skill_names = [s["name"] for s in list_resp.json()["data"]["skills"]]

        dl_resp = await client.get("/api/skills/download", headers=headers)
        zf = zipfile.ZipFile(io.BytesIO(dl_resp.content))
        zip_names = zf.namelist()

        for name in skill_names:
            assert f"{name}/SKILL.md" in zip_names

    @pytest.mark.asyncio
    async def test_zip_contains_references(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        dl_resp = await client.get(
            "/api/skills/download",
            headers={"Authorization": f"Bearer {token}"},
        )
        zf = zipfile.ZipFile(io.BytesIO(dl_resp.content))
        zip_names = zf.namelist()

        ref_files = [n for n in zip_names if "melting-apply/references/" in n]
        assert len(ref_files) >= 2
        assert any("form-filling-guide.md" in f for f in ref_files)
        assert any("resume-tailoring-guide.md" in f for f in ref_files)

    @pytest.mark.asyncio
    async def test_zip_structure(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        dl_resp = await client.get(
            "/api/skills/download",
            headers={"Authorization": f"Bearer {token}"},
        )
        zf = zipfile.ZipFile(io.BytesIO(dl_resp.content))

        for name in zf.namelist():
            assert not name.startswith("melting-skills/"), f"File {name} must not be under melting-skills/ wrapper"
