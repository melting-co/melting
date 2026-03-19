"""Tests for Outreach API routes."""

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


class TestListTemplates:

    @pytest.mark.asyncio
    async def test_list_templates(self, client, test_user, test_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/templates",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)
        assert len(data["data"]) >= 1

    @pytest.mark.asyncio
    async def test_list_templates_with_channel_filter(self, client, test_user, test_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/templates?channel=email",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_list_templates_requires_auth(self, client):
        response = await client.get("/api/outreach/templates")
        assert response.status_code == 401


class TestGetPlaceholders:

    @pytest.mark.asyncio
    async def test_get_placeholders(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/templates/placeholders",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_get_placeholders_requires_auth(self, client):
        response = await client.get("/api/outreach/templates/placeholders")
        assert response.status_code == 401


class TestCreateTemplate:

    @pytest.mark.asyncio
    async def test_create_template(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/outreach/templates",
            json={
                "name": "New Test Template",
                "body": "Hi {{first_name}}, this is a test.",
                "subject": "Test Subject",
                "channel": "email",
                "category": "initial",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["name"] == "New Test Template"

    @pytest.mark.asyncio
    async def test_create_template_requires_auth(self, client):
        response = await client.post(
            "/api/outreach/templates",
            json={
                "name": "Test",
                "body": "Test body",
            },
        )
        assert response.status_code == 401


class TestGetTemplate:

    @pytest.mark.asyncio
    async def test_get_template(self, client, test_user, test_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/outreach/templates/{test_template.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == test_template.id

    @pytest.mark.asyncio
    async def test_get_template_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/templates/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_template_requires_auth(self, client, test_template):
        response = await client.get(f"/api/outreach/templates/{test_template.id}")
        assert response.status_code == 401


class TestUpdateTemplate:

    @pytest.mark.asyncio
    async def test_update_template(self, client, test_user, test_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/outreach/templates/{test_template.id}",
            json={"name": "Updated Template Name"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["name"] == "Updated Template Name"

    @pytest.mark.asyncio
    async def test_update_template_requires_auth(self, client, test_template):
        response = await client.patch(
            f"/api/outreach/templates/{test_template.id}",
            json={"name": "Updated"},
        )
        assert response.status_code == 401


class TestDeleteTemplate:

    @pytest.mark.asyncio
    async def test_delete_template(self, client, test_user, existing_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            f"/api/outreach/templates/{existing_template.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_delete_template_requires_auth(self, client, test_template):
        response = await client.delete(f"/api/outreach/templates/{test_template.id}")
        assert response.status_code == 401


class TestPreviewTemplate:

    @pytest.mark.asyncio
    async def test_preview_template_with_sample_data(self, client, test_user, test_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/outreach/templates/{test_template.id}/preview",
            json={"use_sample_data": True},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "subject" in data["data"]
        assert "body" in data["data"]

    @pytest.mark.asyncio
    async def test_preview_template_with_contact(
        self, client, test_user, test_template, test_contact
    ):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/outreach/templates/{test_template.id}/preview",
            json={"contact_id": test_contact.id},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_preview_template_requires_auth(self, client, test_template):
        response = await client.post(
            f"/api/outreach/templates/{test_template.id}/preview",
            json={},
        )
        assert response.status_code == 401


class TestDuplicateTemplate:

    @pytest.mark.asyncio
    async def test_duplicate_template(self, client, test_user, test_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            f"/api/outreach/templates/{test_template.id}/duplicate",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] != test_template.id

    @pytest.mark.asyncio
    async def test_duplicate_template_requires_auth(self, client, test_template):
        response = await client.post(
            f"/api/outreach/templates/{test_template.id}/duplicate"
        )
        assert response.status_code == 401


class TestPreviewContent:

    @pytest.mark.asyncio
    async def test_preview_content(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/outreach/templates/preview-content",
            json={
                "subject_template": "Hello {{first_name}}",
                "body_template": "Hi {{first_name}}, this is a test.",
                "use_sample_data": True,
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_preview_content_requires_auth(self, client):
        response = await client.post(
            "/api/outreach/templates/preview-content",
            json={
                "subject_template": "Test",
                "body_template": "Test body",
            },
        )
        assert response.status_code == 401


class TestValidatePlaceholders:

    @pytest.mark.asyncio
    async def test_validate_placeholders(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/outreach/templates/validate",
            json={
                "subject_template": "Hello {{first_name}}",
                "body_template": "Hi {{first_name}}, from {{company_name}}.",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_validate_placeholders_requires_auth(self, client):
        response = await client.post(
            "/api/outreach/templates/validate",
            json={"body_template": "Test"},
        )
        assert response.status_code == 401


class TestGetSequenceTemplatePreferences:

    @pytest.mark.asyncio
    async def test_get_sequence_template_preferences(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/sequence-templates",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_get_sequence_template_preferences_requires_auth(self, client):
        response = await client.get("/api/outreach/sequence-templates")
        assert response.status_code == 401


class TestSetSequenceTemplatePreference:

    @pytest.mark.asyncio
    async def test_set_sequence_template_preference(self, client, test_user, test_template):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.put(
            "/api/outreach/sequence-templates/1",
            json={"template_id": test_template.id},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_set_sequence_template_preference_requires_auth(self, client, test_template):
        response = await client.put(
            "/api/outreach/sequence-templates/1",
            json={"template_id": test_template.id},
        )
        assert response.status_code == 401


class TestListDrafts:

    @pytest.mark.asyncio
    async def test_list_drafts(self, client, test_user, existing_draft):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/drafts",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_list_drafts_requires_auth(self, client):
        response = await client.get("/api/outreach/drafts")
        assert response.status_code == 401


class TestGetDraft:

    @pytest.mark.asyncio
    async def test_get_draft(self, client, test_user, existing_draft):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/outreach/drafts/{existing_draft.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_draft_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/drafts/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["data"] is None

    @pytest.mark.asyncio
    async def test_get_draft_requires_auth(self, client, existing_draft):
        response = await client.get(f"/api/outreach/drafts/{existing_draft.id}")
        assert response.status_code == 401


class TestUpdateDraft:

    @pytest.mark.asyncio
    async def test_update_draft(self, client, test_user, existing_draft):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.patch(
            f"/api/outreach/drafts/{existing_draft.id}",
            json={
                "subject": "Updated Subject",
                "body": "Updated body content",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_update_draft_requires_auth(self, client, existing_draft):
        response = await client.patch(
            f"/api/outreach/drafts/{existing_draft.id}",
            json={"subject": "Updated"},
        )
        assert response.status_code == 401


class TestDeleteDraft:

    @pytest.mark.asyncio
    async def test_delete_draft(self, client, test_user, existing_draft):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            f"/api/outreach/drafts/{existing_draft.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_delete_draft_requires_auth(self, client, existing_draft):
        response = await client.delete(f"/api/outreach/drafts/{existing_draft.id}")
        assert response.status_code == 401


class TestGetConversations:

    @pytest.mark.asyncio
    async def test_get_conversations(self, client, test_user, test_contact, sent_message):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/outreach/conversations?contact_id={sent_message.contact_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert isinstance(data["data"], list)

    @pytest.mark.asyncio
    async def test_get_conversations_requires_contact_id(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/conversations",
            headers={"Authorization": f"Bearer {token}"},
        )

        # FastAPI validation error for missing required query param
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_get_conversations_requires_auth(self, client, test_contact):
        response = await client.get(
            f"/api/outreach/conversations?contact_id={test_contact.id}"
        )
        assert response.status_code == 401


class TestGetMessage:

    @pytest.mark.asyncio
    async def test_get_message(self, client, test_user, sent_message):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            f"/api/outreach/messages/{sent_message.id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_get_message_not_found(self, client, test_user, clean_database):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/outreach/messages/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["data"] is None

    @pytest.mark.asyncio
    async def test_get_message_requires_auth(self, client, sent_message):
        response = await client.get(f"/api/outreach/messages/{sent_message.id}")
        assert response.status_code == 401
