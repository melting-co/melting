"""Tests for the Prompts API routes."""

import pytest
import httpx


class TestListPrompts:
    """Tests for GET /api/prompts."""

    @pytest.mark.asyncio
    async def test_returns_all_prompts(self, client):
        response = await client.get("/api/prompts")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

        prompts = data["data"]["prompts"]
        names = {p["name"] for p in prompts}
        assert names == {
            "review_applications",
            "review_outreach",
            "discover_new_jobs",
            "hunt_company",
            "review_signals",
            "build_profile",
        }

    @pytest.mark.asyncio
    async def test_prompts_have_required_fields(self, client):
        response = await client.get("/api/prompts")
        prompts = response.json()["data"]["prompts"]

        for prompt in prompts:
            assert "name" in prompt
            assert "display_name" in prompt
            assert "description" in prompt
            assert "category" in prompt
            assert "parameters" in prompt

    @pytest.mark.asyncio
    async def test_hunt_company_has_parameters(self, client):
        response = await client.get("/api/prompts")
        prompts = response.json()["data"]["prompts"]

        hunt = next(p for p in prompts if p["name"] == "hunt_company")
        param_names = {p["name"] for p in hunt["parameters"]}
        assert "company_name" in param_names

        company_name_param = next(p for p in hunt["parameters"] if p["name"] == "company_name")
        assert company_name_param["required"] is True

    @pytest.mark.asyncio
    async def test_no_auth_required(self, client):
        response = await client.get("/api/prompts")
        assert response.status_code == 200


class TestGetPrompt:
    """Tests for GET /api/prompts/{name}."""

    @pytest.mark.asyncio
    async def test_returns_markdown_content(self, client):
        response = await client.get("/api/prompts/review_signals")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["name"] == "review_signals"
        assert "# Review Signals" in data["data"]["content"]

    @pytest.mark.asyncio
    async def test_returns_metadata(self, client):
        response = await client.get("/api/prompts/build_profile")

        data = response.json()["data"]
        assert data["display_name"] == "Build Profile"
        assert data["description"]

    @pytest.mark.asyncio
    async def test_404_for_unknown_prompt(self, client):
        response = await client.get("/api/prompts/nonexistent_prompt")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_no_auth_required(self, client):
        response = await client.get("/api/prompts/build_profile")
        assert response.status_code == 200


class TestGetHydratedPrompt:
    """Tests for GET /api/prompts/{name}/hydrated."""

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.get("/api/prompts/review_signals/hydrated")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_404_for_unknown_prompt(self, client):
        response = await client.get("/api/prompts/nonexistent/hydrated")
        # Should still be 401 since auth check happens first via middleware
        assert response.status_code in (401, 404)
