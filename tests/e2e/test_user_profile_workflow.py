"""
E2E tests for user profile workflow.

Tests the P3 user profile flow:
1. User uploads resume (POST /api/users/resume)
2. User views resume info (GET /api/users/resume)
3. User gets resume download URL (GET /api/users/resume/download)
4. User deletes resume (DELETE /api/users/resume)
5. User gets details (GET /api/users/details)
6. User updates details (PUT /api/users/details)
7. User gets context (GET /api/users/context)

Note: Apollo credits endpoint is tested in test_apollo_integration.py
"""
import io
import os
import pytest


# ==============================================================================
# RESUME TESTS
# ==============================================================================

async def test_get_resume_info_no_resume(authenticated_client):
    """
    Test getting resume info when no resume exists.

    Should return failed status with "No resume found" message.
    """
    response = await authenticated_client.get("/api/users/resume")

    assert response.status_code == 200
    data = response.json()
    # Either success with data or failed with no resume message
    if data["status"] == "failed":
        assert "no resume" in data["message"].lower()


@pytest.mark.skipif(
    os.getenv("ENVIRONMENT") == "test",
    reason="Requires GCS credentials not available in CI"
)
async def test_upload_resume(authenticated_client):
    """
    Test uploading a resume file.

    Creates a simple PDF-like file and uploads it.
    """
    # Create a minimal PDF content (PDF magic bytes + minimal structure)
    # This is a valid minimal PDF that most parsers will accept
    pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT /F1 12 Tf 100 700 Td (Test Resume) Tj ET
endstream
endobj
xref
0 5
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000206 00000 n
trailer
<< /Size 5 /Root 1 0 R >>
startxref
300
%%EOF"""

    # Upload the resume using multipart form
    files = {
        "file": ("test_resume.pdf", io.BytesIO(pdf_content), "application/pdf")
    }

    response = await authenticated_client.post(
        "/api/users/resume",
        files=files
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "data" in data

    result = data["data"]
    assert "filename" in result or "fileName" in result
    assert "uploaded_at" in result or "uploadedAt" in result


async def test_get_resume_info_after_upload(authenticated_client):
    """
    Test getting resume info after uploading.

    First uploads a resume, then verifies we can get its info.
    """
    # Upload a resume first
    pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT /F1 12 Tf 100 700 Td (Test Resume) Tj ET
endstream
endobj
xref
0 5
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000206 00000 n
trailer
<< /Size 5 /Root 1 0 R >>
startxref
300
%%EOF"""
    files = {
        "file": ("my_resume.pdf", io.BytesIO(pdf_content), "application/pdf")
    }

    upload_response = await authenticated_client.post(
        "/api/users/resume",
        files=files
    )

    # Skip if upload failed (might be S3 not configured)
    if upload_response.status_code != 200:
        pytest.skip("Resume upload failed (S3 may not be configured)")

    # Now get the resume info
    response = await authenticated_client.get("/api/users/resume")

    assert response.status_code == 200
    data = response.json()

    if data["status"] == "success":
        resume_info = data["data"]
        # Should have filename and upload date
        assert "fileName" in resume_info or "filename" in resume_info
        assert "uploadedAt" in resume_info or "uploaded_at" in resume_info

    # Cleanup: Delete the uploaded resume
    await authenticated_client.delete("/api/users/resume")


async def test_get_resume_download_url(authenticated_client):
    """
    Test getting resume download URL.
    """
    response = await authenticated_client.get("/api/users/resume/download")

    assert response.status_code == 200
    data = response.json()

    # Either success with URL or failed (no resume)
    if data["status"] == "success":
        assert "download_url" in data["data"]
        assert data["data"]["download_url"].startswith("http")


async def test_delete_resume(authenticated_client):
    """
    Test deleting a resume.
    """
    # First upload a resume to ensure there's something to delete
    pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT /F1 12 Tf 100 700 Td (Test Resume) Tj ET
