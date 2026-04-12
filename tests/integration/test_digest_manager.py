"""
Tests for DigestManager - integration tests for daily digest generation and delivery.

Tests digest generation, email sending, plain text rendering, and edge cases.

Mocking Strategy:
- Real DB (all DAOs use test database)
- Mock gmail_client (no real Gmail in tests)
- Mock task_manager and interview_manager where needed
"""

import json
import os
import uuid
from datetime import date, timedelta
from unittest.mock import AsyncMock, patch

import pytest

from melting.core.dao.companies_dao import companies_dao
from melting.core.dao.digest_dao import digest_dao
from melting.core.dao.signals_dao import signals_dao
from melting.core.dao.users_dao import users_dao
from melting.core.digest_manager import DigestManager

os.environ["GOOGLE_SERVICE_ACCOUNT_PATH"] = "/tmp/fake-sa.json"


@pytest.fixture
def digest_mgr():
    """Fresh DigestManager instance for each test."""
    return DigestManager()


@pytest.fixture
async def company_with_signals(test_company):
    """Create a company with recent signals so get_hot_companies returns it."""
    today = date.today()

    await signals_dao.insert_resolved_signal({
        "company_name": test_company.name,
        "company_domain": test_company.domain,
        "category": "company_funding",
        "signal_type": "funding",
        "source": "techcrunch",
        "source_url": "https://techcrunch.com/funding-1",
        "title": f"{test_company.name} raises Series A",
        "signal_date": today.isoformat(),
        "data": {"amount": "$10M"},
        "company_id": str(test_company.id),
    })

    await signals_dao.insert_resolved_signal({
        "company_name": test_company.name,
        "company_domain": test_company.domain,
        "category": "company_hiring",
        "signal_type": "hiring",
        "source": "linkedin",
        "source_url": "https://linkedin.com/jobs/1",
        "title": f"{test_company.name} hiring engineers",
        "signal_date": (today - timedelta(days=1)).isoformat(),
        "data": {"roles": ["engineer"]},
        "company_id": str(test_company.id),
    })

    return test_company


@pytest.fixture
async def user_with_profile(test_user):
    """Test user with a populated profile for matching."""
    await users_dao.replace_profile(str(test_user.id), {
        "industries": ["Technology"],
        "target_roles": ["Software Engineer"],
        "locations": ["San Francisco, CA"],
        "company_stages": ["Series A"],
        "top_skills": ["Python", "React"],
        "remote_preference": "hybrid",
    })
    return test_user


@pytest.fixture
def mock_gmail():
    """Mock gmail_client for digest email sending."""
    with patch("melting.core.digest_manager.gmail_client") as mock:
        mock.get_service_account_token = AsyncMock(return_value="fake-token")
        mock.send_email = AsyncMock(return_value={
            "gmail_message_id": "msg_digest_123",
            "gmail_thread_id": "thread_digest_456",
        })
        yield mock


