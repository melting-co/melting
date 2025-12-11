"""E2E tests for email templates API endpoints"""
from .test_helpers import unique_name


async def test_list_templates_includes_metadata(authenticated_client):
    """Test /api/templates returns templates + placeholders + categories"""
    response = await authenticated_client.get("/api/templates")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Verify template data structure
    assert "user_templates" in data["data"]
    assert "system_templates" in data["data"]
    assert "total_user" in data["data"]
    assert "total_system" in data["data"]
    assert isinstance(data["data"]["user_templates"], list)
    assert isinstance(data["data"]["system_templates"], list)

    # Verify placeholders included
    assert "placeholders" in data["data"]
    assert isinstance(data["data"]["placeholders"], list)
    assert len(data["data"]["placeholders"]) > 0
    placeholder = data["data"]["placeholders"][0]
    assert "key" in placeholder
    assert "description" in placeholder
    assert "sample_value" in placeholder
    assert "category" in placeholder

    # Verify categories included
    assert "categories" in data["data"]
    assert isinstance(data["data"]["categories"], list)
    assert "outreach" in data["data"]["categories"]
    assert "followup" in data["data"]["categories"]
    assert "thank_you" in data["data"]["categories"]
    assert "general" in data["data"]["categories"]


async def test_list_templates_with_filters_includes_metadata(authenticated_client):
    """Test LIST endpoint with filters still includes placeholders/categories"""
    response = await authenticated_client.get(
        "/api/templates?category=outreach&limit=5"
    )

    assert response.status_code == 200
    data = response.json()

    # Verify metadata still present (not affected by filters)
    assert len(data["data"]["placeholders"]) > 0
    assert len(data["data"]["categories"]) == 4  # All categories always returned


async def test_template_crud_flow(authenticated_client):
    """
    Test complete CRUD flow for user templates:
    1. Create a template with valid placeholders
    2. Read the template
    3. Update the template
    4. Delete the template
    """
    # 1. Create template
    template_name = unique_name("My Outreach Template")

    create_response = await authenticated_client.post(
        "/api/templates",
        json={
            "name": template_name,
            "subject_template": "Interested in {{company.name}}",
            "body_template": "Hi {{contact.first_name}},\n\nI'm {{user.name}} and I'm interested in opportunities at {{company.name}}.\n\nBest regards",
            "description": "Test template for E2E",
            "category": "outreach"
        }
    )

    assert create_response.status_code == 200, f"Create failed: {create_response.text}"

    data = create_response.json()
    assert data["status"] == "success"
    assert data["data"]["name"] == template_name
    assert data["data"]["category"] == "outreach"
    assert data["data"]["is_system"] is False

    template_id = data["data"]["id"]

    # 2. Read template
    get_response = await authenticated_client.get(f"/api/templates/{template_id}")

    assert get_response.status_code == 200
    assert get_response.json()["data"]["id"] == template_id
    assert get_response.json()["data"]["name"] == template_name

    # 3. Update template
    updated_name = unique_name("Updated Outreach Template")

    update_response = await authenticated_client.put(
        f"/api/templates/{template_id}",
        json={
            "name": updated_name,
            "subject_template": "Updated: Interested in {{company.name}}",
            "category": "followup"
        }
    )

    assert update_response.status_code == 200
    assert update_response.json()["data"]["name"] == updated_name
    assert update_response.json()["data"]["category"] == "followup"
    assert "Updated:" in update_response.json()["data"]["subject_template"]

    # 4. Delete template
    delete_response = await authenticated_client.delete(f"/api/templates/{template_id}")

    assert delete_response.status_code == 204

    # Verify deletion
    verify_response = await authenticated_client.get(f"/api/templates/{template_id}")
    assert verify_response.status_code == 404


