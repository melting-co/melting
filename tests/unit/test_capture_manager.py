"""
Unit tests for CaptureManager — job capture from Chrome extension.

Tests the full capture_job flow: validation, company resolution (6-step algorithm),
dedup, job creation, tracking, and the WebSocket handler.

Mocking Strategy:
- Mock all external dependencies (company_manager, apollo_client, companies_dao,
  company_tracking_manager, job_tracking_manager, extension_connection_manager)
- No real DB or network calls
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.exceptions import ValidationException


def _make_company(**overrides):
    defaults = dict(id="company-1", domain="babbel.com")
    defaults.update(overrides)
    mock_name = defaults.pop("name", "Babbel")
    mock = MagicMock(**defaults)
    mock.name = mock_name
    return mock


def _make_job(**overrides):
    defaults = dict(
        id="job-1",
        title="Senior Designer",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
    )
    defaults.update(overrides)
    return MagicMock(**defaults)


def _make_search_result(**overrides):
    """Make a CompanySearchResult-like mock with id, name, domain."""
    defaults = dict(id="company-1", domain="babbel.com")
    defaults.update(overrides)
    mock_name = defaults.pop("name", "Babbel")
    mock = MagicMock(**defaults)
    mock.name = mock_name
    return mock


@pytest.fixture
def mock_deps():
    with (
        patch("melting.core.capture_manager.company_manager") as mock_cm,
        patch("melting.core.capture_manager.apollo_client") as mock_apollo,
        patch("melting.core.capture_manager.companies_dao") as mock_dao,
        patch("melting.core.capture_manager.company_tracking_manager") as mock_ct,
        patch("melting.core.capture_manager.job_tracking_manager") as mock_jt,
    ):
        mock_cm.get_by_domain = AsyncMock(return_value=None)
        mock_cm.search = AsyncMock(return_value=[])
        mock_cm.create = AsyncMock()
        mock_apollo.search_company = AsyncMock(return_value=None)
        mock_dao.get_job_by_url = AsyncMock(return_value=None)
        mock_dao.create_job = AsyncMock()
        mock_ct.track_company = AsyncMock()
        mock_jt.track_job = AsyncMock()
        yield {
            "company_manager": mock_cm,
            "apollo_client": mock_apollo,
            "companies_dao": mock_dao,
            "company_tracking_manager": mock_ct,
            "job_tracking_manager": mock_jt,
        }


@pytest.fixture
def capture_mgr():
    from melting.core.capture_manager import CaptureManager

    return CaptureManager()


@pytest.mark.asyncio
async def test_capture_job_created(capture_mgr, mock_deps):
    """Happy path: company found by domain, new job created + tracked."""
    company = _make_company()
    job = _make_job()
    mock_deps["company_manager"].get_by_domain.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Senior Designer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
        company_domain="babbel.com",
    )

    assert result["status"] == "created"
    assert result["job"]["id"] == "job-1"
    assert result["job"]["title"] == "Senior Designer"
    assert result["company"]["id"] == "company-1"
    assert result["company"]["name"] == "Babbel"
    mock_deps["companies_dao"].create_job.assert_awaited_once()


@pytest.mark.asyncio
async def test_capture_job_duplicate(capture_mgr, mock_deps):
    """Company found, job already exists at URL — returns 'duplicate', no create_job."""
    company = _make_company()
    existing_job = _make_job()
    mock_deps["company_manager"].get_by_domain.return_value = company
    mock_deps["companies_dao"].get_job_by_url.return_value = existing_job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Senior Designer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
        company_domain="babbel.com",
    )

    assert result["status"] == "duplicate"
    assert result["job"]["id"] == "job-1"
    mock_deps["companies_dao"].create_job.assert_not_awaited()


@pytest.mark.asyncio
async def test_validation_empty_title(capture_mgr, mock_deps):
    with pytest.raises(ValidationException):
        await capture_mgr.capture_job(
            user_id="user-1",
            title="",
            company_name="Babbel",
            application_url="https://babbel.com/jobs/1",
            provider="ashby",
        )


@pytest.mark.asyncio
async def test_validation_empty_company(capture_mgr, mock_deps):
    with pytest.raises(ValidationException):
        await capture_mgr.capture_job(
            user_id="user-1",
            title="Engineer",
            company_name="",
            application_url="https://babbel.com/jobs/1",
            provider="ashby",
        )


@pytest.mark.asyncio
async def test_validation_invalid_url(capture_mgr, mock_deps):
    with pytest.raises(ValidationException):
        await capture_mgr.capture_job(
            user_id="user-1",
            title="Engineer",
            company_name="Babbel",
            application_url="not-a-url",
            provider="ashby",
        )


@pytest.mark.asyncio
async def test_validation_title_too_long(capture_mgr, mock_deps):
    with pytest.raises(ValidationException):
        await capture_mgr.capture_job(
            user_id="user-1",
            title="A" * 501,
            company_name="Babbel",
            application_url="https://babbel.com/jobs/1",
            provider="ashby",
        )


@pytest.mark.asyncio
async def test_resolution_step1_domain_provided(capture_mgr, mock_deps):
    """Step 1: company_domain provided, get_by_domain returns company."""
    company = _make_company()
    job = _make_job()
    mock_deps["company_manager"].get_by_domain.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
        company_domain="babbel.com",
    )

    assert result["company"]["domain"] == "babbel.com"
    mock_deps["company_manager"].get_by_domain.assert_any_await("babbel.com")


@pytest.mark.asyncio
async def test_resolution_step2_non_ats_url(capture_mgr, mock_deps):
    """Step 2: No company_domain, URL is non-ATS (babbel.com), get_by_domain finds it."""
    company = _make_company()
    job = _make_job()
    mock_deps["company_manager"].get_by_domain.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="Babbel",
        application_url="https://babbel.com/careers/engineer",
        provider="direct",
    )

    assert result["company"]["domain"] == "babbel.com"
    mock_deps["company_manager"].get_by_domain.assert_any_await("babbel.com")


@pytest.mark.asyncio
async def test_resolution_step2_ats_url_skipped(capture_mgr, mock_deps):
    """Step 2 skipped: URL is an ATS domain, so step 2 doesn't call get_by_domain for it."""
    company = _make_company()
    job = _make_job()

    # Step 1 misses (no company_domain), step 2 skipped (ATS URL),
    # step 3 finds by name search
    search_result = _make_search_result(name="Babbel")
    mock_deps["company_manager"].search.return_value = [search_result]
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
    )

    # get_by_domain should NOT have been called at all (no company_domain, ATS URL)
    mock_deps["company_manager"].get_by_domain.assert_not_awaited()
    # Found via search instead
    assert result["company"]["id"] == "company-1"