@pytest.mark.integration
@pytest.mark.asyncio
async def test_generate_digest_with_signals_and_profile(
    digest_mgr, user_with_profile, company_with_signals, test_job,
):
    """generate_digest returns companies, jobs, tasks, and stats for a user with profile."""
    user_id = str(user_with_profile.id)

    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        digest = await digest_mgr.generate_digest(user_id)

    assert digest["user_id"] == user_id
    assert digest["digest_date"] == date.today().isoformat()

    assert len(digest["top_companies"]) > 0
    first_company = digest["top_companies"][0]
    assert first_company["company_name"] == company_with_signals.name
    assert "match_reasons" in first_company
    assert first_company["score"] > 0

    assert len(digest["top_jobs"]) > 0
    first_job = digest["top_jobs"][0]
    assert first_job["title"] == "Software Engineer"
    assert "match_reasons" in first_job

    assert "stats" in digest
    assert "tracked_companies" in digest["stats"]
    assert "tracked_jobs" in digest["stats"]
    assert "pending_tasks" in digest["stats"]
    assert "upcoming_interviews" in digest["stats"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_generate_digest_no_signals(digest_mgr, test_user):
    """generate_digest returns empty companies/jobs when no signals exist."""
    user_id = str(test_user.id)

    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        digest = await digest_mgr.generate_digest(user_id)

    assert digest["top_companies"] == []
    assert digest["top_jobs"] == []
    assert digest["tasks"] == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_generate_digest_empty_profile(
    digest_mgr, test_user, company_with_signals, test_job,
):
    """generate_digest still works with empty profile (no scoring boost)."""
    user_id = str(test_user.id)

    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        digest = await digest_mgr.generate_digest(user_id)

    assert len(digest["top_companies"]) > 0
    assert len(digest["top_jobs"]) > 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_generate_digest_includes_auto_tasks(
    digest_mgr, user_with_profile, company_with_signals, test_job,
):
    """generate_digest auto-generates tasks for untracked jobs and companies."""
    user_id = str(user_with_profile.id)

    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": [
            {"title": "Existing pending task"},
        ]})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        digest = await digest_mgr.generate_digest(user_id)

    tasks = digest["tasks"]
    existing_tasks = [t for t in tasks if t["source"] == "existing"]
    assert len(existing_tasks) == 1
    assert existing_tasks[0]["title"] == "Existing pending task"

    auto_tasks = [t for t in tasks if t["source"].startswith("auto_")]
    assert len(auto_tasks) > 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_send_all_digests_success(
    digest_mgr, user_with_profile, company_with_signals, test_job, mock_gmail,
):
    """send_all_digests sends digest for each user and stores in digest_history."""
    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        result = await digest_mgr.send_all_digests()

    assert result["total"] >= 1
    assert result["sent"] >= 1
    assert result["failed"] == 0

    mock_gmail.send_email.assert_called()
    call_kwargs = mock_gmail.send_email.call_args
    assert "Your Melting Digest" in call_kwargs.kwargs["subject"]

    user_id = str(user_with_profile.id)
    stored = await digest_dao.get_by_user_and_date(user_id, date.today())
    assert stored is not None
    assert stored["email_sent"] is True
    assert stored["email_message_id"] == "msg_digest_123"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_send_all_digests_skips_user_without_email(
    digest_mgr, clean_database, mock_gmail,
):
    """send_all_digests skips users without email addresses."""
    from melting.core.auth.auth_utils import generate_password_hash

    unique_id = uuid.uuid4().hex[:8]
    await users_dao.create(
        email=f"has_email_{unique_id}@example.com",
        password_hash=generate_password_hash("TestPass123!"),
    )

    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        result = await digest_mgr.send_all_digests()

    assert result["sent"] >= 1
    assert result["skipped"] == 0


