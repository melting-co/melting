"""Unit tests for AgentManager — chat session CRUD, message persistence, run lifecycle,
concurrency control, and queue management.

Mocking strategy: all DAOs and claude_managed_agent_client are mocked.
No real DB or Anthropic API calls.
"""

import pytest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

from melting.core.exceptions import ResourceNotFoundException, ValidationException

pytestmark = pytest.mark.unit


def _make_session(**overrides):
    defaults = dict(
        id="session-1",
        user_id="user-1",
        title=None,
        status="active",
        model="claude-sonnet-4-6",
        ma_agent_id=None,
        ma_session_id=None,
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    mock = MagicMock(**defaults)
    mock.model_dump.return_value = dict(defaults)
    return mock


def _make_run(**overrides):
    defaults = dict(
        id="run-1",
        user_id="user-1",
        session_id="session-1",
        status="queued",
        type="chat",
        model="claude-sonnet-4-6",
        ma_session_id=None,
        total_input_tokens=0,
        total_output_tokens=0,
        total_cost_cents=Decimal("0"),
        tool_call_count=0,
        session_hours=Decimal("0"),
        started_at=None,
        completed_at=None,
        error=None,
    )
    defaults.update(overrides)
    mock = MagicMock(**defaults)
    mock.model_dump.return_value = dict(defaults)
    return mock


def _make_message(**overrides):
    defaults = dict(
        id="msg-1",
        session_id="session-1",
        role="user",
        content="Hello",
        agent_run_id=None,
    )
    defaults.update(overrides)
    mock = MagicMock(**defaults)
    mock.model_dump.return_value = dict(defaults)
    return mock


@pytest.fixture
def mock_deps():
    with (
        patch("melting.core.agent.agent_manager.chat_sessions_dao") as mock_sessions,
        patch("melting.core.agent.agent_manager.chat_messages_dao") as mock_messages,
        patch("melting.core.agent.agent_manager.agent_runs_dao") as mock_runs,
        patch("melting.core.agent.agent_manager.claude_managed_agent_client") as mock_client,
    ):
        mock_sessions.create = AsyncMock()
        mock_sessions.get_by_id = AsyncMock(return_value=None)
        mock_sessions.list_by_user = AsyncMock(return_value=[])
        mock_sessions.update = AsyncMock()
        mock_sessions.delete = AsyncMock()

        mock_messages.create = AsyncMock()
        mock_messages.list_by_session = AsyncMock(return_value=[])

        mock_runs.create = AsyncMock()
        mock_runs.get_by_id = AsyncMock(return_value=None)
        mock_runs.get_by_id_internal = AsyncMock(return_value=None)
        mock_runs.update_status = AsyncMock()
        mock_runs.count_active = AsyncMock(return_value=0)
        mock_runs.list_by_user = AsyncMock(return_value=[])
        mock_runs.claim_next_queued = AsyncMock(return_value=None)
        mock_runs.mark_interrupted_on_startup = AsyncMock(return_value=0)

        mock_client.create_session = AsyncMock(return_value="ma-session-123")
        mock_client.run_turn = AsyncMock()
        mock_client.send_interrupt = AsyncMock()

        yield {
            "sessions": mock_sessions,
            "messages": mock_messages,
            "runs": mock_runs,
            "client": mock_client,
        }


@pytest.fixture
def manager():
    from melting.core.agent.agent_manager import AgentManager
    return AgentManager()


@pytest.mark.asyncio
async def test_create_session_returns_dict(manager, mock_deps):
    session = _make_session()
    mock_deps["sessions"].create.return_value = session

    result = await manager.create_session("user-1")

    assert result["id"] == "session-1"
    mock_deps["sessions"].create.assert_awaited_once_with(
        user_id="user-1", model="claude-sonnet-4-6"
    )


@pytest.mark.asyncio
async def test_create_session_uses_default_model(manager, mock_deps):
    session = _make_session()
    mock_deps["sessions"].create.return_value = session

    await manager.create_session("user-1")

    call_kwargs = mock_deps["sessions"].create.call_args.kwargs
    assert call_kwargs["model"] == "claude-sonnet-4-6"


@pytest.mark.asyncio
async def test_create_session_uses_provided_model(manager, mock_deps):
    session = _make_session(model="claude-haiku-4-5")
    mock_deps["sessions"].create.return_value = session

    await manager.create_session("user-1", model="claude-haiku-4-5")

    call_kwargs = mock_deps["sessions"].create.call_args.kwargs
    assert call_kwargs["model"] == "claude-haiku-4-5"


@pytest.mark.asyncio
async def test_get_session_returns_dict(manager, mock_deps):
    session = _make_session()
    mock_deps["sessions"].get_by_id.return_value = session

    result = await manager.get_session("session-1", "user-1")

    assert result["id"] == "session-1"


@pytest.mark.asyncio
async def test_get_session_raises_when_not_found(manager, mock_deps):
    mock_deps["sessions"].get_by_id.return_value = None

    with pytest.raises(ResourceNotFoundException, match="session-1"):
        await manager.get_session("session-1", "user-1")


@pytest.mark.asyncio
async def test_list_sessions_returns_list_of_dicts(manager, mock_deps):
    sessions = [_make_session(id="s1"), _make_session(id="s2")]
    mock_deps["sessions"].list_by_user.return_value = sessions

    result = await manager.list_sessions("user-1")

    assert len(result) == 2


@pytest.mark.asyncio
async def test_list_sessions_empty(manager, mock_deps):
    mock_deps["sessions"].list_by_user.return_value = []

    result = await manager.list_sessions("user-1")

    assert result == []


@pytest.mark.asyncio
async def test_update_session_passes_only_provided_fields(manager, mock_deps):
    session = _make_session(title="New Title")
    mock_deps["sessions"].update.return_value = session

    result = await manager.update_session("session-1", "user-1", title="New Title")

    assert result["title"] == "New Title"
    mock_deps["sessions"].update.assert_awaited_once_with(
        "session-1", "user-1", title="New Title"
    )


@pytest.mark.asyncio
async def test_update_session_omits_none_fields(manager, mock_deps):
    session = _make_session()
    mock_deps["sessions"].update.return_value = session

    await manager.update_session("session-1", "user-1", title=None, status=None)

    mock_deps["sessions"].update.assert_awaited_once_with("session-1", "user-1")


@pytest.mark.asyncio
async def test_delete_session_raises_when_not_found(manager, mock_deps):
    mock_deps["sessions"].get_by_id.return_value = None

    with pytest.raises(ResourceNotFoundException, match="session-1"):
        await manager.delete_session("session-1", "user-1")


@pytest.mark.asyncio
async def test_delete_session_calls_dao_delete(manager, mock_deps):
    session = _make_session()
    mock_deps["sessions"].get_by_id.return_value = session

    await manager.delete_session("session-1", "user-1")

    mock_deps["sessions"].delete.assert_awaited_once_with("session-1", "user-1")


@pytest.mark.asyncio
async def test_send_message_raises_when_session_not_found(manager, mock_deps):
    mock_deps["sessions"].get_by_id.return_value = None

    with pytest.raises(ResourceNotFoundException, match="session-1"):
        await manager.send_message("session-1", "user-1", "hi", "user@example.com")


@pytest.mark.asyncio
async def test_send_message_creates_running_run_when_slot_available(manager, mock_deps):
    session = _make_session()
    run_queued = _make_run(status="queued")
    run_running = _make_run(status="running")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []
    mock_deps["runs"].count_active.return_value = 0
    mock_deps["runs"].create.return_value = run_queued
    mock_deps["runs"].update_status.return_value = run_running
    mock_deps["sessions"].update.return_value = session

    result = await manager.send_message("session-1", "user-1", "hello", "user@example.com")

    assert result["status"] == "running"
    mock_deps["runs"].create.assert_awaited_once()
    mock_deps["client"].create_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_send_message_creates_queued_run_when_slots_full(manager, mock_deps):
    session = _make_session()
    run_queued = _make_run(status="queued")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []
    mock_deps["runs"].count_active.return_value = 5
    mock_deps["runs"].create.return_value = run_queued

    result = await manager.send_message("session-1", "user-1", "hello", "user@example.com")

    assert result["status"] == "queued"
    mock_deps["client"].create_session.assert_not_awaited()


@pytest.mark.asyncio
async def test_send_message_double_send_guard_active_run(manager, mock_deps):
    session = _make_session()
    existing_run = _make_run(status="running", session_id="session-1")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.side_effect = lambda user_id, status=None: (
        [existing_run] if status == "running" else []
    )

    with pytest.raises(ValidationException, match="active run"):
        await manager.send_message("session-1", "user-1", "hello", "user@example.com")


@pytest.mark.asyncio
async def test_send_message_double_send_guard_queued_run(manager, mock_deps):
    session = _make_session()
    existing_run = _make_run(status="queued", session_id="session-1")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.side_effect = lambda user_id, status=None: (
        [] if status == "running" else [existing_run]
    )

    with pytest.raises(ValidationException, match="queued run"):
        await manager.send_message("session-1", "user-1", "hello", "user@example.com")


@pytest.mark.asyncio
async def test_send_message_invalid_page_context_type(manager, mock_deps):
    session = _make_session()
    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []

    with pytest.raises(ValidationException, match="Invalid page context type"):
        await manager.send_message(
            "session-1", "user-1", "hello", "user@example.com",
            page_context={"page": "unknown_type"},
        )


@pytest.mark.asyncio
async def test_send_message_missing_page_key_in_page_context(manager, mock_deps):
    session = _make_session()
    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []

    with pytest.raises(ValidationException, match="'page' field"):
        await manager.send_message(
            "session-1", "user-1", "hello", "user@example.com",
            page_context={"company_name": "Stripe"},
        )


@pytest.mark.asyncio
async def test_send_message_valid_page_context_prefixes_content(manager, mock_deps):
    session = _make_session()
    run_queued = _make_run(status="queued")
    run_running = _make_run(status="running")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []
    mock_deps["runs"].count_active.return_value = 0
    mock_deps["runs"].create.return_value = run_queued
    mock_deps["runs"].update_status.return_value = run_running
    mock_deps["sessions"].update.return_value = session

    with patch("melting.core.agent.agent_manager.asyncio.create_task"):
        await manager.send_message(
            "session-1", "user-1", "What's the latest?", "user@example.com",
            page_context={"page": "company_detail", "company_name": "Stripe"},
        )

    run_turn_call = mock_deps["client"].run_turn.call_args
    content_arg = run_turn_call.args[2]
    assert "[Viewing: company_detail — Stripe]" in content_arg
    assert "What's the latest?" in content_arg


@pytest.mark.asyncio
async def test_send_message_auto_generates_title_for_new_session(manager, mock_deps):
    session = _make_session(title=None)
    run_queued = _make_run(status="queued")
    run_running = _make_run(status="running")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []
    mock_deps["runs"].count_active.return_value = 0
    mock_deps["runs"].create.return_value = run_queued
    mock_deps["runs"].update_status.return_value = run_running
    mock_deps["sessions"].update.return_value = session

    await manager.send_message("session-1", "user-1", "Hello world", "user@example.com")

    update_calls = mock_deps["sessions"].update.call_args_list
    title_update = next(
        (c for c in update_calls if c.kwargs.get("title") is not None), None
    )
    assert title_update is not None
    assert title_update.kwargs["title"] == "Hello world"


@pytest.mark.asyncio
async def test_send_message_does_not_overwrite_existing_title(manager, mock_deps):
    session = _make_session(title="Existing Title")
    run_queued = _make_run(status="queued")
    run_running = _make_run(status="running")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []
    mock_deps["runs"].count_active.return_value = 0
    mock_deps["runs"].create.return_value = run_queued
    mock_deps["runs"].update_status.return_value = run_running
    mock_deps["sessions"].update.return_value = session

    await manager.send_message("session-1", "user-1", "New message", "user@example.com")

    update_calls = mock_deps["sessions"].update.call_args_list
    title_update = next(
        (c for c in update_calls if c.kwargs.get("title") is not None), None
    )
    assert title_update is None


@pytest.mark.asyncio
async def test_send_message_truncates_long_title(manager, mock_deps):
    session = _make_session(title=None)
    run_queued = _make_run(status="queued")
    run_running = _make_run(status="running")

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["runs"].list_by_user.return_value = []
    mock_deps["runs"].count_active.return_value = 0
    mock_deps["runs"].create.return_value = run_queued
    mock_deps["runs"].update_status.return_value = run_running
    mock_deps["sessions"].update.return_value = session

    long_content = "A" * 60

    await manager.send_message("session-1", "user-1", long_content, "user@example.com")

    update_calls = mock_deps["sessions"].update.call_args_list
    title_update = next(c for c in update_calls if c.kwargs.get("title") is not None)
    assert title_update.kwargs["title"] == "A" * 50 + "..."


@pytest.mark.asyncio
async def test_get_messages_raises_when_session_not_found(manager, mock_deps):
    mock_deps["sessions"].get_by_id.return_value = None

    with pytest.raises(ResourceNotFoundException, match="session-1"):
        await manager.get_messages("session-1", "user-1")


@pytest.mark.asyncio
async def test_get_messages_returns_list_of_dicts(manager, mock_deps):
    session = _make_session()
    messages = [_make_message(id="m1"), _make_message(id="m2")]

    mock_deps["sessions"].get_by_id.return_value = session
    mock_deps["messages"].list_by_session.return_value = messages

    result = await manager.get_messages("session-1", "user-1")

    assert len(result) == 2


@pytest.mark.asyncio
async def test_on_turn_complete_stores_assistant_message(manager, mock_deps):
    run = _make_run(
        status="running",
        session_id="session-1",
        model="claude-sonnet-4-6",
        started_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
    )
    completed_run = _make_run(status="completed")

    mock_deps["runs"].get_by_id_internal.return_value = run
    mock_deps["runs"].update_status.return_value = completed_run
    mock_deps["runs"].claim_next_queued.return_value = None

    usage = {"input_tokens": 100, "output_tokens": 50, "cost_cents": 0.5, "tool_call_count": 2}

    await manager._on_turn_complete("run-1", "Hello back", [], [], usage)

    mock_deps["messages"].create.assert_awaited_once_with(
        session_id="session-1",
        role="assistant",
        content="Hello back",
        tool_calls=None,
        tool_results=None,
        agent_run_id="run-1",
        model="claude-sonnet-4-6",
        input_tokens=100,
        output_tokens=50,
        cost_cents=0.5,
    )


@pytest.mark.asyncio
async def test_on_turn_complete_updates_run_to_completed(manager, mock_deps):
    run = _make_run(
        status="running",
        session_id="session-1",
        model="claude-sonnet-4-6",
        total_input_tokens=0,
        total_output_tokens=0,
        total_cost_cents=Decimal("0"),
        tool_call_count=0,
        started_at=datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
    )
    completed_run = _make_run(status="completed")

    mock_deps["runs"].get_by_id_internal.return_value = run
    mock_deps["runs"].update_status.return_value = completed_run
    mock_deps["runs"].claim_next_queued.return_value = None

    usage = {"input_tokens": 100, "output_tokens": 50, "cost_cents": 0.5, "tool_call_count": 2}

    await manager._on_turn_complete("run-1", "response", [], [], usage)

    update_call = mock_deps["runs"].update_status.call_args
    assert update_call.args[1] == "completed"
    assert update_call.kwargs["total_input_tokens"] == 100
    assert update_call.kwargs["total_output_tokens"] == 50
    assert update_call.kwargs["tool_call_count"] == 2


@pytest.mark.asyncio
async def test_on_turn_complete_calls_check_queue(manager, mock_deps):
    run = _make_run(
        status="running",
        user_id="user-1",
        session_id="session-1",
        started_at=None,
    )
    completed_run = _make_run(status="completed")

    mock_deps["runs"].get_by_id_internal.return_value = run
    mock_deps["runs"].update_status.return_value = completed_run
    mock_deps["runs"].claim_next_queued.return_value = None

    usage = {"input_tokens": 10, "output_tokens": 5, "cost_cents": 0.1, "tool_call_count": 0}

    await manager._on_turn_complete("run-1", "done", [], [], usage)

    mock_deps["runs"].claim_next_queued.assert_awaited_once_with("user-1", 5)


@pytest.mark.asyncio
async def test_on_run_error_updates_run_to_failed(manager, mock_deps):
    run = _make_run(status="running", user_id="user-1", session_id="session-1")
    failed_run = _make_run(status="failed")

    mock_deps["runs"].get_by_id_internal.return_value = run
    mock_deps["runs"].update_status.return_value = failed_run
    mock_deps["runs"].claim_next_queued.return_value = None

    await manager._on_run_error("run-1", "Connection timeout")

    update_call = mock_deps["runs"].update_status.call_args
    assert update_call.args[1] == "failed"
    assert update_call.kwargs["error"] == "Connection timeout"


@pytest.mark.asyncio
async def test_on_run_error_calls_check_queue(manager, mock_deps):
    run = _make_run(status="running", user_id="user-1", session_id="session-1")
    failed_run = _make_run(status="failed")

    mock_deps["runs"].get_by_id_internal.return_value = run
    mock_deps["runs"].update_status.return_value = failed_run
    mock_deps["runs"].claim_next_queued.return_value = None

    await manager._on_run_error("run-1", "error message")

    mock_deps["runs"].claim_next_queued.assert_awaited_once_with("user-1", 5)


@pytest.mark.asyncio
async def test_cancel_run_raises_when_not_found(manager, mock_deps):
    mock_deps["runs"].get_by_id.return_value = None

    with pytest.raises(ResourceNotFoundException, match="run-1"):
        await manager.cancel_run("run-1", "user-1")


@pytest.mark.asyncio
async def test_cancel_run_sends_interrupt_when_running(manager, mock_deps):
    run = _make_run(status="running", ma_session_id="ma-sess-123")
    cancelled_run = _make_run(status="cancelled")

    mock_deps["runs"].get_by_id.return_value = run
    mock_deps["runs"].update_status.return_value = cancelled_run
    mock_deps["runs"].claim_next_queued.return_value = None

    await manager.cancel_run("run-1", "user-1")

    mock_deps["client"].send_interrupt.assert_awaited_once_with(
        mock_deps["client"].send_interrupt.call_args.args[0],
        "ma-sess-123",
    )


@pytest.mark.asyncio
async def test_cancel_run_does_not_send_interrupt_when_queued(manager, mock_deps):
    run = _make_run(status="queued", ma_session_id=None)
    cancelled_run = _make_run(status="cancelled")

    mock_deps["runs"].get_by_id.return_value = run
    mock_deps["runs"].update_status.return_value = cancelled_run
    mock_deps["runs"].claim_next_queued.return_value = None

    await manager.cancel_run("run-1", "user-1")

    mock_deps["client"].send_interrupt.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancel_run_updates_status_to_cancelled(manager, mock_deps):
    run = _make_run(status="queued", ma_session_id=None)
    cancelled_run = _make_run(status="cancelled")

    mock_deps["runs"].get_by_id.return_value = run
    mock_deps["runs"].update_status.return_value = cancelled_run
    mock_deps["runs"].claim_next_queued.return_value = None

    result = await manager.cancel_run("run-1", "user-1")

    assert result["status"] == "cancelled"
    mock_deps["runs"].update_status.assert_awaited_once_with("run-1", "cancelled")


@pytest.mark.asyncio
async def test_recover_on_startup_calls_mark_interrupted(manager, mock_deps):
    mock_deps["runs"].mark_interrupted_on_startup.return_value = 3

    await manager.recover_on_startup()

    mock_deps["runs"].mark_interrupted_on_startup.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_recover_on_startup_no_runs_to_recover(manager, mock_deps):
    mock_deps["runs"].mark_interrupted_on_startup.return_value = 0

    await manager.recover_on_startup()

    mock_deps["runs"].mark_interrupted_on_startup.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_check_queue_does_nothing_when_no_queued_runs(manager, mock_deps):
    mock_deps["runs"].claim_next_queued.return_value = None

    await manager._check_queue("user-1")

    mock_deps["client"].create_session.assert_not_awaited()


@pytest.mark.asyncio
async def test_check_queue_starts_claimed_run(manager, mock_deps):
    claimed = _make_run(
        id="run-2",
        status="running",
        user_id="user-1",
        session_id="session-1",
        type="chat",
        model="claude-sonnet-4-6",
    )
    user_msg = _make_message(role="user", content="Pick up where we left off")

    mock_deps["runs"].claim_next_queued.return_value = claimed
    mock_deps["messages"].list_by_session.return_value = [user_msg]
    mock_deps["runs"].update_status.return_value = claimed

    with patch("melting.core.agent.agent_manager.asyncio.create_task") as mock_task:
        with patch("melting.core.dao.users_dao.users_dao") as mock_users_dao:
            mock_user = MagicMock(email="user@example.com")
            mock_users_dao.get_by_id = AsyncMock(return_value=mock_user)

            await manager._check_queue("user-1")

    mock_deps["client"].create_session.assert_awaited_once()
    mock_deps["runs"].update_status.assert_awaited_once()
    mock_task.assert_called_once()
