"""
E2E tests for Hunt feature (Job + Contact Discovery orchestration).

Tests the hunt workflow up to (but not including) the LangGraph agent calls:
1. POST /api/hunt/{company_id} - Start hunt (validates company exists)
2. GET /api/hunt/{company_id}/events - SSE stream for orchestration steps

The orchestration flow tested:
- Enrich company (if needed)
- Track company (if not tracked)
- Discover jobs (with 1-day freshness)
- Discover contacts (with 7-day freshness)
- (Agent matching is mocked)
"""
import pytest


# ==============================================================================
# START HUNT ENDPOINT TESTS
# ==============================================================================


async def test_hunt_start_returns_started_status(test_runner):
    """
    Test POST /api/hunt/{company_id} returns started status.

    This endpoint validates the company exists and returns immediately.
    The actual hunt runs via SSE stream.
    """
    company_id = test_runner.base_company_id

    response = await test_runner.authenticated_client.post(
        f"/api/hunt/{company_id}"
    )

    assert response.status_code == 200
    data = response.json()
    # Hunt endpoint returns {"status": "started", "company_id": ..., "company_name": ...}
    assert data["status"] == "started"
    assert data["company_id"] == company_id
    assert "company_name" in data


async def test_hunt_start_invalid_company_returns_404(test_runner):
    """
    Test POST /api/hunt/{company_id} with invalid company returns 404.
    """
    # Use a valid UUID format that doesn't exist
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    response = await test_runner.authenticated_client.post(
        f"/api/hunt/{fake_uuid}"
    )

    assert response.status_code == 404
    data = response.json()
    # FastAPI wraps HTTPException in {"detail": {...}}
    assert "detail" in data
    assert "error" in data["detail"]


async def test_hunt_start_requires_auth(http_client):
    """
    Test POST /api/hunt/{company_id} requires authentication.
    """
    response = await http_client.post(
        "/api/hunt/some-company-id"
    )

    assert response.status_code == 401


# ==============================================================================
# SSE EVENTS ENDPOINT TESTS
# ==============================================================================


async def test_hunt_events_returns_sse_stream(test_runner):
    """
    Test GET /api/hunt/{company_id}/events returns SSE content type.
    """
    company_id = test_runner.base_company_id

    # Use stream=True to handle SSE response
    async with test_runner.authenticated_client.stream(
        "GET",
        f"/api/hunt/{company_id}/events",
    ) as response:
        assert response.status_code == 200
        content_type = response.headers["content-type"]
        assert "text/event-stream" in content_type

        # Read first event to verify stream is working
        # We just need to verify the stream starts - don't consume entire stream
        # as that would run the full hunt including agents
        first_chunk = await response.aiter_bytes().__anext__()
        assert b"event:" in first_chunk or b"data:" in first_chunk


async def test_hunt_events_invalid_company_returns_404(test_runner):
    """
    Test GET /api/hunt/{company_id}/events with invalid company returns 404.
    """
    # Use a valid UUID format that doesn't exist
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    response = await test_runner.authenticated_client.get(
        f"/api/hunt/{fake_uuid}/events"
    )

    assert response.status_code == 404


async def test_hunt_events_requires_auth(http_client):
    """
    Test GET /api/hunt/{company_id}/events requires authentication.
    """
    response = await http_client.get(
        "/api/hunt/some-company-id/events"
    )

    assert response.status_code == 401


# ==============================================================================
# HUNT ORCHESTRATION TESTS
# ==============================================================================
# Note: E2E tests run against a separate server process, so we cannot mock
# internal server behavior (like scraper client or agent runners).
# The tests below verify the SSE stream starts correctly.
# Full orchestration testing requires a running scraper service.


async def test_hunt_events_stream_emits_hunt_started(test_runner):
    """
    Test that hunt SSE stream starts and emits hunt_started event.

    This verifies the SSE endpoint works. Full orchestration depends on
    external services (scraper) which may not be available in test env.
    """
    company_id = test_runner.base_company_id

    collected_events = []

    async with test_runner.authenticated_client.stream(
        "GET",
        f"/api/hunt/{company_id}/events",
        timeout=10.0,  # Short timeout - we just need to see it start
    ) as response:
        assert response.status_code == 200

        async for line in response.aiter_lines():
            if line.startswith("event:"):
                event_type = line.replace("event:", "").strip()
                collected_events.append(event_type)

            # Stop after getting hunt_started (don't wait for full completion)
            if "hunt_started" in collected_events:
                break

    # Verify hunt started event was emitted
    assert "hunt_started" in collected_events