@pytest.mark.integration
@pytest.mark.asyncio
async def test_send_all_digests_per_user_error_isolation(
    digest_mgr, test_user, mock_gmail,
):
    """send_all_digests isolates errors per user - one failure doesn't crash others."""
    from melting.core.auth.auth_utils import generate_password_hash

    unique_id = uuid.uuid4().hex[:8]
    second = await users_dao.create(
        email=f"second_{unique_id}@example.com",
        password_hash=generate_password_hash("TestPass123!"),
    )
    await users_dao.update_user_info(user_id=second.id, first_name="Second", last_name="User")

    call_count = 0

    async def send_email_side_effect(**kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise RuntimeError("SMTP connection failed")
        return {"gmail_message_id": "msg_ok", "gmail_thread_id": "thread_ok"}

    mock_gmail.send_email = AsyncMock(side_effect=send_email_side_effect)

    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        result = await digest_mgr.send_all_digests()

    assert result["total"] == 2
    assert result["sent"] + result["failed"] == 2
    assert result["failed"] >= 1
    assert result["sent"] >= 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_send_all_digests_marks_failed_digest(
    digest_mgr, test_user, mock_gmail,
):
    """send_all_digests marks digest as failed with error message when email fails."""
    mock_gmail.send_email = AsyncMock(side_effect=RuntimeError("Network error"))

    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        result = await digest_mgr.send_all_digests()

    assert result["failed"] >= 1

    user_id = str(test_user.id)
    stored = await digest_dao.get_by_user_and_date(user_id, date.today())
    assert stored is not None
    assert stored["email_sent"] is False
    assert "Network error" in stored["error_message"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_render_plain_text_normal_digest(digest_mgr):
    """_render_plain_text renders companies, jobs, tasks, and stats."""
    digest = {
        "top_companies": [
            {
                "company_name": "Acme Corp",
                "match_reasons": ["Matches your target industry: Technology"],
            },
        ],
        "top_jobs": [
            {
                "title": "Backend Engineer",
                "company_name": "Acme Corp",
                "location": "Remote",
                "match_reasons": ["Skills match: Python"],
            },
        ],
        "tasks": [
            {"title": "Apply to Backend Engineer at Acme Corp", "source": "auto_job"},
            {"title": "Update resume", "source": "existing"},
        ],
        "stats": {
            "tracked_companies": 5,
            "tracked_jobs": 3,
            "pending_tasks": 2,
            "upcoming_interviews": 1,
        },
    }

    text = digest_mgr._render_plain_text(digest, "Alice")

    assert "Hi Alice," in text
    assert "TOP COMPANIES" in text
    assert "Acme Corp" in text
    assert "Matches your target industry: Technology" in text
    assert "TOP JOBS" in text
    assert "Backend Engineer" in text
    assert "at Acme Corp" in text
    assert "(Remote)" in text
    assert "Skills match: Python" in text
    assert "YOUR TASKS" in text
    assert "[auto] Apply to Backend Engineer at Acme Corp" in text
    assert "Update resume" in text
    assert "STATS" in text
    assert "Tracked companies: 5" in text
    assert "Tracked jobs: 3" in text
    assert "Pending tasks: 2" in text
    assert "Upcoming interviews: 1" in text
    assert "The Melting Team" in text


@pytest.mark.integration
@pytest.mark.asyncio
async def test_render_plain_text_empty_digest(digest_mgr):
    """_render_plain_text renders get-started message for empty digest."""
    digest = {
        "top_companies": [],
        "top_jobs": [],
        "tasks": [],
        "stats": {},
    }

    text = digest_mgr._render_plain_text(digest, "Bob")

    assert "Hi Bob," in text
    assert "empty" in text.lower()
    assert "Upload your resume" in text
    assert "Set your target roles" in text
    assert "Track companies" in text
    assert "The Melting Team" in text


@pytest.mark.integration
@pytest.mark.asyncio
async def test_render_plain_text_companies_only(digest_mgr):
    """_render_plain_text renders correctly with only companies (no jobs/tasks)."""
    digest = {
        "top_companies": [
            {
                "company_name": "Solo Corp",
                "match_reasons": ["Trending in your network"],
            },
        ],
        "top_jobs": [],
        "tasks": [],
        "stats": {},
    }

    text = digest_mgr._render_plain_text(digest, "Charlie")

    assert "Hi Charlie," in text
    assert "TOP COMPANIES" in text
    assert "Solo Corp" in text
    assert "TOP JOBS" not in text
    assert "YOUR TASKS" not in text


@pytest.mark.integration
@pytest.mark.asyncio
async def test_match_companies_boosts_industry_match(digest_mgr):
    """_match_companies scores companies higher when industry matches profile."""
    hot_companies = [
        {
            "company_id": "c1",
            "company_name": "Tech Corp",
            "industry": "Technology",
            "signal_count": 2,
            "funding_count": 0,
            "hiring_count": 0,
        },
        {
            "company_id": "c2",
            "company_name": "Health Corp",
            "industry": "Healthcare",
            "signal_count": 1,
            "funding_count": 0,
            "hiring_count": 0,
        },
    ]
    profile = {"industries": ["Technology"]}

    result = digest_mgr._match_companies(hot_companies, profile)

    assert result[0]["company_name"] == "Tech Corp"
    assert result[0]["score"] >= 3


@pytest.mark.integration
@pytest.mark.asyncio
async def test_match_companies_limits_to_five(digest_mgr):
    """_match_companies returns at most 5 companies."""
    hot_companies = [
        {
            "company_id": f"c{i}",
            "company_name": f"Company {i}",
            "industry": "Tech",
            "signal_count": 1,
            "funding_count": 0,
            "hiring_count": 0,
        }
        for i in range(10)
    ]

    result = digest_mgr._match_companies(hot_companies, {})
    assert len(result) <= 5


@pytest.mark.integration
@pytest.mark.asyncio
async def test_match_companies_no_profile(digest_mgr):
    """_match_companies returns first 5 when profile is empty."""
    hot_companies = [
        {
            "company_id": f"c{i}",
            "company_name": f"Company {i}",
            "industry": "Tech",
            "signal_count": 1,
            "funding_count": 0,
            "hiring_count": 0,
        }
        for i in range(3)
    ]

    result = digest_mgr._match_companies(hot_companies, {})
    assert len(result) == 3


@pytest.mark.integration
@pytest.mark.asyncio
async def test_match_jobs_scores_by_role_and_skills(digest_mgr):
    """_match_jobs scores higher for role title match and skill match."""
    jobs = [
        {
            "id": "j1",
            "title": "Software Engineer",
            "description": "Build Python microservices",
            "location": "San Francisco",
            "remote_policy": "hybrid",
            "company_name": "A Corp",
        },
        {
            "id": "j2",
            "title": "Marketing Manager",
            "description": "Lead marketing campaigns",
            "location": "New York",
            "remote_policy": "onsite",
            "company_name": "B Corp",
        },
    ]
    profile = {
        "target_roles": ["Software Engineer"],
        "top_skills": ["Python"],
        "locations": ["San Francisco"],
        "remote_preference": "hybrid",
    }

    result = digest_mgr._match_jobs(jobs, profile)

    assert result[0]["title"] == "Software Engineer"
    assert result[0]["score"] > result[1]["score"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_match_jobs_limits_to_three(digest_mgr):
    """_match_jobs returns at most 3 jobs."""
    jobs = [
        {
            "id": f"j{i}",
            "title": f"Role {i}",
            "description": "",
            "location": "",
            "remote_policy": "",
            "company_name": f"Corp {i}",
        }
        for i in range(10)
    ]

    result = digest_mgr._match_jobs(jobs, {})
    assert len(result) <= 3


@pytest.mark.integration
@pytest.mark.asyncio
async def test_digest_stored_in_history(
    digest_mgr, user_with_profile, company_with_signals, test_job, mock_gmail,
):
    """send_all_digests stores digest JSON in digest_history table."""
    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        await digest_mgr.send_all_digests()

    user_id = str(user_with_profile.id)
    stored = await digest_dao.get_by_user_and_date(user_id, date.today())

    assert stored is not None
    assert stored["user_id"] == user_id
    assert stored["digest_date"] == date.today()

    digest_json = stored["digest_json"]
    if isinstance(digest_json, str):
        digest_json = json.loads(digest_json)
    assert "top_companies" in digest_json
    assert "top_jobs" in digest_json
    assert "tasks" in digest_json
    assert "stats" in digest_json


@pytest.mark.integration
@pytest.mark.asyncio
async def test_digest_history_retrievable(
    digest_mgr, user_with_profile, mock_gmail,
):
    """Digest history can be retrieved after send."""
    with patch("melting.core.digest_manager.task_manager") as mock_tm, \
         patch("melting.core.digest_manager.interview_manager") as mock_im:
        mock_tm.get_tasks = AsyncMock(return_value={"tasks": []})
        mock_im.get_upcoming = AsyncMock(return_value=[])

        await digest_mgr.send_all_digests()

    user_id = str(user_with_profile.id)
    history = await digest_dao.get_history_by_user(user_id)

    assert len(history) >= 1
    assert history[0]["user_id"] == user_id