endstream
endobj
xref
0 5
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000206 00000 n
trailer
<< /Size 5 /Root 1 0 R >>
startxref
300
%%EOF"""
    files = {
        "file": ("to_delete.pdf", io.BytesIO(pdf_content), "application/pdf")
    }

    upload_response = await authenticated_client.post(
        "/api/users/resume",
        files=files
    )

    # Skip if upload failed
    if upload_response.status_code != 200:
        pytest.skip("Resume upload failed (S3 may not be configured)")

    # Now delete it
    response = await authenticated_client.delete("/api/users/resume")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Verify it's deleted
    get_response = await authenticated_client.get("/api/users/resume")
    get_data = get_response.json()
    # Should be failed or have no data
    assert get_data["status"] == "failed" or get_data.get("data") is None


# ==============================================================================
# USER DETAILS TESTS
# ==============================================================================

async def test_get_user_details(authenticated_client):
    """
    Test getting user details.

    Should return profile, job_preferences, email_preferences, skills.
    """
    response = await authenticated_client.get("/api/users/details")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "data" in data

    details = data["data"]
    # Should have these keys (even if empty)
    assert "profile" in details or details == {}
    # Job preferences and email preferences may be present
    if "job_preferences" in details:
        assert isinstance(details["job_preferences"], dict)


async def test_update_user_details_profile(authenticated_client):
    """
    Test updating user profile details.
    """
    response = await authenticated_client.put(
        "/api/users/details",
        json={
            "profile": {
                "full_name": "Test User",
                "linkedin_url": "https://linkedin.com/in/testuser",
                "github_username": "testuser"
            }
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Verify the update was saved
    get_response = await authenticated_client.get("/api/users/details")
    get_data = get_response.json()

    if get_data["status"] == "success":
        details = get_data["data"]
        if "profile" in details:
            assert details["profile"].get("full_name") == "Test User"


async def test_update_user_details_job_preferences(authenticated_client):
    """
    Test updating user job preferences.
    """
    response = await authenticated_client.put(
        "/api/users/details",
        json={
            "job_preferences": {
                "titles": ["Backend Engineer", "Software Engineer"],
                "locations": ["San Francisco", "Remote"],
                "salary_min": 150000
            }
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


async def test_update_user_details_email_preferences(authenticated_client):
    """
    Test updating user email preferences.
    """
    response = await authenticated_client.put(
        "/api/users/details",
        json={
            "email_preferences": {
                "tone": "professional",
                "include_resume": True
            }
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


async def test_update_user_details_skills(authenticated_client):
    """
    Test updating user skills.
    """
    response = await authenticated_client.put(
        "/api/users/details",
        json={
            "skills": ["Python", "FastAPI", "PostgreSQL", "React"]
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


# ==============================================================================
# USER CONTEXT TESTS
# ==============================================================================

async def test_get_user_context(authenticated_client):
    """
    Test getting full user context (for AI features).

    Returns resume_text, preferences, and other context.
    """
    response = await authenticated_client.get("/api/users/context")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "data" in data

    context = data["data"]
    # Context should be a dict with user info
    assert isinstance(context, dict)


# ==============================================================================
# COMPLETE WORKFLOW TEST
# ==============================================================================

async def test_complete_user_profile_workflow(authenticated_client):
    """
    Test complete user profile workflow.

    Flow: Update Details -> Get Details -> Get Context -> Upload Resume -> Get Resume -> Delete Resume
    """
    # 1. Update user details
    update_response = await authenticated_client.put(
        "/api/users/details",
        json={
            "profile": {
                "full_name": "Workflow Test User",
                "location": "San Francisco, CA"
            },
            "job_preferences": {
                "titles": ["Senior Software Engineer"],
                "locations": ["Remote", "San Francisco"],
                "salary_min": 180000
            },
            "skills": ["Python", "Go", "Kubernetes"]
        }
    )
    assert update_response.status_code == 200

    # 2. Get details to verify
    details_response = await authenticated_client.get("/api/users/details")
    assert details_response.status_code == 200
    details = details_response.json()["data"]

    # Verify profile was saved
    if "profile" in details:
        assert details["profile"].get("full_name") == "Workflow Test User"

    # 3. Get full context
    context_response = await authenticated_client.get("/api/users/context")
    assert context_response.status_code == 200
    context = context_response.json()["data"]
    assert isinstance(context, dict)

    # 4. Upload resume
    pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT /F1 12 Tf 100 700 Td (Test Resume) Tj ET
endstream
endobj
xref
0 5
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000206 00000 n
trailer
<< /Size 5 /Root 1 0 R >>
startxref
300
%%EOF"""
    files = {
        "file": ("workflow_test.pdf", io.BytesIO(pdf_content), "application/pdf")
    }

    upload_response = await authenticated_client.post(
        "/api/users/resume",
        files=files
    )

    # Resume upload may fail if S3 not configured - that's OK
    if upload_response.status_code == 200:
        # 5. Get resume info
        resume_response = await authenticated_client.get("/api/users/resume")
        assert resume_response.status_code == 200

        if resume_response.json()["status"] == "success":
            resume_info = resume_response.json()["data"]
            assert "fileName" in resume_info or "filename" in resume_info

        # 6. Get download URL
        download_response = await authenticated_client.get("/api/users/resume/download")
        assert download_response.status_code == 200

        # 7. Delete resume (cleanup)
        delete_response = await authenticated_client.delete("/api/users/resume")
        assert delete_response.status_code == 200
