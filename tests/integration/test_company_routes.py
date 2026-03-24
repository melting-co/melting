"""Tests for Company API routes."""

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


class TestSearchCompanies:

    @pytest.mark.asyncio
    async def test_search_companies(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies?q={test_company.name[:4]}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_search_companies_requires_query(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/companies",
            headers={"Authorization": f"Bearer {token}"},
        )

        # FastAPI validation error for missing required query param
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_search_companies_requires_auth(self, client):
        response = await client.get("/api/companies?q=test")
        assert response.status_code == 401


class TestCreateCompany:

    @pytest.mark.asyncio
    async def test_create_company_returns_existing(self, client, test_user, test_company):
        """Test that creating with existing domain returns the existing company."""
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/companies",
            json={"domain": test_company.domain},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == test_company.id

    @pytest.mark.asyncio
    async def test_create_company_requires_auth(self, client):
        response = await client.post(
            "/api/companies",
            json={"domain": "example.com"},
        )
        assert response.status_code == 401


class TestGetCompany:

    @pytest.mark.asyncio
    async def test_get_company(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/{test_company.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == test_company.id
        assert data["data"]["name"] == test_company.name

    @pytest.mark.asyncio
    async def test_get_company_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/companies/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_company_requires_auth(self, client, test_company):
        response = await client.get(f"/api/companies/{test_company.id}")
        assert response.status_code == 401


class TestUpdateCompanyCareerPage:

    @pytest.mark.asyncio
    async def test_update_career_page(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/companies/{test_company.id}/career-page",
            json={"career_page_url": f"https://{test_company.domain}/careers"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_update_career_page_requires_auth(self, client, test_company):
        response = await client.patch(
            f"/api/companies/{test_company.id}/career-page",
            json={"career_page_url": "https://example.com/careers"},
        )
        assert response.status_code == 401


class TestGetCompanyJobs:

    @pytest.mark.asyncio
    async def test_get_company_jobs(self, client, test_user, test_company, test_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/{test_company.id}/jobs",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)
        assert len(data["data"]) >= 1

    @pytest.mark.asyncio
    async def test_get_company_jobs_with_department_filter(
        self, client, test_user, test_company, test_job
    ):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/{test_company.id}/jobs?department=Engineering",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_company_jobs_requires_auth(self, client, test_company):
        response = await client.get(f"/api/companies/{test_company.id}/jobs")
        assert response.status_code == 401


class TestGetCompanyContacts:

    @pytest.mark.asyncio
    async def test_get_company_contacts(self, client, test_user, test_company, test_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/{test_company.id}/contacts",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)
        assert len(data["data"]) >= 1

    @pytest.mark.asyncio
    async def test_get_company_contacts_with_title_filter(
        self, client, test_user, test_company, test_contact
    ):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/{test_company.id}/contacts?title_filter=Engineering",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_company_contacts_requires_auth(self, client, test_company):
        response = await client.get(f"/api/companies/{test_company.id}/contacts")
        assert response.status_code == 401


class TestGetJob:

    @pytest.mark.asyncio
    async def test_get_job(self, client, test_user, test_job):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/jobs/{test_job.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == test_job.id
        assert "company" in data["data"]

    @pytest.mark.asyncio
    async def test_get_job_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/companies/jobs/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_job_requires_auth(self, client, test_job):
        response = await client.get(f"/api/companies/jobs/{test_job.id}")
        assert response.status_code == 401


class TestGetContact:

    @pytest.mark.asyncio
    async def test_get_contact(self, client, test_user, test_contact):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/contacts/{test_contact.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == test_contact.id

    @pytest.mark.asyncio
    async def test_get_contact_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/companies/contacts/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_contact_requires_auth(self, client, test_contact):
        response = await client.get(f"/api/companies/contacts/{test_contact.id}")
        assert response.status_code == 401


class TestGetCompanyNews:

    @pytest.mark.asyncio
    async def test_get_company_news(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/{test_company.id}/news",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        # News may be empty if not populated
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_get_company_news_requires_auth(self, client, test_company):
        response = await client.get(f"/api/companies/{test_company.id}/news")
        assert response.status_code == 401


class TestGetCompanyResearch:

    @pytest.mark.asyncio
    async def test_get_company_research(self, client, test_user, test_company):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/companies/{test_company.id}/research",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        # Research may be None if not generated
        # Just verify the response structure is correct

    @pytest.mark.asyncio
    async def test_get_company_research_requires_auth(self, client, test_company):
        response = await client.get(f"/api/companies/{test_company.id}/research")
        assert response.status_code == 401
