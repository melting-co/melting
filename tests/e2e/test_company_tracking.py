"""E2E tests for company tracking endpoints"""
from .test_helpers import unique_name


async def test_track_company(authenticated_client):
    """Test tracking a company"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TrackCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Track company
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={
            "status": "interested",
            "notes": "Great startup in fintech"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["company_id"] == company_id
    assert data["data"]["status"] == "interested"
    assert data["data"]["notes"] == "Great startup in fintech"


async def test_track_company_minimal(authenticated_client):
    """Test tracking company with minimal fields"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("MinimalTrackCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Track with default status
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["company_id"] == company_id
    # Should use default status
    assert data["data"]["status"] in ["interested", "researching", "not_interested"]


async def test_track_company_invalid_status(authenticated_client):
    """Test that tracking with invalid status fails"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("InvalidStatusCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Try to track with invalid status
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={"status": "invalid_status"}
    )

    assert response.status_code == 400
    data = response.json()
    assert data["status"] == "failed"


async def test_track_nonexistent_company(authenticated_client):
    """Test tracking non-existent company fails"""
    response = await authenticated_client.post(
        "/api/companies/00000000-0000-0000-0000-000000000000/track",
        json={"status": "interested"}
    )

    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_track_company_upsert(authenticated_client):
    """Test that tracking same company again updates it"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UpsertCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Track first time
    await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={
            "status": "interested",
            "notes": "Initial interest"
        }
    )

    # Track again with different status
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={
            "status": "researching",
            "notes": "Now actively researching"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "researching"
    assert data["data"]["notes"] == "Now actively researching"


async def test_untrack_company(authenticated_client):
    """Test untracking a company"""
    # Create and track company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UntrackCo")}
    )
    company_id = company_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={"status": "interested"}
    )

    # Untrack
    response = await authenticated_client.delete(
        f"/api/companies/{company_id}/track"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


async def test_untrack_company_not_tracked(authenticated_client):
    """Test untracking company that isn't tracked"""
    # Create company but don't track it
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("NotTrackedCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Try to untrack
    response = await authenticated_client.delete(
        f"/api/companies/{company_id}/track"
    )

    # Should succeed (idempotent)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"


async def test_update_company_tracking(authenticated_client):
    """Test updating company tracking status"""
    # Create and track company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UpdateTrackCo")}
    )
    company_id = company_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={
            "status": "interested",
            "notes": "Initial notes"
        }
    )

    # Update tracking
    response = await authenticated_client.put(
        f"/api/companies/{company_id}/track",
        json={
            "status": "researching",
            "notes": "Updated notes - deep dive started"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "researching"
    assert data["data"]["notes"] == "Updated notes - deep dive started"


async def test_update_company_tracking_status_only(authenticated_client):
    """Test updating only the status"""
    # Create and track company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UpdateStatusCo")}
    )
    company_id = company_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={
            "status": "interested",
            "notes": "Keep these notes"
        }
    )

    # Update only status
    response = await authenticated_client.put(
        f"/api/companies/{company_id}/track",
        json={"status": "not_interested"}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "not_interested"
    assert data["data"]["notes"] == "Keep these notes"  # Unchanged


async def test_update_company_tracking_notes_only(authenticated_client):
    """Test updating only the notes"""
    # Create and track company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("UpdateNotesCo")}
    )
    company_id = company_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={"status": "researching"}
    )

    # Update only notes
    response = await authenticated_client.put(
        f"/api/companies/{company_id}/track",
        json={"notes": "Added some research notes"}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["status"] == "researching"  # Unchanged
    assert data["data"]["notes"] == "Added some research notes"


async def test_update_company_tracking_not_tracked(authenticated_client):
    """Test updating tracking for company not being tracked fails"""
    # Create company but don't track it
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("NotTrackedUpdateCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Try to update tracking
    response = await authenticated_client.put(
        f"/api/companies/{company_id}/track",
        json={"status": "researching"}
    )

    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_get_tracked_companies(authenticated_client):
    """Test getting all tracked companies"""
    # Create and track multiple companies
    company1_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TrackedList1")}
    )
    company1_id = company1_response.json()["data"]["id"]

    company2_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TrackedList2")}
    )
    company2_id = company2_response.json()["data"]["id"]

    company3_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TrackedList3")}
    )
    company3_id = company3_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/companies/{company1_id}/track",
        json={"status": "interested"}
    )
    await authenticated_client.post(
        f"/api/companies/{company2_id}/track",
        json={"status": "researching"}
    )
    await authenticated_client.post(
        f"/api/companies/{company3_id}/track",
        json={"status": "interested"}
    )

    # Get all tracked companies
    response = await authenticated_client.get("/api/companies/tracked/list")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert len(data["data"]) >= 3

    company_ids = [c["company_id"] for c in data["data"]]
    assert company1_id in company_ids
    assert company2_id in company_ids
    assert company3_id in company_ids