async def test_template_duplicate_and_favorite_flow(authenticated_client):
    """
    Test duplicate and favorite functionality:
    1. List templates to find a system template
    2. Duplicate system template to user's templates
    3. Toggle favorite on the duplicated template
    4. Verify favorites_only filter works
    """
    # 1. List templates to find system templates
    list_response = await authenticated_client.get("/api/templates")

    assert list_response.status_code == 200, f"List failed: {list_response.text}"

    data = list_response.json()["data"]
    system_templates = data["system_templates"]

    # Skip if no system templates (test database may not have them seeded)
    if len(system_templates) == 0:
        # Create a user template to duplicate instead
        create_response = await authenticated_client.post(
            "/api/templates",
            json={
                "name": unique_name("Source Template"),
                "subject_template": "Test subject",
                "body_template": "Test body",
                "category": "general"
            }
        )
        assert create_response.status_code == 200
        source_template_id = create_response.json()["data"]["id"]
    else:
        source_template_id = system_templates[0]["id"]

    # 2. Duplicate template
    custom_name = unique_name("My Custom Copy")

    duplicate_response = await authenticated_client.post(
        f"/api/templates/{source_template_id}/duplicate",
        json={"new_name": custom_name}
    )

    assert duplicate_response.status_code == 200, f"Duplicate failed: {duplicate_response.text}"

    duplicated = duplicate_response.json()["data"]
    assert duplicated["name"] == custom_name
    assert duplicated["is_system"] is False
    duplicated_id = duplicated["id"]

    # 3. Toggle favorite on
    favorite_response = await authenticated_client.patch(
        f"/api/templates/{duplicated_id}/favorite"
    )

    assert favorite_response.status_code == 200
    assert favorite_response.json()["data"]["is_favorite"] is True

    # 4. Verify favorites_only filter
    favorites_response = await authenticated_client.get(
        "/api/templates?favorites_only=true"
    )

    assert favorites_response.status_code == 200

    favorites_data = favorites_response.json()["data"]
    user_favorites = favorites_data["user_templates"]

    # Our duplicated template should be in favorites
    favorite_ids = [t["id"] for t in user_favorites]
    assert duplicated_id in favorite_ids, f"Duplicated template {duplicated_id} not in favorites"

    # 5. Toggle favorite off and clean up
    await authenticated_client.patch(f"/api/templates/{duplicated_id}/favorite")
    await authenticated_client.delete(f"/api/templates/{duplicated_id}")


async def test_template_preview_with_sample_data(authenticated_client):
    """
    Test template preview with placeholder substitution:
    1. Create a template with various placeholders
    2. Preview with sample data (use_sample_data=true)
    3. Verify placeholders are substituted with sample values
    4. Test validation endpoint with invalid placeholders
    """
    # 1. Create template with multiple placeholder types
    template_name = unique_name("Preview Test Template")

    create_response = await authenticated_client.post(
        "/api/templates",
        json={
            "name": template_name,
            "subject_template": "Opportunity at {{company.name}}",
            "body_template": "Hi {{contact.first_name}},\n\nMy name is {{user.name}}.\n\nI noticed {{company.name}} is in the {{company.industry}} industry.\n\nBest,\n{{user.name}}",
            "category": "outreach"
        }
    )

    assert create_response.status_code == 200, f"Create failed: {create_response.text}"

    template_id = create_response.json()["data"]["id"]

    # 2. Preview with sample data
    preview_response = await authenticated_client.post(
        f"/api/templates/{template_id}/preview",
        json={"use_sample_data": True}
    )

    assert preview_response.status_code == 200, f"Preview failed: {preview_response.text}"

    preview = preview_response.json()["data"]

    # Verify sample data substitution (these are the sample values from MessageManager)
    assert "{{" not in preview["subject"], f"Subject still has placeholders: {preview['subject']}"
    assert "{{" not in preview["body"], f"Body still has placeholders: {preview['body']}"

    # Sample values should be present
    assert "Acme Corp" in preview["subject"] or "Acme Corp" in preview["body"], \
        "Sample company name 'Acme Corp' not found in preview"

    # 3. Test direct preview endpoint (for "preview before save")
    direct_preview_response = await authenticated_client.post(
        "/api/templates/preview",
        json={
            "subject_template": "Job at {{company.name}} - {{job.title}}",
            "body_template": "Dear {{contact.name}}, we have a {{job.title}} role.",
            "use_sample_data": True
        }
    )

    assert direct_preview_response.status_code == 200

    direct_preview = direct_preview_response.json()["data"]
    assert "{{" not in direct_preview["subject"]

    # 4. Test validation with invalid placeholders
    validate_response = await authenticated_client.post(
        "/api/templates/validate",
        json={
            "subject_template": "Valid {{company.name}}",
            "body_template": "Invalid {{contact.invalid_field}} and {{unknown.object}}"
        }
    )

    assert validate_response.status_code == 200

    validation = validate_response.json()["data"]
    assert validation["valid"] is False
    assert len(validation["invalid_placeholders"]) == 2
    assert "{{contact.invalid_field}}" in validation["invalid_placeholders"]
    assert "{{unknown.object}}" in validation["invalid_placeholders"]

    # Clean up
    await authenticated_client.delete(f"/api/templates/{template_id}")