@pytest.mark.asyncio
async def test_resolution_step3_name_search(capture_mgr, mock_deps):
    """Step 3: Steps 1-2 miss, company_manager.search returns exact case-insensitive match."""
    search_result = _make_search_result(name="Babbel")
    job = _make_job()
    mock_deps["company_manager"].search.return_value = [search_result]
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="babbel",  # lowercase — should match case-insensitively
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
    )

    assert result["company"]["id"] == "company-1"
    mock_deps["company_manager"].search.assert_awaited_once_with("babbel", limit=5)


@pytest.mark.asyncio
async def test_resolution_step3_no_exact_match(capture_mgr, mock_deps):
    """Step 3 returns results but none match exactly — falls through to step 4."""
    search_result = _make_search_result(name="Babbel GmbH")  # not exact
    job = _make_job()
    company = _make_company()

    mock_deps["company_manager"].search.return_value = [search_result]
    mock_deps["apollo_client"].search_company.return_value = {
        "domain": "babbel.com",
    }
    mock_deps["company_manager"].create.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
    )

    # Step 4 (Apollo) should have been called since step 3 didn't match
    mock_deps["apollo_client"].search_company.assert_awaited_once_with("Babbel")
    assert result["company"]["id"] == "company-1"


@pytest.mark.asyncio
async def test_resolution_step4_apollo_search(capture_mgr, mock_deps):
    """Steps 1-3 miss, apollo_client.search_company returns domain, company_manager.create called."""
    company = _make_company()
    job = _make_job()

    mock_deps["apollo_client"].search_company.return_value = {"domain": "babbel.com"}
    mock_deps["company_manager"].create.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
    )

    mock_deps["company_manager"].create.assert_awaited_once_with("babbel.com", "user-1")
    assert result["company"]["id"] == "company-1"


@pytest.mark.asyncio
async def test_resolution_step5_resolved_domain_fallback(capture_mgr, mock_deps):
    """Steps 1-4 miss, but resolved_domain was set from step 1. company_manager.create with that domain."""
    company = _make_company()
    job = _make_job()

    # Step 1: company_domain provided but get_by_domain returns None
    mock_deps["company_manager"].get_by_domain.return_value = None
    # Step 3: search returns nothing
    mock_deps["company_manager"].search.return_value = []
    # Step 4: Apollo returns nothing
    mock_deps["apollo_client"].search_company.return_value = None
    # Step 5: create with resolved_domain succeeds
    mock_deps["company_manager"].create.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    result = await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
        company_domain="babbel.com",
    )

    mock_deps["company_manager"].create.assert_awaited_once_with("babbel.com", "user-1")
    assert result["company"]["id"] == "company-1"