async def test_get_tracked_companies_filtered_by_status(authenticated_client):
    """Test getting tracked companies filtered by status"""
    # Create and track companies with different statuses
    company1_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("FilteredList1")}
    )
    company1_id = company1_response.json()["data"]["id"]

    company2_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("FilteredList2")}
    )
    company2_id = company2_response.json()["data"]["id"]

    company3_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("FilteredList3")}
    )
    company3_id = company3_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/companies/{company1_id}/track",
        json={"status": "interested"}
    )
    await authenticated_client.post(
        f"/api/companies/{company2_id}/track",
        json={"status": "researching"}
    )
    await authenticated_client.post(
        f"/api/companies/{company3_id}/track",
        json={"status": "researching"}
    )

    # Get only "researching" companies
    response = await authenticated_client.get(
        "/api/companies/tracked/list?status=researching"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # Should have at least our 2 researching companies
    company_ids = [c["company_id"] for c in data["data"]]
    assert company2_id in company_ids
    assert company3_id in company_ids

    # All returned companies should have "researching" status
    for company in data["data"]:
        assert company["status"] == "researching"


async def test_get_company_tracking_status(authenticated_client):
    """Test getting tracking status for a specific company"""
    # Create and track company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("GetStatusCo")}
    )
    company_id = company_response.json()["data"]["id"]

    await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={
            "status": "researching",
            "notes": "Deep dive in progress"
        }
    )

    # Get tracking status
    response = await authenticated_client.get(
        f"/api/companies/{company_id}/tracking"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["company_id"] == company_id
    assert data["data"]["status"] == "researching"
    assert data["data"]["notes"] == "Deep dive in progress"


async def test_get_company_tracking_status_not_tracked(authenticated_client):
    """Test getting tracking status for company not being tracked"""
    # Create company but don't track it
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("NotTrackedStatusCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Try to get tracking status
    response = await authenticated_client.get(
        f"/api/companies/{company_id}/tracking"
    )

    # Should return 404 since not tracked
    assert response.status_code == 404
    data = response.json()
    assert data["status"] == "failed"


async def test_full_company_tracking_workflow(authenticated_client):
    """Test complete workflow: create, track, update, untrack"""
    # Create company
    company_response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("WorkflowCo"),
            "website": "https://workflow.com"
        }
    )
    company_id = company_response.json()["data"]["id"]

    # Track with "interested" status
    track_response = await authenticated_client.post(
        f"/api/companies/{company_id}/track",
        json={
            "status": "interested",
            "notes": "Looks promising"
        }
    )
    assert track_response.status_code == 200

    # Verify it's in tracked list
    list_response = await authenticated_client.get("/api/companies/tracked/list")
    company_ids = [c["company_id"] for c in list_response.json()["data"]]
    assert company_id in company_ids

    # Update to "researching"
    update_response = await authenticated_client.put(
        f"/api/companies/{company_id}/track",
        json={
            "status": "researching",
            "notes": "Started deep dive"
        }
    )
    assert update_response.status_code == 200
    assert update_response.json()["data"]["status"] == "researching"

    # Get tracking status
    status_response = await authenticated_client.get(
        f"/api/companies/{company_id}/tracking"
    )
    assert status_response.status_code == 200
    assert status_response.json()["data"]["status"] == "researching"

    # Untrack
    untrack_response = await authenticated_client.delete(
        f"/api/companies/{company_id}/track"
    )
    assert untrack_response.status_code == 200

    # Verify no longer tracked
    final_status = await authenticated_client.get(
        f"/api/companies/{company_id}/tracking"
    )
    assert final_status.status_code == 404