@pytest.mark.asyncio
async def test_resolution_step5_create_fails(capture_mgr, mock_deps):
    """Step 5: create raises ValidationException, re-raised with company_name message."""
    # Step 1: company_domain provided but get_by_domain returns None
    mock_deps["company_manager"].get_by_domain.return_value = None
    mock_deps["company_manager"].search.return_value = []
    mock_deps["apollo_client"].search_company.return_value = None
    mock_deps["company_manager"].create.side_effect = ValidationException("Could not find company for domain: babbel.com")

    with pytest.raises(ValidationException, match="Could not resolve company"):
        await capture_mgr.capture_job(
            user_id="user-1",
            title="Engineer",
            company_name="Babbel",
            application_url="https://jobs.ashbyhq.com/babbel/abc",
            provider="ashby",
            company_domain="babbel.com",
        )


@pytest.mark.asyncio
async def test_resolution_step6_nothing_works(capture_mgr, mock_deps):
    """All steps fail, no resolved_domain — ValidationException with company_name."""
    # No company_domain, ATS URL (step 2 skipped), search empty, Apollo empty
    mock_deps["company_manager"].search.return_value = []
    mock_deps["apollo_client"].search_company.return_value = None

    with pytest.raises(ValidationException, match="Could not resolve company 'Babbel'"):
        await capture_mgr.capture_job(
            user_id="user-1",
            title="Engineer",
            company_name="Babbel",
            application_url="https://jobs.ashbyhq.com/babbel/abc",
            provider="ashby",
        )


@pytest.mark.asyncio
async def test_tracking_called(capture_mgr, mock_deps):
    """After successful capture, both track_company and track_job are called."""
    company = _make_company()
    job = _make_job()
    mock_deps["company_manager"].get_by_domain.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    await capture_mgr.capture_job(
        user_id="user-1",
        title="Engineer",
        company_name="Babbel",
        application_url="https://jobs.ashbyhq.com/babbel/abc",
        provider="ashby",
        company_domain="babbel.com",
    )

    mock_deps["company_tracking_manager"].track_company.assert_awaited_once_with(
        user_id="user-1", company_id="company-1"
    )
    mock_deps["job_tracking_manager"].track_job.assert_awaited_once_with(
        user_id="user-1", job_id="job-1"
    )


@pytest.mark.asyncio
async def test_ws_handler_success(mock_deps):
    """_handle_capture_job returns correct response format."""
    from melting.core.capture_manager import _handle_capture_job

    company = _make_company()
    job = _make_job()
    mock_deps["company_manager"].get_by_domain.return_value = company
    mock_deps["companies_dao"].create_job.return_value = job

    ws_message = {
        "type": "capture_job",
        "correlation_id": "corr-123",
        "data": {
            "title": "Engineer",
            "company": "Babbel",
            "url": "https://jobs.ashbyhq.com/babbel/abc",
            "provider": "ashby",
            "company_domain": "babbel.com",
        },
    }

    result = await _handle_capture_job("user-1", ws_message)

    assert result["type"] == "capture_job_result"
    assert result["correlation_id"] == "corr-123"
    assert "data" in result
    assert result["data"]["status"] == "created"


@pytest.mark.asyncio
async def test_ws_handler_validation_error(mock_deps):
    """_handle_capture_job catches ValidationException and returns error response."""
    from melting.core.capture_manager import _handle_capture_job

    ws_message = {
        "type": "capture_job",
        "correlation_id": "corr-456",
        "data": {
            "title": "",  # empty → ValidationException
            "company": "Babbel",
            "url": "https://babbel.com/jobs/1",
            "provider": "ashby",
        },
    }

    result = await _handle_capture_job("user-1", ws_message)

    assert result["type"] == "capture_job_result"
    assert result["correlation_id"] == "corr-456"
    assert "error" in result


def test_handler_registered():
    """Verify extension_connection_manager.register_handler was called with 'capture_job'."""
    mock_ecm = MagicMock()
    with patch.dict(
        "sys.modules",
        {"melting.infra.extension_websocket": MagicMock(extension_connection_manager=mock_ecm)},
    ):
        import importlib
        import melting.core.capture_manager

        importlib.reload(melting.core.capture_manager)

        mock_ecm.register_handler.assert_called_once_with(
            "capture_job", melting.core.capture_manager._handle_capture_job
        )

    # Reload again to restore real module state
    importlib.reload(melting.core.capture_manager)
